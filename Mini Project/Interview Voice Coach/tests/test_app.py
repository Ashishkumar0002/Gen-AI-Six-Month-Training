import os
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from coach import AnswerFeedback, STAR

ROOT = Path(__file__).resolve().parents[1]
EMPTY_CONFIG = {"AZURE_OPENAI_ENDPOINT": "", "AZURE_OPENAI_API_KEY": "",
    "AZURE_OPENAI_DEPLOYMENT": "", "AZURE_SPEECH_REGION": "", "AZURE_SPEECH_KEY": "",
    "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false"}
FAKE_CONFIG = {"AZURE_OPENAI_ENDPOINT": "https://example.openai.azure.com", "AZURE_OPENAI_API_KEY": "test-only",
    "AZURE_OPENAI_DEPLOYMENT": "mock-model", "AZURE_SPEECH_REGION": "eastus2",
    "AZURE_SPEECH_KEY": "test-only", "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false"}

class AppGuardTests(unittest.TestCase):
    def test_missing_config_stops_before_cloud_actions(self):
        # Explicitly mock dotenv: no secrets are read, even if someone later adds a .env.
        with patch.dict(os.environ, EMPTY_CONFIG, clear=False), patch("dotenv.load_dotenv"):
            result = AppTest.from_file(str(ROOT / "app.py")).run(timeout=15)
        self.assertEqual(len(result.exception), 0)
        self.assertTrue(any(w.value == "Please add API and endpoint in .env" for w in result.warning))
        self.assertEqual(len(result.button), 0)

    def test_configured_app_needs_consent_and_feedback_click(self):
        sample = AnswerFeedback(score=6, star=STAR(situation=True, task=True, action=True, result=False),
            strengths=["Concrete action"], improvements=["Mention actual result"],
            stronger_answer="I tested the feature.", follow_up_question="What happened next?")
        with patch.dict(os.environ, FAKE_CONFIG, clear=False), patch("dotenv.load_dotenv"), \
             patch("coach.get_feedback", return_value=sample) as feedback, patch("speech.speak") as voice:
            page = AppTest.from_file(str(ROOT / "app.py")).run(timeout=15)
            self.assertEqual(len(page.exception), 0)
            self.assertTrue(next(b for b in page.button if b.label == "Get feedback").disabled)
            page.checkbox[0].check().run()
            page.text_area[0].set_value("I tested the feature.").run()
            feedback.assert_not_called()
            voice.assert_not_called()
            next(b for b in page.button if b.label == "Get feedback").click().run(timeout=15)
            self.assertEqual(len(page.exception), 0)
            feedback.assert_called_once()
            voice.assert_not_called()
            self.assertTrue(any(m.label == "Practice score (out of 10)" and m.value == "6"
                                for m in page.metric))

if __name__ == "__main__":
    unittest.main()
