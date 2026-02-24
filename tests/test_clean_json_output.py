import json
import unittest

from src.core.utils import clean_json_output


class TestCleanJsonOutput(unittest.TestCase):
    def test_extracts_json_from_markdown_fence(self):
        raw = """
Here is the JSON:
```json
{"facts": []}
```
""".strip()
        out = clean_json_output(raw)
        self.assertEqual(json.loads(out), {"facts": []})

    def test_extracts_bracketed_object_from_leading_text(self):
        raw = "Sure! Here you go: {\"facts\": []} Thanks."
        out = clean_json_output(raw)
        self.assertEqual(json.loads(out), {"facts": []})

    def test_extracts_bracketed_array_from_leading_text(self):
        raw = "Preamble... [1, 2, 3] postscript"
        out = clean_json_output(raw)
        self.assertEqual(json.loads(out), [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
