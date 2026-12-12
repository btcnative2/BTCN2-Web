"""Regression cases for the signed build-revision runtime updater."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runtime_update
from tests.test_runtime_revision import RevisionTest


class RuntimeUpdateTest(RevisionTest):
    def test_older_release_keeps_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'publisher-key.json').write_text(json.dumps(self.key))
            metadata = json.dumps({'tag_name': 'v0.8.9', 'draft': False, 'prerelease': False}).encode()
            with patch.object(runtime_update, 'ROOT', root), patch.object(runtime_update, 'fetch', return_value=metadata) as fetch:
                self.assertFalse(runtime_update.check(root / 'Web', lambda: {'managed_publication_policy': 1}))
            self.assertEqual(fetch.call_count, 1)
            self.assertFalse((root / 'Web' / 'current.json').exists())

    def test_bad_archive_keeps_previous_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            envelope, data, manifest = self.bundle(2, extra='../outside.txt')
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                runtime_update.install(root, manifest, data)
            self.assertFalse((root / 'current.json').exists())
            self.assertFalse((root.parent / 'outside.txt').exists())


if __name__ == '__main__':
    unittest.main()
