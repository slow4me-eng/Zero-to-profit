import os
import unittest
from unittest.mock import patch

from app.brain import _provider_config


class ProviderConfigTests(unittest.TestCase):
    def test_openai_key_is_never_passed_to_gemini(self):
        env = {"OPENAI_API_KEY": "openai-test-key", "OPENAI_MODEL": "gpt-test"}
        with patch.dict(os.environ, env, clear=True):
            config = _provider_config()
        self.assertEqual(config["provider"], "openai")
        self.assertEqual(config["api_key"], "openai-test-key")
        self.assertEqual(config["model"], "gpt-test")

    def test_gemini_is_preferred_when_gemini_key_exists(self):
        env = {"OPENAI_API_KEY": "openai-test-key", "GEMINI_API_KEY": "gemini-test-key"}
        with patch.dict(os.environ, env, clear=True):
            config = _provider_config()
        self.assertEqual(config["provider"], "gemini")
        self.assertEqual(config["api_key"], "gemini-test-key")

    def test_missing_keys_disable_model_provider(self):
        with patch.dict(os.environ, {}, clear=True):
            config = _provider_config()
        self.assertEqual(config["provider"], "none")


if __name__ == "__main__":
    unittest.main()
