"""UI guard tests use mocks; no actual provider or user .env read."""
from pathlib import Path
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from demo import sample_results

class StreamlitGuardTests(unittest.TestCase):
    def test_missing_configuration_stops_before_analysis(self):
        with patch("vision.get_settings", side_effect=RuntimeError("Please add API and endpoint in .env")), patch("vision.describe_image") as ai, patch("vision.read_text") as ocr:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
            self.assertFalse(app.exception)
            self.assertEqual([x.value for x in app.error], ["Please add API and endpoint in .env"])
            self.assertEqual(len(app.button), 0)
            ai.assert_not_called()
            ocr.assert_not_called()

    def test_configured_app_only_runs_after_opt_in_using_injected_mocks(self):
        tags, lines = sample_results("Glass Jar")
        with patch("vision.get_settings", return_value={"synthetic": True}), patch("vision.describe_image", return_value=(tags, 88)) as ai, patch("vision.read_text", return_value=lines) as ocr:
            app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
            self.assertFalse(app.exception)
            self.assertTrue(app.button[0].disabled)
            ai.assert_not_called()
            ocr.assert_not_called()
            app.checkbox[0].check().run()
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(ai.call_count, 1)
            self.assertEqual(ocr.call_count, 1)
            self.assertTrue(any("Review differences" in x.value for x in app.warning))

if __name__ == "__main__":
    unittest.main()
