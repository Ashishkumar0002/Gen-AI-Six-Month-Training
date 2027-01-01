"""Offline UI regression tests using Streamlit's app entry point."""
import os
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest
from advisor import CONFIG_MESSAGE, ConfigurationError, get_settings

APP = Path(__file__).resolve().parents[1] / "app.py"
EMPTY = {"AZURE_OPENAI_ENDPOINT": "", "AZURE_OPENAI_API_KEY": "",
         "AZURE_OPENAI_DEPLOYMENT": "", "REASONING_EFFORT": ""}
VALID = {"AZURE_OPENAI_ENDPOINT": "https://synthetic.openai.azure.com",
         "AZURE_OPENAI_API_KEY": "mock-key", "AZURE_OPENAI_DEPLOYMENT": "mock-model",
         "REASONING_EFFORT": ""}


class ConfigurationUITests(unittest.TestCase):
    def test_missing_config_chat_response(self):
        with patch.dict(os.environ, EMPTY), patch("advisor.dotenv_values", return_value={}), patch("advisor.create_client") as client:
            at = AppTest.from_file(str(APP), default_timeout=25).run()
            self.assertEqual(len(at.exception), 0)
            self.assertFalse(at.checkbox[0].value)
            at.chat_input[0].set_value("What course is good for Python?").run()
            self.assertEqual(len(at.exception), 0)
            self.assertIn(CONFIG_MESSAGE, at.session_state.messages[-1]["content"])
            self.assertEqual(at.session_state.messages[-1]["role"], "assistant")
            client.assert_not_called()

    def test_placeholder_configuration(self):
        settings = dict(VALID, AZURE_OPENAI_API_KEY="your_api_key")
        with patch.dict(os.environ, settings), patch("advisor.dotenv_values", return_value={}):
            with self.assertRaisesRegex(ConfigurationError, "AZURE_OPENAI_API_KEY"):
                get_settings()

    def test_configured_model_stream_and_usage(self):
        client = Mock()
        usage = NS(input_tokens=12, output_tokens=4, total_tokens=16,
                   output_tokens_details=NS(reasoning_tokens=0))
        client.responses.create.return_value = iter([
            NS(type="response.output_text.delta", delta="Synthetic model response"),
            NS(type="response.completed", response=NS(usage=usage)),
        ])
        with patch.dict(os.environ, VALID), patch("advisor.dotenv_values", return_value={}), patch("advisor.create_client", return_value=client):
            at = AppTest.from_file(str(APP), default_timeout=25).run()
            self.assertEqual(len(at.exception), 0)
            at.chat_input[0].set_value("Which course suits a programmer?").run()
            self.assertEqual(len(at.exception), 0)
            self.assertEqual(at.session_state.messages[-1]["content"], "Synthetic model response")
            self.assertEqual(at.session_state.last_usage["total"], 16)
            client.responses.create.assert_called_once()
            self.assertEqual(client.responses.create.call_args.kwargs["model"], "mock-model")

    def test_explicit_offline_demo_still_works(self):
        with patch.dict(os.environ, EMPTY), patch("advisor.dotenv_values", return_value={}), patch("advisor.create_client") as client:
            at = AppTest.from_file(str(APP), default_timeout=25).run()
            at.checkbox[0].check().run()
            at.chat_input[0].set_value("I want Python").run()
            self.assertEqual(len(at.exception), 0)
            self.assertIn("Python Foundations", at.session_state.messages[-1]["content"])
            client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
