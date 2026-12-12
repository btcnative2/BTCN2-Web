import unittest
from types import SimpleNamespace

import launcher
import updater


class LauncherTests(unittest.TestCase):
    def test_existing_session_requires_matching_backend_and_mode(self):
        args = SimpleNamespace(enable_mining=True, bundled=False)
        version = {
            'service': 'BTCN2-Web', 'backend_version': updater.VERSION,
            'version': updater.VERSION, 'lifecycle_api': 1,
            'mining_enabled': True, 'shutting_down': False,
        }
        self.assertTrue(launcher.same_session(version, args))
        for field, value in [('service', 'other'), ('backend_version', '0.8.9'),
                             ('mining_enabled', False), ('shutting_down', True)]:
            self.assertFalse(launcher.same_session({**version, field: value}, args))


if __name__ == '__main__':
    unittest.main()
