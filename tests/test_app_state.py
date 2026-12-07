import json
import unittest
from unittest.mock import Mock, patch

import app_state
from garmin_api import GarminError


class ApplicationStateTests(unittest.TestCase):
    def test_rejected_key_leaves_existing_native_credential_untouched(self):
        vault = Mock()
        api = Mock()
        api.read.side_effect = GarminError("Garmin token exchange returned HTTP 401.")
        with patch.object(app_state, "_vault", return_value=vault), patch.object(app_state, "GarminAPI", return_value=api):
            with self.assertRaises(app_state.DesktopError) as result:
                app_state.save_credentials("GCDC_synthetic_invalid_key_for_test_only", "global")
        self.assertEqual(result.exception.code, "key_rejected")
        vault.set_password.assert_not_called()
        api.client.close.assert_called_once()

    def test_valid_key_preserves_region_and_uses_native_storage(self):
        vault = Mock()
        api = Mock()
        api.read.return_value = []
        key = "GCDC_synthetic_key_for_test_only"
        with patch.object(app_state, "_vault", return_value=vault), patch.object(app_state, "GarminAPI", return_value=api):
            app_state.save_credentials(f" {key}\n", "cn")
            credential = vault.set_password.call_args.args[2]
            self.assertEqual(json.loads(credential), {"key": key, "region": "cn"})
            vault.get_password.return_value = credential
            self.assertEqual(app_state.get_credentials(), (key, "cn"))
            app_state.clear_credentials()
        vault.delete_password.assert_called_once_with(app_state.SERVICE, app_state.ACCOUNT)

    def test_open_client_reuses_tokens_and_removes_old_client_after_deletion(self):
        api = Mock()
        key = ("GCDC_synthetic_key_for_test_only", "global")
        self.addCleanup(app_state._close_client)
        with patch.object(app_state, "get_credentials", side_effect=[key, key, None]), patch.object(
            app_state, "GarminAPI", return_value=api
        ) as factory:
            for _ in range(2):
                with app_state.open_garmin() as opened:
                    self.assertIs(opened, api)
            factory.assert_called_once()
            with self.assertRaises(app_state.DesktopError) as result, app_state.open_garmin():
                self.fail("Opening Garmin must require a key")
            api.client.close.assert_called_once()
        self.assertEqual(result.exception.code, "key_missing")
