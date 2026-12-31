"""The documents say the same thing, in the same order, in the three languages."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGUAGES = ("en", "pt-BR", "es")
READMES = ("README.md", "README.pt-BR.md", "README.es.md")
LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"#{1,6} ")


def without_code(text: str) -> str:
    return re.sub(r"^```.*?^```$", "```", text, flags=re.MULTILINE | re.DOTALL)


def shape(text: str) -> list[str]:
    """The kind of each line, such as heading, table row or item, without its words."""
    kinds = []
    for line in without_code(text).splitlines():
        heading = HEADING.match(line)
        if heading:
            kinds.append(heading.group().strip())
        elif line.startswith("|"):
            kinds.append(f"row of {line.count('|')}")
        else:
            kinds.append(re.sub(r"\d+", "1", line[:2]) if re.match(r"- |\d\.|```", line) else "text" if line else "")
    return kinds


def anchors(text: str) -> set[str]:
    titles = [line.lstrip("# ") for line in without_code(text).splitlines() if HEADING.match(line)]
    return {re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-") for title in titles}


def documents() -> list[Path]:
    return [ROOT / name for name in READMES] + sorted((ROOT / "docs").rglob("*.md"))


class DocumentsTest(unittest.TestCase):
    def assert_same_shape(self, paths: list[Path]) -> None:
        original = shape(paths[0].read_text(encoding="utf-8"))
        for path in paths[1:]:
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertEqual(original, shape(path.read_text(encoding="utf-8")))

    def test_every_language_has_the_same_files(self) -> None:
        names = [sorted(path.name for path in (ROOT / "docs" / language).iterdir()) for language in LANGUAGES]
        self.assertTrue(names[0])
        self.assertEqual([names[0]] * len(LANGUAGES), names)

    def test_translations_have_the_same_shape(self) -> None:
        self.assert_same_shape([ROOT / name for name in READMES])
        for path in sorted((ROOT / "docs" / "en").iterdir()):
            self.assert_same_shape([ROOT / "docs" / language / path.name for language in LANGUAGES])

    def test_readmes_show_the_same_commands(self) -> None:
        commands = [
            re.findall(r"^```.*?^```$", (ROOT / name).read_text(encoding="utf-8"), re.M | re.S) for name in READMES
        ]
        self.assertTrue(commands[0])
        first_words = [[[line.split(" ")[0] for line in block.splitlines()] for block in blocks] for blocks in commands]
        self.assertEqual([first_words[0]] * len(READMES), first_words)

    def test_links_lead_somewhere(self) -> None:
        for path in documents():
            for link in LINK.findall(path.read_text(encoding="utf-8")):
                if link.startswith("https://"):
                    continue
                with self.subTest(path=path.relative_to(ROOT), link=link):
                    name, _, anchor = link.partition("#")
                    target = path.parent / name if name else path
                    self.assertTrue(target.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(target.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
