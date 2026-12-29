import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
import aiohttp
from aiohttp import web, WSMsgType
from aiohttp.test_utils import TestClient, TestServer
from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from gateway.server import HomeBox, COOKIE

ENV = dict(HOMETAB_PASSWORD='a'*32, VIEWER_PASSWORD='b'*40)
REMOTE = dict(ENV, ACCESS_MODE='cloudflare', ACCESS_TEAM='sample',
              PUBLIC_HOST='desk.example.org', ACCESS_AUD='example-app', ACCESS_EMAIL='me@example.org')
HOST = {'Host':'127.0.0.1:8787'}
LOCAL = dict(HOST, Origin='http://127.0.0.1:8787')

class GatewayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.available = True
        async def viewer(r):
            if r.headers.get('Authorization') != aiohttp.encode_basic_auth('hometab',ENV['VIEWER_PASSWORD']):
                raise web.HTTPUnauthorized()
            if 'Cookie' in r.headers or 'Cf-Access-Jwt-Assertion' in r.headers:
                raise web.HTTPForbidden()
            if not self.available:
                raise web.HTTPServiceUnavailable()
            if r.path == '/browser/ws':
                ws = web.WebSocketResponse(protocols=['binary'])
                await ws.prepare(r)
                async for msg in ws:
                    if msg.type == WSMsgType.TEXT:
                        await ws.send_str(msg.data)
                    elif msg.type == WSMsgType.BINARY:
                        await ws.send_bytes(msg.data)
                return ws
            return web.Response(text=r.raw_path, content_type='text/html')
        app = web.Application()
        app.router.add_route('*','/browser/{tail:.*}', viewer)
        self.backend = TestServer(app)
        await self.backend.start_server()
        self.addAsyncCleanup(self.backend.close)
        self.target = str(self.backend.make_url('/')).rstrip('/')
        self.gate = HomeBox(ENV,self.target)
        self.client = await self.start_client(self.gate)

    async def start_client(self,gate):
        client = TestClient(TestServer(gate.make_app()),cookie_jar=aiohttp.DummyCookieJar())
        await client.start_server()
        self.addAsyncCleanup(client.close)
        return client

    async def login(self,headers=LOCAL,client=None):
        resp = await (client or self.client).post('/api/login',headers=headers,
                    json={'password':ENV['HOMETAB_PASSWORD']})
        self.assertEqual(resp.status,200)
        cookie = resp.cookies[COOKIE]
        self.assertTrue(cookie['secure'] and cookie['httponly'] and cookie['samesite']=='Strict')
        return dict(headers,Cookie=COOKIE+'='+cookie.value)

    async def test_public_assets_and_access(self):
        for path in ['/','/lake.webp','/app.js','/ui.css','/mark.svg']:
            res=await self.client.get(path,headers=HOST)
            self.assertEqual(res.status,200)
            self.assertTrue(await res.read())
        for path in ['/api/status','/browser/ws','/browser/index.html']:
            self.assertEqual((await self.client.get(path,headers=HOST)).status,401)
        self.assertEqual((await self.client.get('/api/status')).status,403)
        self.assertEqual((await self.client.get('/',headers=dict(HOST,**{'CF-Ray':'x'}))).status,403)
        for req in [HOST,dict(HOST,Origin='https://example.org')]:
            self.assertEqual((await self.client.post('/api/login',headers=req,json={})).status,403)

    async def test_throttle(self):
        for expected in [401]*6+[429]:
            r=await self.client.post('/api/login',headers=LOCAL,json={'password':'incorrect'})
            self.assertEqual(r.status,expected)

    async def test_status_and_fixed_viewer(self):
        headers = await self.login()
        res = await self.client.get('/api/status',headers=headers)
        self.assertTrue((await res.json())['online'])
        res = await self.client.get('/browser/?a=b',headers=headers)
        self.assertEqual(await res.text(),'/browser/?a=b')
        self.available = False
        res = await self.client.get('/api/status',headers=headers)
        self.assertFalse((await res.json())['online'])
        self.available = True
        res = await self.client.get('/api/status',headers=headers)
        self.assertTrue((await res.json())['online'])
        self.assertNotIn('a=b',str(self.gate.events))
        self.assertEqual((await self.client.get('/.env',headers=headers)).status,404)

    async def test_ws_and_logout(self):
        headers = await self.login()
        with self.assertRaises(aiohttp.WSServerHandshakeError):
            await self.client.ws_connect('/browser/ws',headers=dict(headers,Origin='https://example.org'))
        async with self.client.ws_connect('/browser/ws',headers=headers,protocols=['binary']) as socket:
            self.assertEqual(socket.protocol,'binary')
            await socket.send_str('check')
            self.assertEqual(await socket.receive_str(),'check')
            payload = bytes(range(256))*4096
            await socket.send_bytes(payload)
            self.assertEqual(await socket.receive_bytes(),payload)
            self.assertEqual((await self.client.post('/api/logout',headers=headers)).status,200)
            msg=await asyncio.wait_for(socket.receive(),3)
            self.assertIn(msg.type,[WSMsgType.CLOSE,WSMsgType.CLOSED])
        self.assertEqual((await self.client.get('/api/status',headers=headers)).status,401)

    async def test_session_expiry(self):
        headers=await self.login()
        for sid in self.gate.sessions:
            self.gate.sessions[sid]=time.time()-1
        self.assertEqual((await self.client.get('/api/status',headers=headers)).status,401)

    async def test_remote_access(self):
        gate = HomeBox(REMOTE,self.target)
        client = await self.start_client(gate)
        key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        gate.access.keys = Mock()
        gate.access.keys.get_signing_key_from_jwt.return_value=SimpleNamespace(key=key.public_key())
        headers={'Host':REMOTE['PUBLIC_HOST'],'Origin':gate.access.origin}
        self.assertEqual((await client.get('/',headers=headers)).status,403)
        claims = dict(iss=gate.access.iss,email=gate.access.email,exp=int(time.time())+200,
                      aud=[gate.access.aud],type='app')
        for change in [dict(aud='other'),dict(email='other@example.org'),dict(iss='other'),
                       dict(type='org'),dict(exp=1),{}]:
            headers['Cf-Access-Jwt-Assertion']=jwt.encode(dict(claims,**change),key,algorithm='RS256')
            res=await client.get('/',headers=headers)
            self.assertEqual(res.status,403 if change else 200)
        valid=await self.login(headers,client)
        res=await client.get('/api/status',headers=valid)
        self.assertTrue((await res.json())['remote'])
        self.assertEqual((await client.get('/browser/',headers=valid)).status,200)
        del valid['Cf-Access-Jwt-Assertion']
        self.assertEqual((await client.get('/browser/',headers=valid)).status,403)

    def test_config(self):
        with self.assertRaises(ValueError):
            HomeBox(dict(ENV,ACCESS_MODE='unknown'))
        with self.assertRaises(ValueError):
            HomeBox(dict(ENV,VIEWER_PASSWORD='short'))
        with self.assertRaises(ValueError):
            HomeBox(dict(ENV,VIEWER_PASSWORD=ENV['HOMETAB_PASSWORD']))
