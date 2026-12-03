"""Restoring the desktop must re-verify paid access with the server."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from core.services import AuthService


class SessionRestoreTests(unittest.TestCase):
    def test_restart_restores_token_and_refreshes_entitlement(self):
        user=SimpleNamespace(id='paid-user',password_hash='remote-account')
        with patch.object(AuthService,'get_current_user',return_value=user),patch('core.cloud.CloudClient',return_value=SimpleNamespace(configured=True)),patch('core.cloud.restore_session',return_value=True) as restore,patch('core.access.access_for',return_value=SimpleNamespace(plan='pro')) as access:
            self.assertIs(AuthService.restore_current_user(),user)
        restore.assert_called_once_with('paid-user')
        access.assert_called_once_with('paid-user',refresh=True)

    def test_missing_token_requires_login_instead_of_free_downgrade(self):
        user=SimpleNamespace(id='paid-user',password_hash='remote-account')
        with patch.object(AuthService,'get_current_user',return_value=user),patch('core.cloud.CloudClient',return_value=SimpleNamespace(configured=True)),patch('core.cloud.restore_session',return_value=False),patch('core.access.access_for') as access:
            self.assertIsNone(AuthService.restore_current_user())
        access.assert_not_called()

    def test_local_installation_without_api_keeps_local_login(self):
        user=SimpleNamespace(id='local',password_hash='hash')
        with patch.object(AuthService,'get_current_user',return_value=user),patch('core.cloud.CloudClient',return_value=SimpleNamespace(configured=False)),patch('core.cloud.restore_session') as restore:
            self.assertIs(AuthService.restore_current_user(),user)
        restore.assert_not_called()

    def test_no_user_does_not_attempt_restore(self):
        with patch.object(AuthService,'get_current_user',return_value=None),patch('core.cloud.restore_session') as restore:
            self.assertIsNone(AuthService.restore_current_user())
        restore.assert_not_called()
