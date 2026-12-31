import unittest

from tests.support import FolderTest
from veteran_audit import answers


class ParseTest(FolderTest):
    """A model may send anything. It must get a correction to make, never a crash later."""

    def test_refuses_an_answer_in_another_format(self):
        for text in (
            "no JSON here",
            "{broken}",
            '{"findings": {}}',
            '{"findings": ["text"]}',
            '{"findings": [], "strengths": 5}',
            '{"findings": [], "set_aside": "doubt"}',
            '{"findings": [], "pillars": ["dry"]}',
        ):
            with self.subTest(text=text):
                self.assert_refused("invalid_answer", answers.parse, text, "findings")

    def test_accepts_text_around_the_json_and_missing_extras(self):
        self.assertEqual(answers.parse('Here:\n```json\n{"findings": []}\n```', "findings"), {"findings": []})


if __name__ == "__main__":
    unittest.main()
