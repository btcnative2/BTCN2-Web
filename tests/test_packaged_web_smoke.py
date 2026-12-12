"""Start the frozen Windows backend on an isolated port and inspect its UI."""

import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.request


EXE = Path(__file__).resolve().parents[1] / 'dist' / 'BTCN2-Web' / 'BTCN2-Web.exe'


class PackagedWebSmoke(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt' and EXE.is_file(), 'Build Windows Web runtime first')
    def test_frozen_backend(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory(prefix='btcn2-hybrid-web-') as state:
            env = os.environ.copy()
            env['LOCALAPPDATA'] = state
            env['BTCN2_WEB_PORT'] = str(port)
            proc = subprocess.Popen([str(EXE), '--offline', '--bundled', '--read-only',
                                     '--no-browser', '--cookie-file', str(Path(state) / 'missing.cookie')],
                                    env=env, creationflags=subprocess.CREATE_NO_WINDOW,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                deadline = time.monotonic() + 20
                while True:
                    try:
                        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/version', timeout=1) as response:
                            version = json.load(response)
                        break
                    except OSError:
                        if proc.poll() is not None or time.monotonic() >= deadline:
                            raise RuntimeError('Web backend did not start')
                        time.sleep(.2)
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/index.html', timeout=2) as response:
                    html = response.read().decode('utf-8')
                self.assertTrue(all(name in html for name in ('mineThreads', 'mineBalance', 'mineAuto')))
                expected = json.loads((EXE.parent / '_internal/version.json').read_text())
                for prefix in ('', 'backend_'):
                    self.assertEqual(version['data'][prefix + 'version'], expected['version'])
                    self.assertEqual(version['data'][prefix + 'build'], expected['build'])
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
