"""Local-only enrollment utilities. No enrollment routes exist on the web app."""
import base64
import json
import os
from pathlib import Path
import re
import secrets
import sys
import ssl
import time
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError, URLError

from cryptography.hazmat.primitives.twofactor.totp import TOTP
from cryptography.hazmat.primitives.hashes import SHA1

ROOT = Path('/pair')
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'


def validate_host(name):
    if not re.fullmatch(rf'{LABEL}\.{LABEL}\.ts\.net', name):
        raise ValueError('Expected the machine name supplied by Tailscale. Check MagicDNS.')
    return name


def from_status(status):
    if status.get('BackendState') != 'Running':
        raise ValueError('Sign in to Tailscale first.')
    return validate_host(status['Self']['DNSName'].lower().removesuffix('.'))


def write(path, value):
    tmp = path.with_name('.' + secrets.token_hex(12))
    with tmp.open('x', encoding='ascii') as f:
        os.chmod(tmp, 0o600)
        f.write(value)
    tmp.replace(path)


class Authenticator:
    def __init__(self, root):
        self.root = root
        key = base64.b32decode((root/'key').read_text('ascii'))
        if len(key) != 20:
            raise ValueError('Invalid authenticator enrollment')
        self.otp = TOTP(key, 6, SHA1(), 30)
        self.counter = root/'last'
        if not self.counter.exists():
            raise ValueError('Finish pairing at the home PC before starting remote access.')
        int(self.counter.read_text('ascii'))

    def consume(self, code, now):
        if not isinstance(code, str) or not re.fullmatch('[0-9]{6}', code):
            return False
        last = int(self.counter.read_text('ascii'))
        # Synchronous in the single gateway event loop. Never consume a code twice.
        for step in (int(now)//30, int(now)//30-1, int(now)//30+1):
            if step > last and secrets.compare_digest(self.otp.generate(step*30), code.encode()):
                write(self.counter, str(step))
                return True
        return False


def enroll(root):
    if (root/'last').exists():
        Authenticator(root)
        print('Authenticator already paired.')
        return
    secret = secrets.token_bytes(20)
    otp = TOTP(secret, 6, SHA1(), 30)
    text = base64.b32encode(secret).decode()
    print('On your phone, open your authenticator and add a time-based account.')
    print('Select Enter setup key. Use HomeBox for the name. Keep this key private.')
    print('Setup key:', text, flush=True)
    for attempt in range(4):
        code = input('Type the current six digits from the app and press Enter: ').strip()
        now = int(time.time())
        if re.fullmatch('[0-9]{6}', code) and secrets.compare_digest(otp.generate(now), code.encode()):
            write(root/'key', text)
            write(root/'last', str(now//30))
            print('Paired. Use a fresh code for your next sign-in.')
            return
        print('Check that your phone clock is automatic, then try a fresh code.')
    raise ValueError('Pairing failed. No new address was published.')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def check_public(name, deadline=45, opener=None):
    url = 'https://' + validate_host(name)
    print('Your laptop address:', url, flush=True)
    http = opener or build_opener(NoRedirect)
    end = time.monotonic() + deadline
    while True:
        try:
            with http.open(Request(url+'/',headers={'Cache-Control':'no-cache'}), timeout=5) as res:
                if res.status != 200 or b'HomeBox' not in res.read(4096):
                    raise ValueError('Unexpected page at the HTTPS address.')
            try:
                with http.open(url+'/api/status', timeout=5):
                    raise ValueError('The remote status check did not require a login.')
            except HTTPError as e:
                with e:
                    if e.code == 401 and e.headers.get('X-HomeBox-Auth') == 'totp':
                        print('HTTPS verified. HomeBox requires a password and an authenticator code.')
                        return True
                    if e.code not in (502,503,504):
                        raise ValueError('Remote login check failed. Verify your Tailscale settings.')
        except HTTPError as exc:
            exc.close()
            if exc.code not in (502, 503, 504):
                raise ValueError('The HTTPS endpoint returned an unexpected response.') from exc
        except (URLError, OSError) as exc:
            if isinstance(getattr(exc, 'reason', exc), ssl.SSLCertVerificationError):
                raise ValueError('The HTTPS certificate could not be verified.') from exc
        if time.monotonic() >= end:
            print('Address assigned, but HTTPS is still unverified. DNS may take up to ten minutes.')
            return False
        time.sleep(3)


def main(cmd, root=ROOT):
    os.umask(0o077)
    if cmd == 'host':
        host = from_status(json.load(sys.stdin))
        write(root/'name', host)
        print('Assigned host:', host)
    elif cmd == 'pair':
        enroll(root)
    elif cmd == 'reset':
        for item in ('key','last'):
            (root/item).unlink(missing_ok=True)
        print('Pairing cleared. Run Remote.cmd to pair your phone.')
    elif cmd == 'ready':
        from http.client import HTTPConnection
        host = validate_host((root/'name').read_text('ascii'))
        for _ in range(30):
            conn = HTTPConnection('127.0.0.1',8080,timeout=3)
            try:
                conn.request('GET','/api/status',headers={'Host':host})
                with conn.getresponse() as res:
                    if res.status == 401 and res.getheader('X-HomeBox-Auth') == 'totp':
                        print('Remote login gate ready.')
                        return
                    raise ValueError('Password and authenticator enforcement could not be confirmed.')
            except OSError:
                time.sleep(1)
            finally:
                conn.close()
        raise ValueError('Remote gateway did not start.')
    elif cmd == 'check':
        if not check_public((root/'name').read_text('ascii')):
            sys.exit(2)
    else:
        raise ValueError('Unknown setup action')


if __name__ == '__main__':
    try:
        main(sys.argv[1])
    except (ValueError, KeyError, TypeError, OSError, EOFError, AttributeError) as e:
        sys.exit(f'HomeBox setup stopped. {e}')
