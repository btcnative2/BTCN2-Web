import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launcher


class LauncherTests(unittest.TestCase):
    def response(self, data):
        return io.BytesIO(json.dumps({'data': data}).encode())

    def test_existing_service_requires_identity_and_mainnet(self):
        version = {'service': 'BTCN2-Web', 'api_version': 1, 'genesis': launcher.server.GENESIS}
        status = {'chain': {'chain': 'main'}, 'genesis': launcher.server.GENESIS}
        with patch.object(launcher.server.OPENER, 'open', side_effect=[self.response(version), self.response(status)]):
            self.assertTrue(launcher.current())
        with patch.object(launcher.server.OPENER, 'open', return_value=self.response({'service': 'other'})):
            self.assertFalse(launcher.current())
        status['genesis'] = '0' * 64
        with patch.object(launcher.server.OPENER, 'open', side_effect=[self.response(version), self.response(status)]):
            self.assertFalse(launcher.current())


if __name__ == '__main__':
    unittest.main()
