import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from pydantic import ValidationError
from schema import ProductListing, check_listing
from copywriter import (few_shot_messages, generate_listing, load_products,
                        product_facts, write_copy, batch_listings)
import json


class CopyTests(unittest.TestCase):
    def setUp(self):
        # Mock environment loading so regression tests never read real secrets.
        dotenv = patch("copywriter.dotenv_values", return_value={})
        effort = patch.dict("os.environ", {"REASONING_EFFORT": ""})
        dotenv.start()
        effort.start()
        self.addCleanup(dotenv.stop)
        self.addCleanup(effort.stop)
        self.products = load_products()
        self.example = ProductListing.model_validate(json.loads(few_shot_messages()[1]["content"]))

    def test_products(self):
        self.assertEqual(len(self.products), 6)
        self.assertNotIn("1299", product_facts(self.products[0]))

    def test_examples(self):
        for message in few_shot_messages()[1::2]:
            listing = ProductListing.model_validate(json.loads(message["content"]))
            self.assertEqual(check_listing(listing, {}), [])

    def test_invalid_category(self):
        with self.assertRaises(ValidationError):
            ProductListing.model_validate({**self.example.model_dump(), "category": "Bestsellers"})

    def test_rules(self):
        bad = self.example.model_copy(update={"title": "Best ShopNest box Rs. 1299"})
        self.assertGreaterEqual(len(check_listing(bad, self.products[0])), 3)

    def test_three_levels(self):
        client = Mock()
        client.responses.create.return_value = NS(output_text="test", usage=NS(total_tokens=12))
        for level in (1, 2, 3):
            self.assertEqual(write_copy(client, "demo", self.products[0], level), ("test", 12))
        args = client.responses.create.call_args.kwargs
        self.assertFalse(args["store"])
        self.assertTrue(isinstance(args["input"], list))

    def test_structured(self):
        client = Mock()
        client.responses.parse.return_value = NS(output_parsed=self.example, usage=NS(total_tokens=11))
        listing, tokens = generate_listing(client, "demo", self.products[0])
        self.assertEqual(tokens, 11)
        self.assertIsInstance(listing, ProductListing)
        self.assertIs(client.responses.parse.call_args.kwargs["text_format"], ProductListing)

    def test_batch_failure_isolated(self):
        client = Mock()
        client.responses.parse.side_effect = [ValueError("demo failure"),
            NS(output_parsed=self.example, usage=NS(total_tokens=11))]
        results,total = batch_listings(client, "demo", self.products[:2])
        self.assertIn("error", results[0])
        self.assertIn("listing", results[1])
        self.assertEqual(total, 11)

if __name__ == "__main__":
    unittest.main()
