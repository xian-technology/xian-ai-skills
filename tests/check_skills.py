# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown-it-py==4.3.0", "PyYAML==6.0.4"]
# ///
"""Validate the copyable skill packages without executing examples or fetching URLs."""

import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt


ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(
    path / "SKILL.md" for path in ROOT.glob("*-skill") if path.is_dir() and any(path.iterdir())
)
MARKDOWN = MarkdownIt()


def local_links(tokens):
    for token in tokens:
        for child in token.children or ():
            destination = child.attrGet("href") or child.attrGet("src")
            if destination:
                url = urlsplit(destination)
                if url.path and not url.scheme and not url.netloc:
                    yield unquote(url.path)


class SkillPackages(unittest.TestCase):
    def test_catalog(self):
        links = local_links(MARKDOWN.parse((ROOT / "README.md").read_text()))
        catalog = {(ROOT / link).resolve() for link in links if link.rstrip("/").endswith("-skill")}
        self.assertTrue(SKILLS)
        self.assertSetEqual(catalog, {entry.parent for entry in SKILLS})

    def test_discovery(self):
        names = set()
        for entry in SKILLS:
            with self.subTest(entry=entry):
                header, metadata, body = entry.read_text().split("---\n", 2)
                self.assertEqual(header, "")
                fields = yaml.safe_load(metadata)
                name = fields["name"]
                self.assertRegex(name, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                self.assertLessEqual(len(name), 64)
                self.assertNotIn(name, names)
                names.add(name)
                self.assertIsInstance(fields["description"], str)
                self.assertTrue(fields["description"].strip())
                self.assertTrue(body.strip())

    def test_standalone_links(self):
        for entry in SKILLS:
            for page in entry.parent.rglob("*.md"):
                for link in local_links(MARKDOWN.parse(page.read_text())):
                    with self.subTest(page=page, link=link):
                        target = (page.parent / link).resolve()
                        self.assertTrue(target.is_relative_to(entry.parent), "outside skill")
                        self.assertTrue(target.is_file(), "missing resource")

    def test_python_examples_compile(self):
        for entry in SKILLS:
            for page in entry.parent.rglob("*.md"):
                for token in MARKDOWN.parse(page.read_text()):
                    if token.type == "fence" and token.info == "python":
                        with self.subTest(page=page, line=token.map[0] + 1):
                            compile(token.content, str(page), "exec")


if __name__ == "__main__":
    unittest.main()
