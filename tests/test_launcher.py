import unittest
from types import SimpleNamespace
from unittest.mock import patch

import launcher
import updater


class LauncherTests(unittest.TestCase):
    def test_reopen_newer_backend_with_same_rpc(self):
        existing = {'service': 'BTCN2-Web', 'backend_version': '0.9.6',
                    'version': '0.9.6', 'lifecycle_api': 1,
                    'mining_enabled': True, 'shutting_down': False}
        with patch.object(launcher.lifecycle, 'startup_lock'), \
             patch.object(launcher.lifecycle, 'occupied', return_value=True), \
             patch.object(launcher, 'current', return_value=existing), \
             patch.object(launcher, 'same_rpc', return_value=True), \
             patch.object(launcher.sys, 'argv', ['launcher.py', '--no-browser']), \
             patch.object(launcher.server, 'configure_rpc'), \
             patch.object(launcher.lifecycle, 'takeover') as takeover:
            self.assertEqual(launcher.main(), 0)
            takeover.assert_not_called()

        with patch.object(launcher.lifecycle, 'startup_lock'), \
             patch.object(launcher.lifecycle, 'occupied', return_value=True), \
             patch.object(launcher, 'current', return_value=existing), \
             patch.object(launcher, 'same_rpc', return_value=False), \
             patch.object(launcher.sys, 'argv', ['launcher.py', '--no-browser']), \
             patch.object(launcher.server, 'configure_rpc'), \
             patch.object(launcher.lifecycle, 'takeover') as takeover:
            self.assertEqual(launcher.main(), 1)
            takeover.assert_not_called()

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
