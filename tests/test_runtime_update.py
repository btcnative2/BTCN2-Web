import hashlib, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runtime_update


def package(path='_internal/public/index.html', version='0.8.10'):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as zipped:
        zipped.writestr('BTCN2-Web.exe', b'executable')
        zipped.writestr(path, b'<html>Web</html>')
        zipped.writestr('_internal/version.json', json.dumps({'version': version, 'api_version': 1, 'channel': 'stable'}))
    return data.getvalue()


def metadata(data, version='0.8.10', digest=None):
    name = f'BTCN2-Web-v{version}-Windows-x64.zip'
    return json.dumps({'tag_name': f'v{version}', 'draft': False, 'prerelease': False,
                       'assets': [{'name': name, 'state': 'uploaded', 'size': len(data),
                                   'digest': 'sha256:' + (digest or hashlib.sha256(data).hexdigest()),
                                   'browser_download_url': f'{runtime_update.RELEASES}/v{version}/{name}'}]}).encode()


class RuntimeUpdateTests(unittest.TestCase):
    def test_installs_only_complete_newer_release(self):
        data = package()
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_update, 'open_url', side_effect=[io.BytesIO(metadata(data)), io.BytesIO(data)]):
            root = Path(folder)
            self.assertTrue(runtime_update.install(root))
            self.assertEqual(json.loads((root / 'current.json').read_text())['version'], '0.8.10')
            self.assertEqual((root / '0.8.10' / 'BTCN2-Web.exe').read_bytes(), b'executable')
            self.assertEqual(runtime_update.current_version(root), (0, 8, 10))

    def test_rejects_bad_hash_without_selecting_release(self):
        data = package()
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_update, 'open_url', side_effect=[io.BytesIO(metadata(data, digest='0' * 64)), io.BytesIO(data)]):
            root = Path(folder)
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                runtime_update.install(root)
            self.assertFalse((root / 'current.json').exists())

    def test_rejects_zip_traversal(self):
        data = package('_internal/../../outside.txt')
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_update, 'open_url', side_effect=[io.BytesIO(metadata(data)), io.BytesIO(data)]):
            root = Path(folder)
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                runtime_update.install(root)
            self.assertFalse((root / 'current.json').exists())

    def test_does_not_download_older_release(self):
        data = package()
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_update, 'open_url', return_value=io.BytesIO(metadata(data, version='0.8.9'))) as fetch:
            self.assertFalse(runtime_update.install(Path(folder)))
            self.assertEqual(fetch.call_count, 1)

    def test_rejects_mismatched_runtime_version(self):
        data = package(version='0.8.11')
        with tempfile.TemporaryDirectory() as folder, patch.object(runtime_update, 'open_url', side_effect=[io.BytesIO(metadata(data)), io.BytesIO(data)]):
            with self.assertRaisesRegex(ValueError, 'version'):
                runtime_update.install(Path(folder))


if __name__ == '__main__':
    unittest.main()
