import json
import unittest
from pathlib import Path

from src.lines import normalize

CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf-8"))


class AcceptanceTests(unittest.TestCase):
    def test_approved_examples(self):
        ids = [row["id"] for row in CASES]
        self.assertGreater(len(ids), 0)
        self.assertEqual(len(ids), len(set(ids)))
        for row in CASES:
            with self.subTest(case=row["id"]):
                self.assertEqual(list(normalize(row["input"])), row["expected"])

    def test_reprocessing_preserves_result(self):
        for row in CASES:
            with self.subTest(case=row["id"]):
                self.assertEqual(list(normalize(row["expected"])), row["expected"])
