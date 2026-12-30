"""Tests for credential storage and research workflow boundaries."""
import unittest
from unittest.mock import patch

from backend.app import integrations


class IntegrationStorageTests(unittest.TestCase):
    @patch("backend.app.integrations.keyring")
    def test_saves_and_reports_only_configuration_state(self, kr):
        integrations.save_api_key("gemini", "abcdefghijklmnop")
        kr.set_password.assert_called_once_with(integrations.SERVICE, "gemini", "abcdefghijklmnop")
        kr.get_password.return_value = "abcdefghijklmnop"
        entry = next(x for x in integrations.configured_providers() if x["id"] == "gemini")
        self.assertTrue(entry["configured"])
        self.assertNotIn("api_key", entry)
        self.assertNotIn("abcdefghijklmnop", str(entry))

    def test_tavily_is_no_longer_a_supported_integration(self):
        with self.assertRaises(ValueError):
            integrations.save_api_key("tavily", "abcdefghijklmnop")

    def test_rejects_unknown_provider(self):
        with self.assertRaises(ValueError):
            integrations.save_api_key("unknown", "abcdefghijklmnop")

    def test_rejects_short_or_whitespace_keys(self):
        for value in ("short", "abcdefghijkl mnop"):
            with self.assertRaises(ValueError):
                integrations.save_api_key("gemini", value)


if __name__ == "__main__":
    unittest.main()
