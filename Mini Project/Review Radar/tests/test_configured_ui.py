"""Configured UI tests with synthetic fake clients, never Azure."""
import json, unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from llm import summarize_product, compare_labels, ProductSummary, LabelSet
from test_review_radar import FakeLanguage

class FakeModel:
    def __init__(self):
        self.payloads=[]
        self.responses=Obj(parse=self.parse)
    def parse(self,model,input,text_format,max_output_tokens):
        payload=json.loads(input[-1]["content"])
        self.payloads.append(payload)
        if text_format==ProductSummary:
            return Obj(output_parsed=ProductSummary(verdict="Based on the review",praise=[],complaints=[],actions=["Check product quality"]))
        if text_format==LabelSet:
            return Obj(output_parsed=LabelSet(labels=[{"id":r["id"],"sentiment":"positive"} for r in payload]))
        raise AssertionError("Unexpected schema")

class ConfiguredTests(unittest.TestCase):
    def test_configured_ui_runs_only_on_click(self):
        cfg={"AZURE_OPENAI_DEPLOYMENT":"synthetic"}
        with patch("settings.get_settings",return_value=cfg),patch("settings.language_client",return_value=FakeLanguage()) as factory:
            at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=25).run()
            self.assertFalse(at.exception)
            self.assertFalse(factory.called)
            self.assertTrue(at.button[0].disabled)
            at.checkbox[0].check().run()
            self.assertFalse(factory.called)
            at.button[0].click().run()
            self.assertTrue(factory.called)
            self.assertFalse(at.exception)
            self.assertEqual(at.metric[0].value,"35")

    def test_foundry_summary_and_compare_are_redacted_and_structured(self):
        rows=[{"id":"1","product":"Fictional","text":"great [REDACTED]","sentiment":"positive","raw":"raw@example.invalid"}]
        model=FakeModel()
        summary=summarize_product(rows,"Fictional",model,"synthetic")
        self.assertEqual(summary["verdict"],"Based on the review")
        labels=compare_labels(rows,model,"synthetic")
        self.assertTrue(labels[0]["Agree"])
        self.assertNotIn("raw@example.invalid",str(model.payloads))
if __name__=="__main__":
    unittest.main()
