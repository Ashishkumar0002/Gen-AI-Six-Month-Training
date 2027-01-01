import os
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from advisor import (MAX_TURNS, build_instructions, contains_obvious_personal_details,
                     get_settings, reasoning_options, stream_reply)


class AdvisorTests(unittest.TestCase):
    def test_catalogue(self):
        prompt = build_instructions()
        self.assertEqual(prompt.count("| fee INR "), 8)
        self.assertIn("fee INR 18,000", prompt)
        self.assertIn("5 January 2027", prompt)
        self.assertIn("Python Foundations", prompt)
        self.assertNotIn("{{COURSE_CATALOGUE}}", prompt)

    def test_reasoning(self):
        self.assertEqual(reasoning_options(""), {})
        self.assertEqual(reasoning_options("low"), {"reasoning": {"effort": "low"}})
        with self.assertRaises(RuntimeError):
            reasoning_options("invalid")

    @patch("advisor.dotenv_values", return_value={})
    def test_missing_settings(self, _):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "AZURE_OPENAI_API_KEY"):
                get_settings()

    @patch("advisor.dotenv_values", return_value={})
    def test_reject_non_azure_endpoint(self, _):
        with patch.dict(os.environ, {
            "AZURE_OPENAI_ENDPOINT": "https://example.invalid/",
            "AZURE_OPENAI_API_KEY": "dummy",
            "AZURE_OPENAI_DEPLOYMENT": "dummy"
        }, clear=True):
            with self.assertRaisesRegex(RuntimeError, "HTTPS Azure"):
                get_settings()

    def test_privacy(self):
        self.assertTrue(contains_obvious_personal_details("Call 9876543210"))
        self.assertTrue(contains_obvious_personal_details("demo@example.com"))
        self.assertFalse(contains_obvious_personal_details("I have BCom and want SQL."))

    def test_stream_and_budget(self):
        usage = {}
        client = Mock()
        final = NS(input_tokens=21, output_tokens=5, total_tokens=26,
                   output_tokens_details=NS(reasoning_tokens=2))
        client.responses.create.return_value = iter([
            NS(type="response.output_text.delta", delta="Hello"),
            NS(type="response.completed", response=NS(usage=final))
        ])
        history = [{"role": role, "content": "example"} for _ in range(15)
                   for role in ("user", "assistant")]
        result = "".join(stream_reply(client, "demo", "rules", history, "low", usage))
        self.assertEqual(result, "Hello")
        args = client.responses.create.call_args.kwargs
        self.assertLessEqual(len(args["input"]), MAX_TURNS * 2)
        self.assertEqual(args["max_output_tokens"], 4000)
        self.assertFalse(args["store"])
        self.assertTrue(args["stream"])
        self.assertNotIn("temperature", args)
        self.assertEqual(usage["total"], 26)

    def test_incomplete(self):
        client = Mock()
        client.responses.create.return_value = iter([
            NS(type="response.output_text.delta", delta="Hi"),
            NS(type="response.incomplete", response=NS(usage=None))
        ])
        result = "".join(stream_reply(client, "demo", "rules", [], "", {}))
        self.assertIn("ended early", result)


if __name__ == "__main__":
    unittest.main()
