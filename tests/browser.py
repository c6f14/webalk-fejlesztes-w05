"""Local W05 integration test with real API/SQLite and a simulated OmegaAI."""
import base64
import functools
import http.cookiejar
import http.server
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / 'MeetingNotesAPI_NET10/MeetingNotesAPI'
CONTAINER = os.environ.get('W05_DEMO_CONTAINER') == '1'
DLL = (Path(os.environ['W05_DEMO_API_DIR']) / 'MeetingNotesAPI.dll' if CONTAINER
       else PROJECT / 'bin/Debug/net10.0/MeetingNotesAPI.dll')
DEMO = '--demo' in sys.argv
API_PORT, WEB_PORT = (15200, 15500) if DEMO else (5200, 5500)
API = f'http://127.0.0.1:{API_PORT}'
WEB = f'http://127.0.0.1:{WEB_PORT}'
DRIVER = 'http://127.0.0.1:4444'


def call(url, body=None, client=urllib.request, headers=None, method=None):
    raw = json.dumps(body).encode() if body is not None else None
    headers = {'Content-Type': 'application/json', **(headers or {})}
    request = urllib.request.Request(url, raw, headers, method=method)
    open_url = urllib.request.urlopen if client is urllib.request else client.open
    with open_url(request, timeout=45) as response:
        payload = response.read()
        return json.loads(payload) if payload else None


def wait(check, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if check():
                return
        except (urllib.error.URLError, ConnectionError):
            pass
        time.sleep(.2)
    raise AssertionError('A teszt várt feltétele nem teljesült.')


class Omega(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        job = self.path.rsplit('/', 1)[-1]
        status = ['completed'] * 4 + ['queued'] * 2 + ['running'] * 2 + ['failed', 'canceled']
        reply = {'status': status[int(job[4:])]} if job.startswith('job-') else {}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(data)


def serve(handler, port, host='127.0.0.1'):
    server = http.server.ThreadingHTTPServer((host, port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def login(email, password):
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    token = call(API + '/api/auth/csrf', client=client)['csrfToken']
    call(API + '/api/auth/login', {'email': email, 'password': password}, client,
         {'X-CSRF-TOKEN': token, 'Origin': WEB})
    return client


def expect_error(status, path, client=urllib.request):
    try:
        call(API + path, client=client)
    except urllib.error.HTTPError as error:
        assert error.code == status, error.code
    else:
        raise AssertionError(f'HTTP {status} várt: {path}')


def main():
    if not DLL.is_file():
        raise SystemExit('Előbb futtasd: dotnet build MeetingNotesAPI_NET10/MeetingNotesAPI.slnx')
    for port in (API_PORT, WEB_PORT):
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                listener.bind(('127.0.0.1', port))
            except OSError:
                raise SystemExit(f'A {port}-as port foglalt. Állítsd le az azon futó helyi kiszolgálót.') from None
    owner, other = 'w05-demo@example.test', 'other@example.test'
    password = 'Aa1!' + secrets.token_hex(16)
    omega = serve(Omega, 0)
    with tempfile.TemporaryDirectory() as temp:
        frontend = ROOT / 'MeetingNotes_HTML5'
        if DEMO:
            frontend = shutil.copytree(frontend, Path(temp) / 'frontend')
            config = frontend / 'js/config.js'
            config.write_text(config.read_text().replace(':5200', f':{API_PORT}'))
            cors = {'MeetingNotes': {'AllowedFrontendOrigins': [WEB]}}
            (Path(temp) / 'api-frontend-cors.json').write_text(json.dumps(cors))
        else:
            shutil.copy2(PROJECT / 'api-frontend-cors.json', temp)
        bind_host = '0.0.0.0' if CONTAINER else '127.0.0.1'
        serve(functools.partial(http.server.SimpleHTTPRequestHandler, directory=frontend), WEB_PORT, bind_host)
        db = Path(temp) / 'test.sqlite'
        env = dict(os.environ, ASPNETCORE_ENVIRONMENT='Development', ASPNETCORE_URLS=f'http://{bind_host}:{API_PORT}',
                   MeetingNotes__SqliteDatabaseFile=str(db),
                   MeetingNotes__OmegaAi__BaseUrl=f'http://127.0.0.1:{omega.server_port}',
                   MeetingNotes__OmegaAi__ApiKey='local-test-key', TZ='Europe/Budapest')
        for address in (owner, other):
            subprocess.run(['dotnet', str(DLL), '--create-user'], cwd=temp, check=True,
                           env=dict(env, MEETINGNOTES_NEW_USER_EMAIL=address,
                                    MEETINGNOTES_NEW_USER_PASSWORD=password))
        with sqlite3.connect(db) as connection:
            owners = dict(connection.execute('SELECT Email, Id FROM AspNetUsers'))
            dates = [f'2026-10-{day:02d} 09:00:00' for day in (25, 26, 26, 27, 31)] + [
                f'2026-11-{day:02d} 09:00:00' for day in (1, 2, 2, 4, 7)]
            rows = [(f'job-{i}', owners[owner], 'Tesztmegbeszélés', date) for i, date in enumerate(dates)]
            rows.append(('private-job', owners[other], 'Másik fiók', dates[0]))
            connection.executemany('INSERT INTO MeetingJobs (Id, OwnerId, Title, CreatedAtUtc) VALUES (?, ?, ?, ?)', rows)

        with (Path(temp) / 'api.log').open('w+') as api_log:
            api = subprocess.Popen(['dotnet', str(DLL)], cwd=temp, env=env, stdout=api_log, stderr=subprocess.STDOUT)
            try:
                wait(lambda: call(API + '/api/auth/csrf'))
                if DEMO:
                    client = login(owner, password)
                    meetings = call(API + '/api/meetings?statistics=true', client=client)
                    assert len(meetings) == 10
                    print(f'\nBemutató: {WEB}\nE-mail: {owner}\nJelszó: {password}', flush=True)
                    print('Belépés után nyisd meg a Statisztika menüpontot.')
                    if CONTAINER:
                        stopped = threading.Event()
                        signal.signal(signal.SIGTERM, lambda *_: stopped.set())
                        stopped.wait()
                        return
                    try:
                        input('Leállítás: Enter vagy Ctrl+C.\n')
                    except (KeyboardInterrupt, EOFError):
                        pass
                    return
                expect_error(401, '/api/meetings?statistics=true')
                a, b = login(owner, password), login(other, password)
                path = '/api/meetings?statistics=true'
                owned = call(API + path, client=a)
                assert {row['id'] for row in owned} == {row[0] for row in rows[:-1]}
                assert all(row['time'].endswith('Z') for row in owned)
                assert [row['id'] for row in call(API + path, client=b)] == ['private-job']
                expect_error(404, '/api/meetings/private-job', a)
                expect_error(404, '/api/meetings/job-0', b)
                assert call(API + '/api/meetings/job-0', client=a)['status'] == 'completed'
                print('API: tulajdonosi szűrés, 401, 404, UTC és státusz rendben.', flush=True)
                if '--api-only' not in sys.argv:
                    browse(owner, password, api)
            except Exception:
                api_log.seek(0)
                print(api_log.read()[-5000:])
                raise
            finally:
                api.terminate()
                api.wait(timeout=10)


def browse(owner, password, api):
    driver_cmd = ['geckodriver', '--port', '4444']
    if os.getuid() == 0:
        driver_cmd = ['runuser', '-u', 'sandor', '--', *driver_cmd]
    with tempfile.TemporaryFile() as log:
        driver = subprocess.Popen(driver_cmd, stdout=log, stderr=subprocess.STDOUT)
        try:
            wait(lambda: call(DRIVER + '/status')['value']['ready'])
            session = call(DRIVER + '/session', {'capabilities': {'alwaysMatch': {
                'browserName': 'firefox', 'moz:firefoxOptions': {'args': ['-headless']}
            }}})['value']['sessionId']
            remote = DRIVER + '/session/' + session

            def js(script, *args):
                return call(remote + '/execute/sync', {'script': script, 'args': list(args)})['value']

            def screenshot(name):
                (ROOT / 'docs' / name).write_bytes(base64.b64decode(call(remote + '/screenshot')['value']))

            call(remote + '/window/rect', {'width': 1440, 'height': 1050})
            call(remote + '/url', {'url': WEB})
            wait(lambda: js('return document.readyState === "complete"'))
            js("""document.querySelector('#loginEmail').value = arguments[0];
                document.querySelector('#loginPassword').value = arguments[1];
                document.querySelector('#loginButton').click();""", owner, password)
            wait(lambda: js('return document.querySelector("#tenantName").textContent === arguments[0]', owner))
            js('document.querySelector("[data-nav=statistics]").click()')
            wait(lambda: js('return document.querySelector("#statisticsTotal").textContent === "10"'))
            assert js('return document.querySelector("#statisticsPeriods").children.length') == 3
            screenshot('01-heti-statisztika.png')
            js("""const fields = document.querySelector('#statisticsFilters').elements;
                fields.from.value = '2026-11-01'; fields.to.value = '2026-11-30';
                fields.group.value = 'day';
                fields.to.dispatchEvent(new Event('change', {bubbles:true}));""")
            wait(lambda: js('return document.querySelector("#statisticsTotal").textContent === "5"'))
            assert js('return document.querySelector("#statisticsPeriods").children.length') == 4
            screenshot('02-szurt-napi-statisztika.png')
            js("""const from = document.querySelector('#statisticsFilters').elements.from;
                from.value = '2026-12-01'; from.dispatchEvent(new Event('change', {bubbles:true}));""")
            assert 'kezdő dátum' in js('return document.querySelector("#statisticsMessage").textContent')
            api.terminate()
            api.wait(timeout=10)
            js("""document.querySelector('#statisticsFilters').elements.from.value = '';
                document.querySelector('#statisticsFilters button').click();""")
            wait(lambda: js('return document.querySelector("#statisticsMessage").textContent.includes("sikertelen")'))
            call(remote, method='DELETE')
            print('Firefox: diagramfrissítés, hibás dátum, API-hiba és két képernyőkép rendben.', flush=True)
        except Exception:
            log.seek(0)
            print(log.read().decode(errors='replace')[-6000:])
            raise
        finally:
            driver.terminate()
            driver.wait(timeout=10)


if __name__ == '__main__':
    main()
