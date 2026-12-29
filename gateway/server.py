"""Single-user HomeBox gateway. Only the fixed Selkies service is proxied."""
import asyncio
import os
import re
import secrets
import time
from collections import deque
from pathlib import Path

import aiohttp
import jwt
from aiohttp import web, WSMsgType
from yarl import URL
if __package__:
    from . import pairing
else:
    import pairing

STATIC = Path(__file__).parent / 'static'
COOKIE = 'hb_session'
LIFETIME = 12 * 3600
LIMIT = 16 * 1024 * 1024
ASSETS = {'/': 'index.html', '/ui.css': 'ui.css', '/app.js': 'app.js',
          '/lake.webp': 'lake.webp', '/mark.svg': 'mark.svg'}


class Access:
    def __init__(self, env):
        self.mode = env.get('ACCESS_MODE', 'local')
        self.remote = self.mode != 'local'
        self.authenticator = None
        if self.mode == 'local':
            self.host = '127.0.0.1:8787'
            self.origin = 'http://' + self.host
        elif self.mode == 'funnel':
            self.host = pairing.validate_host((pairing.ROOT/'name').read_text('ascii'))
            self.origin = 'https://' + self.host
            self.authenticator = pairing.Authenticator(pairing.ROOT)
        elif self.mode == 'cloudflare':
            self.host = env['PUBLIC_HOST'].lower()
            team = env['ACCESS_TEAM']
            self.aud = env['ACCESS_AUD']
            self.email = env['ACCESS_EMAIL'].lower()
            if not (re.fullmatch(r'[a-z0-9-]+', team)
                    and re.fullmatch(r'[a-z0-9.-]+\.[a-z]{2,}', self.host)
                    and self.aud and '@' in self.email):
                raise ValueError('Incomplete remote identity settings')
            self.origin = 'https://' + self.host
            self.iss = f'https://{team}.cloudflareaccess.com'
            self.keys = jwt.PyJWKClient(self.iss + '/cdn-cgi/access/certs', timeout=5)
        else:
            raise ValueError('Unrecognized access mode')

    def verify(self, token):
        key = self.keys.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=['RS256'], issuer=self.iss,
                            audience=self.aud, options={'require': ['exp', 'email', 'iss', 'aud']})
        if str(claims['email']).lower() != self.email or claims.get('type') != 'app':
            raise jwt.InvalidTokenError()
        return int(claims['exp'])

    async def check(self, r):
        hosts = r.headers.getall('Host', [])
        if self.mode == 'funnel' and hosts == ['127.0.0.1:8080']:
            # Support proxies that put the original Host exclusively in this header.
            hosts = r.headers.getall('X-Forwarded-Host', [])
        if hosts != [self.host]:
            raise web.HTTPForbidden()
        if r.headers.get('Sec-Fetch-Site', '') == 'cross-site' and r.path != '/':
            raise web.HTTPForbidden()
        ws = r.headers.get('Upgrade', '').lower() == 'websocket'
        if ws or r.method not in {'GET', 'HEAD'} or 'Origin' in r.headers:
            if r.headers.getall('Origin', []) != [self.origin]:
                raise web.HTTPForbidden()
        if not self.remote:
            if any(k.lower().startswith(('cf-', 'x-forwarded-', 'forwarded')) for k in r.headers):
                raise web.HTTPForbidden()
            return float('inf')
        if self.mode == 'funnel':
            # Only tailscaled in the same container network namespace can reach this listener.
            if r.remote != '127.0.0.1':
                raise web.HTTPForbidden()
            return float('inf')
        tokens = r.headers.getall('Cf-Access-Jwt-Assertion', [])
        if len(tokens) != 1:
            raise web.HTTPForbidden()
        try:
            return await asyncio.to_thread(self.verify, tokens[0])
        except (jwt.PyJWTError, ValueError, TypeError, OSError, KeyError):
            raise web.HTTPForbidden() from None


async def relay(src, dst):
    async for msg in src:
        if msg.type == WSMsgType.BINARY:
            await dst.send_bytes(msg.data)
        elif msg.type == WSMsgType.TEXT:
            await dst.send_str(msg.data)
        else:
            break


class HomeBox:
    def __init__(self, env, target='http://browser:3000'):
        self.access = Access(env)
        self.password = env['HOMETAB_PASSWORD'].encode()
        viewer = env['VIEWER_PASSWORD']
        if min(len(self.password), len(viewer)) < 32 or self.password == viewer.encode():
            raise ValueError('Use two distinct, generated passwords')
        self.auth = aiohttp.encode_basic_auth('hometab', viewer)
        self.target = target
        self.sessions = {}
        self.failures = deque()
        self.events = deque(maxlen=80)
        self.online = None
        self.log('Dashboard started')

    def log(self, event):
        self.events.appendleft({'title': event, 'time': int(time.time() * 1000)})

    async def resources(self, app):
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar(),
                    timeout=aiohttp.ClientTimeout(total=None, connect=6),
                    auto_decompress=False) as self.client:
            yield

    def make_app(self):
        app = web.Application(client_max_size=LIMIT)
        app.cleanup_ctx.append(self.resources)
        app.router.add_route('*', '/{tail:.*}', self.handle)
        return app

    async def signin(self, r, expiry):
        if r.content_type != 'application/json' or not r.content_length or r.content_length > 512:
            raise web.HTTPBadRequest()
        try:
            fields = await r.json()
            value = fields['password'].encode()
        except (ValueError, TypeError, KeyError, AttributeError):
            raise web.HTTPBadRequest() from None
        now = time.time()
        while self.failures and self.failures[0] < now - 60:
            self.failures.popleft()
        if len(self.failures) >= 6:
            raise web.HTTPTooManyRequests()
        otp = self.access.authenticator
        if not secrets.compare_digest(self.password, value) or (
                otp and not otp.consume(fields.get('code'), now)):
            self.failures.append(now)
            raise web.HTTPUnauthorized()
        sid = secrets.token_urlsafe(32)
        if len(self.sessions) >= 12:
            self.sessions.pop(next(iter(self.sessions)))
        self.sessions[sid] = min(now + LIFETIME, expiry)
        self.log('Signed in')
        response = web.json_response({'ok': True})
        response.set_cookie(COOKIE, sid, httponly=True, secure=True, samesite='Strict', path='/')
        return response

    async def probe(self):
        try:
            async with self.client.get(self.target + '/browser/', headers={'Authorization': self.auth},
                      allow_redirects=False, timeout=aiohttp.ClientTimeout(total=3)) as res:
                online = res.status == 200 and res.content_type == 'text/html'
                await res.content.read(4096)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            online = False
        if self.online != online:
            self.online = online
            self.log('Browser online' if online else 'Viewer unavailable')
        return web.json_response({'online': online, 'remote': self.access.remote, 'mode': self.access.mode, 'name':'Soufiane',
                                  'events': list(self.events)})

    async def handle(self, r):
        expiry = await self.access.check(r)
        sid = r.cookies.get(COOKIE, '')
        self.sessions = {s: t for s, t in self.sessions.items() if t > time.time()}
        if r.method == 'GET' and r.path in ASSETS:
            resp = web.FileResponse(STATIC / ASSETS[r.path])
            resp.headers['Content-Security-Policy'] = (
                "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
                "form-action 'self'; object-src 'none'")
        elif r.path == '/api/login' and r.method == 'POST':
            resp = await self.signin(r, expiry)
        elif sid not in self.sessions:
            if r.path == '/browser/' and r.method == 'GET' and 'Upgrade' not in r.headers:
                raise web.HTTPFound('/')
            method = 'totp' if self.access.authenticator else 'password'
            raise web.HTTPUnauthorized(headers={'X-HomeBox-Auth':method,'Cache-Control':'no-store'})
        elif r.path == '/api/logout' and r.method == 'POST':
            self.sessions.pop(sid, None)
            self.log('Signed out')
            resp = web.json_response({'ok': True})
            resp.del_cookie(COOKIE, path='/')
        elif r.path == '/api/status' and r.method == 'GET':
            resp = await self.probe()
        elif r.path.startswith('/browser/') and r.raw_path.startswith('/browser/'):
            return await self.viewer(r, sid, expiry)
        else:
            raise web.HTTPNotFound()
        resp.headers.update({'Cache-Control': 'no-store' if r.path not in ('/mark.svg','/lake.webp')
                             else 'private, max-age=3600', 'X-Frame-Options': 'DENY',
                             'Referrer-Policy': 'same-origin', 'X-Content-Type-Options': 'nosniff'})
        return resp

    async def watch(self, sid, expiry):
        while time.time() < min(self.sessions.get(sid, 0), expiry):
            await asyncio.sleep(1)

    async def viewer(self, r, sid, expiry):
        # Never pass the client cookie, Access JWT or client Authorization to Chromium.
        url = URL(self.target + r.raw_path, encoded=True)
        headers = {k: r.headers[k] for k in ('Accept','Accept-Language','Content-Type',
                   'Range','User-Agent','Accept-Encoding') if k in r.headers}
        headers['Host'] = self.access.host
        headers['Authorization'] = self.auth
        headers['X-Forwarded-Proto'] = 'https' if self.access.remote else 'http'
        try:
            if r.headers.get('Upgrade', '').lower() == 'websocket':
                protocols = [v.strip() for v in r.headers.get('Sec-WebSocket-Protocol','').split(',') if v.strip()]
                async with self.client.ws_connect(url, headers=headers,
                          origin=self.access.origin, protocols=protocols, max_msg_size=LIMIT,
                          heartbeat=25) as upstream:
                    downstream = web.WebSocketResponse(max_msg_size=LIMIT, compress=False,
                                 protocols=[upstream.protocol] if upstream.protocol else [])
                    await downstream.prepare(r)
                    tasks = [asyncio.create_task(c) for c in (self.watch(sid, expiry),
                             relay(upstream, downstream), relay(downstream, upstream))]
                    try:
                        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                    finally:
                        for t in tasks:
                            t.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
                        await downstream.close()
                    return downstream
            if r.method not in {'GET','HEAD','POST','PUT','DELETE','PATCH','OPTIONS'}:
                raise web.HTTPForbidden()
            data = await r.read() if r.can_read_body else None
            async with self.client.request(r.method, url, headers=headers, data=data,
                          allow_redirects=False) as upstream:
                if r.path == '/browser/' and r.method == 'GET' and upstream.status == 200:
                    self.log('Browser opened')
                out = web.StreamResponse(status=upstream.status)
                for k in ('Content-Type','Content-Encoding','Content-Range','Accept-Ranges',
                          'Cross-Origin-Embedder-Policy','Cross-Origin-Opener-Policy',
                          'Cross-Origin-Resource-Policy','Content-Security-Policy'):
                    if k in upstream.headers:
                        out.headers[k] = upstream.headers[k]
                location = upstream.headers.get('Location', '')
                if location.startswith('/browser/'):
                    out.headers['Location'] = location
                out.headers.update({'Cache-Control':'no-store', 'X-Frame-Options':'DENY',
                                    'Referrer-Policy':'same-origin'})
                await out.prepare(r)
                async for chunk in upstream.content.iter_any():
                    await out.write(chunk)
                return out
        except (aiohttp.ClientError, asyncio.TimeoutError):
            raise web.HTTPBadGateway(text='Viewer unavailable. Return to the dashboard and retry.') from None


if __name__ == '__main__':
    box = HomeBox(os.environ)
    bind = '127.0.0.1' if box.access.mode == 'funnel' else '0.0.0.0'
    web.run_app(box.make_app(), host=bind, port=8080,
                access_log=None, shutdown_timeout=4)
