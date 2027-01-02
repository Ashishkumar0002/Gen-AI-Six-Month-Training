import os, unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch
from language import read_csv, sample_rows, local_mask, _azure_pipeline
from insights import product_table, overview
from settings import MISSING_CONFIG, get_settings

class FakeLanguage:
    """Fake SDK client for tests only; deliberately fails one PII row."""
    def __init__(self):
        self.inputs=[]
    def detect_language(self,documents):
        self.inputs.append(("detect",documents))
        return [Obj(id=d["id"],is_error=False,primary_language=Obj(iso6391_name="en")) for d in documents]
    def recognize_pii_entities(self,documents):
        self.inputs.append(("pii",documents))
        return [Obj(id=d["id"],is_error=d["id"]=="1",redacted_text="Safe redacted review",entities=[]) for d in documents]
    def analyze_sentiment(self,documents,show_opinion_mining=False):
        assert show_opinion_mining
        self.inputs.append(("sentiment",documents))
        return [Obj(id=d["id"],is_error=False,sentiment="neutral",
                    confidence_scores=Obj(positive=.1,neutral=.8,negative=.1),sentences=[]) for d in documents]
    def extract_key_phrases(self,documents):
        self.inputs.append(("phrases",documents))
        return [Obj(id=d["id"],is_error=False,key_phrases=["safe topic"]) for d in documents]

class Tests(unittest.TestCase):
    def test_synthetic_sample(self):
        self.assertEqual(len(sample_rows()),36)
    def test_csv_validation(self):
        for raw in [b"",b"product,wrong\na,b",b"product,review\n,,x",b"product,review\nabc,"]:
            with self.assertRaises(ValueError):read_csv(raw)
    def test_local_mask(self):
        text,flags=local_mask("Mail fake@example.invalid or +91 90000 00000.")
        self.assertNotIn("fake@example",text)
        self.assertNotIn("90000",text)
        self.assertEqual(set(flags),{"email","phone"})
    def test_pipeline_batch_order_privacy_and_skip(self):
        rows=[{"id":str(i),"product":"Synthetic","review":"secret@example.invalid"} for i in range(1,8)]
        fake=FakeLanguage()
        result,skipped=_azure_pipeline(rows,fake)
        self.assertEqual(skipped,1)
        self.assertEqual(len(result),6)
        self.assertNotIn("1",{r["id"] for r in result})
        self.assertTrue(all(len(docs)<=5 for _,docs in fake.inputs))
        self.assertNotIn("secret@example.invalid",str(fake.inputs))
        for step,docs in fake.inputs:
            if step in ("sentiment","phrases"):
                self.assertTrue(all(d["text"]=="Safe redacted review" for d in docs))
        self.assertEqual(overview(result)["total"],6)
        self.assertEqual(product_table(result)["Reviews"].sum(),6)
    def test_missing_config(self):
        with patch("settings.load_dotenv"),patch.dict(os.environ,{k:"" for k in ("AZURE_AI_SERVICES_ENDPOINT","AZURE_OPENAI_ENDPOINT","AZURE_OPENAI_API_KEY","AZURE_OPENAI_DEPLOYMENT","AZURE_AI_LANGUAGE_KEY")}):
            with self.assertRaisesRegex(ValueError,MISSING_CONFIG):get_settings()
    def test_streamlit_missing_guard(self):
        from streamlit.testing.v1 import AppTest
        with patch("settings.load_dotenv"),patch.dict(os.environ,{k:"" for k in ("AZURE_AI_SERVICES_ENDPOINT","AZURE_OPENAI_ENDPOINT","AZURE_OPENAI_API_KEY","AZURE_OPENAI_DEPLOYMENT","AZURE_AI_LANGUAGE_KEY")}):
            at=AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),default_timeout=15).run()
            self.assertFalse(at.exception)
            self.assertEqual(at.error[0].value,MISSING_CONFIG)
            self.assertEqual(len(at.button),0)
if __name__=="__main__":unittest.main()
