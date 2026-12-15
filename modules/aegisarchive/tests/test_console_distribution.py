"""Exercise a prebuilt wheel without importing the source checkout."""
from contextlib import contextmanager
from email.parser import BytesParser
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
from threading import Thread
import time
import unittest
import urllib.error
import urllib.request
import zipfile


WHEEL = os.environ.get('AEGIS_ARCHIVE_TEST_WHEEL')
SDIST = os.environ.get('AEGIS_ARCHIVE_TEST_SDIST')
NODE = shutil.which('node')
UV = shutil.which('uv')


class FixtureSite(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        body = b'User-agent: *\nAllow: /\n' if self.path == '/robots.txt' else b'<p>Fictional installed capture</p>'
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain' if self.path == '/robots.txt' else 'text/html')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@contextmanager
def fictional_site():
    server = ThreadingHTTPServer(('127.0.0.1', 0), FixtureSite)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@unittest.skipUnless(WHEEL, 'Set AEGIS_ARCHIVE_TEST_WHEEL to a separately built wheel')
@unittest.skipUnless(NODE, 'Node is required for the installed console')
class InstalledConsoleTests(unittest.TestCase):
    @unittest.skipUnless(SDIST, 'Set AEGIS_ARCHIVE_TEST_SDIST to a separately built source distribution')
    def test_source_distribution_preserves_vendored_license(self):
        source = Path(__file__).resolve().parents[1]
        with tarfile.open(Path(SDIST).resolve(strict=True)) as archive:
            names = archive.getnames()
            for relative in ('web/lib/minisearch.min.js', 'web/lib/minisearch.LICENSE.txt'):
                name = next((item for item in names if item.endswith('/' + relative)), None)
                self.assertIsNotNone(name, relative + ' is missing from the source distribution')
                self.assertEqual(archive.extractfile(name).read(), (source / relative).read_bytes())

    def test_clean_install_fictional_capture_and_relocated_module(self):
        wheel = Path(WHEEL).resolve(strict=True)
        with zipfile.ZipFile(wheel) as archive:
            names = set(archive.namelist())
            source = Path(__file__).resolve().parents[1]
            assets = ['optional/browser_capture/archive_console.js', *[
                'web/lib/' + name + '.js' for name in ('audit_csv', 'capture_report', 'core_crawler', 'crawl_rules',
                    'debug_recorder', 'mirror_resources', 'native_capture', 'offline_navigation',
                    'politeness_engine', 'self_reflection', 'warc_reader', 'warc_writer')],
                *['profiles/' + item.name for item in (source / 'profiles').glob('*.json')]]
            self.assertEqual({name for name in names if name.startswith('aegisarchive_console/')},
                             {'aegisarchive_console/' + relative for relative in assets})
            self.assertFalse(any('/node_modules/' in name for name in names))
            self.assertTrue(any(name.endswith('.dist-info/licenses/LICENSE') for name in names))
            self.assertTrue(any(name.endswith('.dist-info/licenses/NOTICE') for name in names))
            self.assertTrue(any(name.endswith('.dist-info/licenses/web/lib/minisearch.LICENSE.txt') for name in names))
            metadata = BytesParser().parsebytes(archive.read(next(name for name in names if name.endswith('.dist-info/METADATA'))))
            self.assertFalse(metadata.get_all('Requires-Dist'))
            self.assertEqual(metadata['License-Expression'], 'Apache-2.0 AND MIT')
            for relative in assets:
                self.assertEqual(archive.read('aegisarchive_console/' + relative), (source / relative).read_bytes())

        with tempfile.TemporaryDirectory(prefix='aegis-wheel-test-') as folder:
            root = Path(folder)
            env_path = root / 'clean environment'
            executable = env_path / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            command_dir = env_path / ('Scripts' if os.name == 'nt' else 'bin')
            env = os.environ.copy()
            env.pop('PYTHONPATH', None)
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONUNBUFFERED'] = '1'
            subprocess.run([sys.executable, '-B', '-m', 'venv', str(env_path)], check=True, cwd=root, env=env)
            subprocess.run([str(executable), '-I', '-B', '-m', 'pip', 'install', '--no-index', '--no-deps', str(wheel)],
                           check=True, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            console = command_dir / ('aegisarchive-console.exe' if os.name == 'nt' else 'aegisarchive-console')
            station = command_dir / ('aegisarchive-station.exe' if os.name == 'nt' else 'aegisarchive-station')

            def request(args, message, *, expected=0, environ=env):
                result = subprocess.run([*map(str, args), '--request', json.dumps(message)], cwd=root, env=environ,
                                        text=True, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, expected, result.stderr + result.stdout)
                return json.loads(result.stdout)

            self.assertIn('default_polite', request([console], {'command': 'profiles'})['result']['profiles'])
            self.assertTrue(request([console], {'command': 'profile-validate', 'preset': 'default_polite'})['result']['valid'])
            profile_readback = subprocess.run([str(executable), '-I', '-B', '-c',
                'import json,pathlib; from aegisarchive_mcp.server import list_profiles,handle_tool_call; '
                'items=list_profiles(); profile=pathlib.Path(items[0]["path"]).read_text(); '
                'print(json.dumps({"profiles":items,"valid":handle_tool_call("validate_profile",{"profile_json":profile})["valid"]}))'],
                check=True, cwd=root, env=env, text=True, capture_output=True)
            mcp_result = json.loads(profile_readback.stdout)
            self.assertIn('default_polite', [item['id'] for item in mcp_result['profiles']])
            self.assertTrue(mcp_result['valid'])
            package_dir = Path(subprocess.check_output([str(executable), '-I', '-B', '-c',
                'import pathlib,aegisarchive_cli; print(pathlib.Path(aegisarchive_cli.__file__).parent.parent)'],
                cwd=root, env=env, text=True).strip())
            self.assertTrue(package_dir.is_relative_to(env_path))
            protected = package_dir / 'not-an-output.json'
            denied = request([console], {'command': 'profile-create', 'output': str(protected)}, expected=1)
            self.assertFalse(denied['ok'])
            self.assertFalse(protected.exists())
            missing_data_root = subprocess.run([str(station)], cwd=root, env=env, text=True, capture_output=True)
            self.assertEqual(missing_data_root.returncode, 2)
            self.assertIn('--data-root', missing_data_root.stderr)
            help_result = subprocess.run([str(station), '--help'], cwd=root, env=env, text=True, capture_output=True)
            self.assertEqual(help_result.returncode, 0)
            self.assertIn('headless station', help_result.stdout)
            verify_root = root / 'verify-data'
            verify_result = subprocess.run([str(station), '--data-root', str(verify_root), '--verify'],
                                           cwd=root, env=env, text=True, capture_output=True)
            self.assertEqual(verify_result.returncode, 2)
            self.assertFalse(verify_root.exists())
            protected_data_root = subprocess.run([str(station), '--data-root', str(package_dir / 'data')], cwd=root,
                                                 env=env, text=True, capture_output=True)
            self.assertEqual(protected_data_root.returncode, 2)
            missing_node = env.copy()
            missing_node['PATH'] = str(root / 'no-executables')
            result = subprocess.run([str(console), '--help'], cwd=root, env=missing_node, text=True, capture_output=True)
            self.assertEqual(result.returncode, 127)
            self.assertIn('Node', result.stderr)
            if os.name != 'nt':
                old_node_dir = root / 'old-node'
                old_node_dir.mkdir()
                old_node = old_node_dir / 'node'
                old_node.write_text('#!/bin/sh\nprintf "v20.0.0\\n"\n')
                old_node.chmod(0o755)
                old_node_env = env.copy()
                old_node_env['PATH'] = str(old_node_dir)
                result = subprocess.run([str(console), '--help'], cwd=root, env=old_node_env,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn('Node 24', result.stderr)

            with socket.socket() as port_probe:
                port_probe.bind(('127.0.0.1', 0))
                port = port_probe.getsockname()[1]
            data_root = root / 'private data'
            process = subprocess.Popen([str(station), '--port', str(port), '--data-root', str(data_root)], cwd=root,
                                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.addCleanup(lambda: process.poll() is None and process.kill())
            origin = f'http://127.0.0.1:{port}'
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(origin + '/__station/status', timeout=1) as response:
                            self.assertEqual(json.load(response)['station'], 'aegisarchive')
                        break
                    except (OSError, urllib.error.URLError):
                        if process.poll() is not None:
                            self.fail('Installed station exited before startup: ' + process.stdout.read())
                        time.sleep(0.05)
                else:
                    self.fail('Installed station did not start')

                with fictional_site() as site:
                    profile = request([console], {'command': 'profile', 'preset': 'default_polite'})['result']['profile']
                    (data_root / 'station-inputs' / 'profile.json').write_text(json.dumps(profile))
                    served = request([console, '--station', origin], {'command': 'profile', 'profile_url': '/profile.json'})
                    self.assertEqual(served['result']['profile'], profile)
                    profile['target']['allowed_domains'] = ['127.0.0.1']
                    profile['target']['seed_urls'] = {'tier_1_core': [site], 'tier_2_breadth': [], 'tier_3_discovery': []}
                    profile['target']['max_pages'] = 1
                    profile['politeness'].update(min_delay_ms=250, max_delay_ms=250, max_requests_per_minute=100)
                    copied = root / 'exported.warc'
                    copied_cdx = root / 'exported.cdx'
                    requests = [{'command': 'capture', 'profile': profile},
                                {'command': 'archive-export', 'kind': 'warc', 'output': str(copied)},
                                {'command': 'archive-export', 'kind': 'cdx', 'output': str(copied_cdx)},
                                {'command': 'quit'}]
                    session = subprocess.run([str(console), '--station', origin, '--stdio'], cwd=root, env=env,
                                             input=''.join(json.dumps(row) + '\n' for row in requests), text=True,
                                             capture_output=True, timeout=30)
                    self.assertEqual(session.returncode, 0, session.stderr + session.stdout)
                    replies = [json.loads(line) for line in session.stdout.splitlines()]
                    self.assertTrue(all(reply['ok'] for reply in replies), replies)
                    captured, exported = replies[0]['result'], replies[1]['result']
                    self.assertIn(captured['state'], ('complete', 'incomplete'))
                    warc = Path(captured['receipt']['warc_path'])
                    self.assertTrue(warc.is_relative_to(data_root))
                    self.assertIn(b'Fictional installed capture', warc.read_bytes())
                    self.assertEqual(copied.read_bytes(), warc.read_bytes())
                    self.assertEqual(exported['sha256'], hashlib.sha256(warc.read_bytes()).hexdigest())
                    cdx = Path(captured['receipt']['cdx_path'])
                    self.assertEqual(copied_cdx.read_bytes(), cdx.read_bytes())
                    self.assertEqual(replies[2]['result']['sha256'], hashlib.sha256(cdx.read_bytes()).hexdigest())
            finally:
                process.terminate()
                process.wait(timeout=10)
                station_output = process.stdout.read()
                process.stdout.close()
            self.assertIn('headless', station_output)

            relocated = root / 'relocated environment with spaces'
            env_path.rename(relocated)
            moved_python = relocated / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            module = [moved_python, '-I', '-B', '-m', 'aegisarchive_cli.console_entry']
            self.assertTrue(request(module, {'command': 'profile-validate', 'preset': 'default_polite'})['result']['valid'])
            records = request(module, {'command': 'index', 'archive': str(warc)})['result']['records']
            self.assertTrue(any(item['url'] == site for item in records))
            with socket.socket() as port_probe:
                port_probe.bind(('127.0.0.1', 0))
                relocated_port = port_probe.getsockname()[1]
            moved_station = subprocess.Popen([str(moved_python), '-I', '-B', '-m', 'aegisarchive_cli.console_station',
                                              '--port', str(relocated_port), '--data-root', str(root / 'moved data')],
                                             cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.addCleanup(lambda: moved_station.poll() is None and moved_station.kill())
            relocated_origin = f'http://127.0.0.1:{relocated_port}'
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(relocated_origin + '/__station/status', timeout=1) as response:
                            self.assertEqual(json.load(response)['station'], 'aegisarchive')
                        break
                    except (OSError, urllib.error.URLError):
                        if moved_station.poll() is not None:
                            self.fail('Relocated station exited: ' + moved_station.stdout.read())
                        time.sleep(0.05)
                else:
                    self.fail('Relocated station did not start')
                with fictional_site() as moved_site:
                    profile['target']['seed_urls']['tier_1_core'] = [moved_site]
                    moved_capture = request([*module, '--station', relocated_origin],
                                            {'command': 'capture', 'profile': profile})['result']
                    self.assertIn(moved_capture['state'], ('complete', 'incomplete'))
                    self.assertIn(b'Fictional installed capture', Path(moved_capture['receipt']['warc_path']).read_bytes())
            finally:
                moved_station.terminate()
                moved_station.wait(timeout=10)
                moved_station.stdout.close()

    @unittest.skipUnless(UV, 'Editable-install qualification requires the uv build tool')
    def test_editable_install_uses_source_profile_data(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix='aegis-editable-test-') as folder:
            root = Path(folder)
            fixture = root / 'source'
            fixture.mkdir()
            for name in ('cli', 'mcp', 'profiles', 'web/lib', 'optional/browser_capture'):
                shutil.copytree(source / name, fixture / name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            for name in ('pyproject.toml', 'README.md', 'LICENSE', 'NOTICE'):
                shutil.copy2(source / name, fixture / name)
            env_dir = root / 'environment'
            executable = env_dir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
            subprocess.run([sys.executable, '-B', '-m', 'venv', '--without-pip', str(env_dir)], check=True, cwd=root)
            subprocess.run([UV, 'pip', 'install', '--offline', '--python', str(executable), '--no-deps',
                            '-e', str(fixture)], check=True, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            script = ('import json,pathlib,sys; from aegisarchive_mcp.server import list_profiles,handle_tool_call; '
                      'from aegisarchive_cli.capture_bridge import CaptureBridge; '
                      'root=pathlib.Path(sys.argv[1]); profile=json.loads((root/"profiles/default_polite.json").read_text()); '
                      'result=CaptureBridge(pathlib.Path(sys.argv[2])/"logs",8000).configure(profile); '
                      'valid=handle_tool_call("validate_profile",{"profile_json":json.dumps(profile)})["valid"]; '
                      'print(json.dumps({"profiles":len(list_profiles()),"started":bool(result["id"]),"valid":valid}))')
            environment = os.environ.copy()
            environment.pop('PYTHONPATH', None)
            result = subprocess.run([str(executable), '-I', '-B', '-c', script, str(fixture), str(root)],
                                    cwd=root, env=environment, text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertEqual(json.loads(result.stdout), {'profiles': 3, 'started': True, 'valid': True})
            console = env_dir / ('Scripts/aegisarchive-console.exe' if os.name == 'nt' else 'bin/aegisarchive-console')
            result = subprocess.run([str(console), '--request', '{"command":"profile-validate"}'],
                                    check=True, cwd=root, env=environment, text=True, capture_output=True)
            self.assertTrue(json.loads(result.stdout)['result']['valid'])


if __name__ == '__main__':
    unittest.main()
