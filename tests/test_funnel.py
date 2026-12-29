"""Local network contract for the optional HTTPS connector. No external requests."""
import asyncio
import base64
from contextlib import redirect_stdout
import io
import tempfile
import time
import ssl
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from urllib.error import HTTPError, URLError

from aiohttp import web, WSMsgType, WSServerHandshakeError
from aiohttp.test_utils import TestClient, TestServer
from aiohttp import DummyCookieJar
from gateway import pairing
from gateway.server import HomeBox, COOKIE

NAME='homebox.testnet.ts.net'
HEADERS={'Host': NAME,'Origin':'https://'+NAME,'X-Forwarded-Proto':'https','X-Forwarded-Host':NAME}
ENV={'ACCESS_MODE':'funnel','HOMETAB_PASSWORD':'a'*40,'VIEWER_PASSWORD':'z'*40}
KEY=b'12345678901234567890'


class ConnectorTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory=Path(tmp.name)
        self.enterContext(patch.object(pairing,'ROOT',self.directory))
        pairing.write(self.directory/'name', NAME)
        pairing.write(self.directory/'key', base64.b32encode(KEY).decode())
        pairing.write(self.directory/'last','0')
        self.requests=[]
        async def backend(request):
            self.requests.append(request.path)
            if 'Cookie' in request.headers or 'X-Forwarded-Host' in request.headers:
                raise web.HTTPForbidden()
            if request.path=='/browser/ws':
                ws=web.WebSocketResponse()
                await ws.prepare(request)
                async for msg in ws:
                    if msg.type == WSMsgType.BINARY:
                        await ws.send_bytes(msg.data)
                return ws
            return web.Response(content_type='text/html',text='viewer')
        viewer=web.Application()
        viewer.router.add_get('/browser/{tail:.*}',backend)
        endpoint=TestServer(viewer)
        await endpoint.start_server()
        self.addAsyncCleanup(endpoint.close)
        self.box=HomeBox(ENV,str(endpoint.make_url('/')).rstrip('/'))
        self.client=TestClient(TestServer(self.box.make_app()),cookie_jar=DummyCookieJar())
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.code=self.box.access.authenticator.otp.generate(int(time.time())).decode()

    async def login(self,code):
        return await self.client.post('/api/login',headers=HEADERS,
            json={'password':ENV['HOMETAB_PASSWORD'],'code':code})

    async def test_both_factors_and_replay(self):
        for code in [None,'',123,'abcdef']:
            self.assertEqual((await self.login(code)).status,401)
        response=await self.client.post('/api/login',headers=HEADERS,
            json={'password':'incorrect','code':self.code})
        self.assertEqual(response.status,401)
        self.assertEqual((await self.login(self.code)).status,200)
        self.assertEqual((await self.login(self.code)).status,401)
        self.assertFalse(HomeBox(ENV).access.authenticator.consume(self.code,time.time()))

    async def test_same_session_over_http_and_websocket(self):
        page=await self.client.get('/',headers=HEADERS)
        self.assertEqual(page.status,200)
        self.assertNotIn('Soufiane',await page.text())
        first=await self.client.get('/api/status',headers=HEADERS)
        self.assertEqual(first.status,401)
        rewritten = await self.client.get('/api/status',headers=dict(HEADERS,Host='127.0.0.1:8080'))
        self.assertEqual(rewritten.status,401)
        bad_forward = await self.client.get('/api/status',headers={'Host':'127.0.0.1:8080'})
        self.assertEqual(bad_forward.status,403)
        self.assertEqual(first.headers['X-HomeBox-Auth'],'totp')
        with self.assertRaises(WSServerHandshakeError):
            await self.client.ws_connect('/browser/ws',headers=HEADERS)
        self.assertEqual(self.requests,[])
        res=await self.login(self.code)
        cred=dict(HEADERS,Cookie=COOKIE+'='+res.cookies[COOKIE].value)
        status=await (await self.client.get('/api/status',headers=cred)).json()
        self.assertEqual(status['mode'],'funnel')
        self.assertTrue(status['online'])
        self.assertEqual(await (await self.client.get('/browser/',headers=cred)).text(),'viewer')
        async with self.client.ws_connect('/browser/ws',headers=cred) as ws:
            await ws.send_bytes(b'test-frame')
            self.assertEqual(await ws.receive_bytes(),b'test-frame')
            await self.client.post('/api/logout',headers=cred)
            msg=await asyncio.wait_for(ws.receive(),3)
            self.assertIn(msg.type,[WSMsgType.CLOSE,WSMsgType.CLOSED])
        self.assertEqual(self.requests,['/browser/','/browser/','/browser/ws'])

    async def test_local_session_separate(self):
        local=HomeBox(dict(ENV,ACCESS_MODE='local'))
        local.sessions['from-home']=time.time()+3600
        r=await self.client.get('/api/status',headers=dict(HEADERS,Cookie=COOKIE+'=from-home'))
        self.assertEqual(r.status,401)
        for headers in [dict(HEADERS,Host='different.testnet.ts.net'),
                        dict(HEADERS,Origin='http://'+NAME),dict(HEADERS,Origin='null')]:
            self.assertEqual((await self.client.get('/',headers=headers)).status,403)
        self.assertFalse(self.requests)

    async def test_no_unpaired_start(self):
        (self.directory/'last').unlink()
        with self.assertRaises(ValueError):
            HomeBox(ENV)
        (self.directory/'key').unlink()
        with self.assertRaises(FileNotFoundError):
            HomeBox(ENV)

    async def test_login_rate_limit(self):
        for _ in range(6):
            self.assertEqual((await self.login('')).status,401)
        self.assertEqual((await self.login(self.code)).status,429)

    def test_enrollment(self):
        (self.directory/'last').unlink()
        # Use a fixed instant so the test cannot straddle a 30-second boundary.
        now = 1700000000
        self.code = self.box.access.authenticator.otp.generate(now).decode()
        with redirect_stdout(io.StringIO()), patch.object(pairing.time,'time',return_value=now), patch.object(pairing.secrets,'token_bytes',return_value=KEY),patch('builtins.input',return_value=self.code):
            pairing.enroll(self.directory)
        self.assertFalse(pairing.Authenticator(self.directory).consume(self.code,now))
        self.assertEqual((self.directory/'key').stat().st_mode & 0o777,0o600)

    def test_assigned_name_only(self):
        def status(name):
            return pairing.from_status({'BackendState':'Running','Self':{'DNSName':name}})
        self.assertEqual(status(NAME+'.'),NAME)
        for bad in ['localhost','http://bad.test.ts.net','bad.test.ts.net/path',
                    '','homebox.example.com','bad.test.ts.net:8443','a.b.ts.net.evil']:
            with self.assertRaises(ValueError):
                status(bad)
        with self.assertRaises(ValueError):
            pairing.from_status({'BackendState':'NeedsLogin','Self':{'DNSName':NAME}})

    def test_public_check(self):
        client=Mock()
        home=io.BytesIO(b'<title>HomeBox</title>')
        home.status=200
        client.open.side_effect=[home,HTTPError('https://'+NAME,401,'Unauthorized',{'X-HomeBox-Auth':'totp'},None)]
        with redirect_stdout(io.StringIO()):
            self.assertTrue(pairing.check_public(NAME,deadline=0,opener=client))
            client.open.side_effect=URLError('DNS pending')
            self.assertFalse(pairing.check_public(NAME,deadline=0,opener=client))
            client.open.side_effect=URLError(ssl.SSLCertVerificationError('bad cert'))
            with self.assertRaisesRegex(ValueError,'certificate'):
                pairing.check_public(NAME,deadline=0,opener=client)
            wrong=io.BytesIO(b'Other page')
            wrong.status=200
            client.open.side_effect=[wrong]
            with self.assertRaises(ValueError):
                pairing.check_public(NAME,deadline=0,opener=client)
