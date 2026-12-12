import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import runtime_update


def runtime_zip(version, extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr('BTCN2-Web.exe', b'MZ test executable')
        archive.writestr('_internal/version.json', json.dumps({'version': version, 'api_version': 1}))
        archive.writestr('_internal/public/index.html', '<html>test</html>')
        if extra:
            archive.writestr(extra, b'unexpected')
    return data.getvalue()


class RuntimeUpdateTest(unittest.TestCase):
    def metadata(self, version, data):
        name = f'BTCN2-Web-v{version}-Windows-x64.zip'
        return {
            'tag_name': 'v' + version, 'draft': False, 'prerelease': False,
            'assets': [{
                'name': name,
                'browser_download_url': runtime_update.DOWNLOAD_PREFIX + 'v' + version + '/' + name,
                'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest(),
            }],
        }

    def test_newer_runtime_installed_with_marker(self):
        data = runtime_zip('0.9.3')
        metadata = self.metadata('0.9.3', data)
        with tempfile.TemporaryDirectory() as tmp, patch.object(runtime_update, 'fetch', side_effect=[json.dumps(metadata).encode(), data]):
            root = Path(tmp)
            runtime_update.check(root)
            self.assertTrue(runtime_update.installed(root, '0.9.3'))
            self.assertEqual(json.loads((root / 'current.json').read_text())['version'], '0.9.3')

    def test_older_release_keeps_bundle(self):
        metadata = {'tag_name': 'v0.8.9', 'draft': False, 'prerelease': False}
        with tempfile.TemporaryDirectory() as tmp, patch.object(runtime_update, 'fetch', return_value=json.dumps(metadata).encode()) as fetch:
            runtime_update.check(Path(tmp))
            self.assertEqual(fetch.call_count, 1)
            self.assertFalse((Path(tmp) / 'current.json').exists())

    def test_github_release_does_not_downgrade_newer_local_runtime(self):
        local = runtime_zip('0.9.5')
        github = runtime_zip('0.9.4')
        metadata = self.metadata('0.9.4', github)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime_update.install(root, '0.9.5', local)
            (root / 'current.json').write_text(json.dumps({'version': '0.9.5'}))
            with patch.object(runtime_update, 'fetch', return_value=json.dumps(metadata).encode()) as fetch:
                runtime_update.check(root)
                self.assertEqual(fetch.call_count, 1)
            self.assertEqual(json.loads((root / 'current.json').read_text())['version'], '0.9.5')
            self.assertFalse((root / '0.9.4').exists())

    def test_digest_mismatch_does_not_install(self):
        data = runtime_zip('0.9.3')
        metadata = self.metadata('0.9.3', data)
        metadata['assets'][0]['digest'] = 'sha256:' + '0' * 64
        with tempfile.TemporaryDirectory() as tmp, patch.object(runtime_update, 'fetch', side_effect=[json.dumps(metadata).encode(), data]):
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                runtime_update.check(Path(tmp))
            self.assertFalse((Path(tmp) / 'current.json').exists())

    def test_traversal_archive_rejected(self):
        data = runtime_zip('0.9.3', '../outside.txt')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                runtime_update.install(Path(tmp), '0.9.3', data)
            self.assertFalse((Path(tmp) / 'outside.txt').exists())


if __name__ == '__main__':
    unittest.main()
