"""Check both local Docker services before opening the dashboard."""
import base64
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import os
import sys
import time


def request(host, port, path, headers=None):
    with closing(HTTPConnection(host, port, timeout=5)) as connection:
        connection.request('GET', path, headers=headers or {})
        with connection.getresponse() as response:
            return response.status, response.read(8192)


def check():
    headers = {'Host': '127.0.0.1:8787', 'Origin': 'http://127.0.0.1:8787'}
    status, _ = request('127.0.0.1', 8080, '/api/status', headers)
    if status != 401:
        sys.exit('Unexpected response for a signed-out request.')
    status, _ = request('browser', 3000, '/browser/')
    if status != 401:
        sys.exit('Chromium did not request authentication. Check the browser image and settings.')
    login = 'hometab:' + os.environ['VIEWER_PASSWORD']
    auth = 'Basic ' + base64.b64encode(login.encode()).decode()
    status, page = request('browser', 3000, '/browser/', {'Authorization': auth})
    if status != 200 or b'html' not in page.lower():
        sys.exit('Viewer page unavailable. Check the browser image and /browser/ configuration.')
    print('HomeBox is ready. The gateway and Chromium login checks passed.')


if __name__ == '__main__':
    for _ in range(45):
        try:
            check()
            break
        except (OSError, HTTPException):
            time.sleep(2)
    else:
        sys.exit('HomeBox is still starting or unreachable. Run Check.cmd again in a minute.')
