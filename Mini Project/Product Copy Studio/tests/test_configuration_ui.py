"""Run the actual Streamlit entry point against synthetic settings and mock APIs."""
import os
import unittest
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from streamlit.testing.v1 import AppTest

from copywriter import CONFIG_GUIDANCE, few_shot_messages, get_settings
from schema import ProductListing

ROOT = Path(__file__).resolve().parents[1]
DUMMY = {
    "AZURE_OPENAI_ENDPOINT": "https://demo.openai.azure.com",
    "AZURE_OPENAI_API_KEY": "dummy-test-key",
    "AZURE_OPENAI_DEPLOYMENT": "demo-model",
    "REASONING_EFFORT": "",
}


class ConfigurationUITests(unittest.TestCase):
    def setUp(self):
        self.dotenv = patch("copywriter.dotenv_values", return_value={})
        self.dotenv_mock = self.dotenv.start()
        self.addCleanup(self.dotenv.stop)
        self.client = Mock()
        self.factory = patch("copywriter.create_client", return_value=self.client)
        self.factory_mock = self.factory.start()
        self.addCleanup(self.factory.stop)
        self.example = ProductListing.model_validate(json.loads(few_shot_messages()[1]["content"]))
        self.client.responses.create.return_value = SimpleNamespace(
            output_text="Mock generated description", usage=SimpleNamespace(total_tokens=12)
        )
        self.client.responses.parse.return_value = SimpleNamespace(
            output_parsed=self.example, usage=SimpleNamespace(total_tokens=11)
        )

    def app(self):
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        self.assertEqual(len(app.exception), 0)
        return app

    def test_missing_credentials_show_guidance_for_each_action(self):
        with patch.dict(os.environ, {**DUMMY, "AZURE_OPENAI_ENDPOINT": "", "AZURE_OPENAI_API_KEY": ""}):
            app = self.app()
            self.assertEqual(len(app.tabs), 3)
            for index in range(3):
                self.assertFalse(app.button[index].disabled)
                app.button[index].click().run()
                self.assertEqual(len(app.exception), 0)
                self.assertTrue(any(CONFIG_GUIDANCE in message.value for message in app.warning))
            self.factory_mock.assert_not_called()
            self.client.responses.create.assert_not_called()
            self.client.responses.parse.assert_not_called()

    def test_partial_or_placeholder_settings_do_not_initialize_client(self):
        for changes in (
            {"AZURE_OPENAI_API_KEY": ""},
            {"AZURE_OPENAI_ENDPOINT": ""},
            {"AZURE_OPENAI_API_KEY": "<your-key>"},
            {"AZURE_OPENAI_API_KEY": "your_api_key"},
            {"AZURE_OPENAI_DEPLOYMENT": ""},
            {"AZURE_OPENAI_ENDPOINT": "https://example.invalid"},
        ):
            with self.subTest(changes=changes), patch.dict(os.environ, {**DUMMY, **changes}):
                with self.assertRaisesRegex(RuntimeError, "Please configure"):
                    get_settings()

    def test_dotenv_edits_are_picked_up_on_next_ui_rerun(self):
        # Synthetic values only; leave real process environment alone afterward.
        with patch.dict(os.environ, {}):
            for key in DUMMY:
                os.environ.pop(key, None)
            self.dotenv_mock.return_value = {}
            app = self.app()
            app.button[1].click().run()
            self.assertTrue(any(CONFIG_GUIDANCE in message.value for message in app.warning))
            self.factory_mock.assert_not_called()
            self.dotenv_mock.return_value = DUMMY
            app.button[1].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(self.client.responses.parse.call_count, 1)
            self.assertTrue(any(m.value == self.example.title for m in app.subheader))
            self.assertNotIn("AZURE_OPENAI_API_KEY", os.environ)

    def test_configured_app_generates_all_three_actual_entry_paths(self):
        with patch.dict(os.environ, DUMMY):
            app = self.app()
            self.assertEqual(self.client.responses.create.call_count, 0)
            self.assertEqual(self.client.responses.parse.call_count, 0)
            app.button[0].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(self.client.responses.create.call_count, 3)
            self.assertTrue(any("Mock generated description" in m.value for m in app.markdown))
            app.button[1].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(self.client.responses.parse.call_count, 1)
            self.assertTrue(any(m.value == self.example.title for m in app.subheader))
            app.button[2].click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(self.client.responses.parse.call_count, 7)
            self.assertEqual(len(app.dataframe), 1)
            self.assertEqual(len(app.dataframe[0].value), 6)
            self.assertTrue(all(c.kwargs["model"] == "demo-model" for c in self.client.responses.create.call_args_list))
            self.assertTrue(all(c.kwargs["model"] == "demo-model" for c in self.client.responses.parse.call_args_list))


if __name__ == "__main__":
    unittest.main()
