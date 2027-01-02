import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
from schema import ImageTags, check_tags
from vision import prepare_image, OCRLine, compare_text, draw_boxes, describe_image, parse_ocr, MAX_BYTES, get_settings
from demo import sample_results

class ShelfTests(unittest.TestCase):
    def test_prepared_resizes_and_strips_metadata(self):
        output = io.BytesIO()
        Image.new("RGB", (2200, 1100), "#abcabc").save(output, "PNG")
        result = prepare_image(output.getvalue())
        self.assertEqual(result.image.size, (1024, 512))
        self.assertEqual(Image.open(io.BytesIO(result.jpeg)).format, "JPEG")

    def test_bad_and_oversized_image(self):
        for raw in (b"", b"not an image", b"x" * (MAX_BYTES+1)):
            with self.assertRaises(ValueError):
                prepare_image(raw)

    def test_mock_mismatch_and_no_text(self):
        tags, lines = sample_results("Glass Jar")
        result = compare_text(tags.visible_text, lines)
        self.assertTrue(result["needs_review"])
        self.assertIn("750 ML", result["ocr_only"])
        self.assertIn("760 ML", result["model_only"])
        self.assertIn("750 ML", result["uncertain"])
        tags, lines = sample_results("Cast Iron Pan")
        self.assertFalse(compare_text(tags.visible_text, lines)["needs_review"])

    def test_quality_rules(self):
        tags, _ = sample_results("Copper Bottle")
        self.assertEqual(check_tags(tags), [])
        changed = tags.model_copy(update={"alt_text": "Image of " + "x"*125, "search_tags": ["Wrong"]})
        self.assertGreaterEqual(len(check_tags(changed)), 3)

    def test_ocr_parse_and_boxes(self):
        point = SimpleNamespace(x=10,y=20)
        line = SimpleNamespace(text="LABEL", words=[SimpleNamespace(confidence=.8), SimpleNamespace(confidence=1.0)],
                               bounding_polygon=[point, SimpleNamespace(x=50,y=20), SimpleNamespace(x=50,y=50)])
        result = SimpleNamespace(read=SimpleNamespace(blocks=[SimpleNamespace(lines=[line])]))
        found = parse_ocr(result)
        self.assertAlmostEqual(found[0].confidence, .9)
        original = Image.new("RGB",(100,100))
        after = draw_boxes(original, found)
        self.assertNotEqual(after.getpixel((10,20)), original.getpixel((10,20)))

    def test_missing_settings_fail_closed(self):
        with patch("dotenv.dotenv_values", return_value={}), patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Please add API and endpoint in .env"):
                get_settings()
        with patch("dotenv.dotenv_values", return_value={"AZURE_OPENAI_ENDPOINT":"https://your-resource.openai.azure.com/", "AZURE_OPENAI_API_KEY":"", "AZURE_OPENAI_DEPLOYMENT":"mock", "AZURE_AI_SERVICES_ENDPOINT":"https://your-resource.cognitiveservices.azure.com/"}), patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Please add API and endpoint in .env"):
                get_settings()

    def test_fake_foundry_adapter(self):
        tags, _ = sample_results("Copper Bottle")
        capture = {}
        class Fake:
            def parse(self, **kwargs):
                capture.update(kwargs)
                return SimpleNamespace(output_parsed=tags, usage=SimpleNamespace(input_tokens=88))
        parsed, tokens = describe_image(b"synthetic image", "low", {"AZURE_OPENAI_DEPLOYMENT":"test"}, SimpleNamespace(responses=Fake()))
        self.assertEqual(parsed, tags)
        self.assertEqual(tokens, 88)
        self.assertEqual(capture["text_format"], ImageTags)
        self.assertEqual(capture["input"][0]["content"][1]["detail"], "low")

if __name__ == "__main__":
    unittest.main()
