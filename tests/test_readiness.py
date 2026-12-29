"""Exercise the Docker health probe against a temporary local gateway and viewer."""
import asyncio
import base64
from http.client import HTTPConnection
import os
import runpy
import unittest
from unittest.mock import patch
from aiohttp import web
from aiohttp.test_utils import TestServer
from gateway.server import HomeBox


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.protected = True
        self.env = {'HOMETAB_PASSWORD': 'd'*40, 'VIEWER_PASSWORD': 'v'*40}
        expected = 'Basic '+base64.b64encode(('hometab:'+'v'*40).encode()).decode()

        async def page(request):
            if self.protected and request.headers.get('Authorization') != expected:
                raise web.HTTPUnauthorized()
            return web.Response(text='<html>Viewer</html>', content_type='text/html')

        viewer = web.Application()
        viewer.router.add_get('/browser/', page)
        self.backend = TestServer(viewer)
        await self.backend.start_server()
        self.addAsyncCleanup(self.backend.close)
        app = HomeBox(self.env, str(self.backend.make_url('/')).rstrip('/')).make_app()
        self.gateway = TestServer(app)
        await self.gateway.start_server()
        self.addAsyncCleanup(self.gateway.close)

    def probe(self):
        def connect(host, port, timeout):
            actual = {('127.0.0.1',8080):self.gateway, ('browser',3000):self.backend}
            return HTTPConnection('127.0.0.1',actual[(host,port)].port,timeout=timeout)
        with patch('http.client.HTTPConnection',connect), patch.dict(os.environ,self.env):
            runpy.run_path('gateway/check.py',run_name='__main__')

    async def test_successful_probe(self):
        await asyncio.to_thread(self.probe)

    async def test_unprotected_viewer_stops_launch(self):
        self.protected = False
        with self.assertRaisesRegex(SystemExit, 'did not request authentication'):
            await asyncio.to_thread(self.probe)
