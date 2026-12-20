"""Every passage the READMEs quote from a source is recorded in evidence/sources.json (standard library only)."""
import json
import pathlib
import re
import unittest

CH = pathlib.Path(__file__).resolve().parent.parent
norm = lambda s: re.sub(r"\s+", " ", s.replace("\u2019", "'")).strip()


def quoted(text):
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    pairs = re.findall(r"\"([^\"\n]*)\"|\u201c([^\u201d\n]*)\u201d", text)
    return [q for q in (a or b for a, b in pairs) if len(q) >= 25 and re.search(r"[A-Za-z]{3}", q)]


class Quotes(unittest.TestCase):
    def test_every_quote_is_in_sources(self):
        known = [norm(q["text"]) for s in json.loads((CH / "evidence" / "sources.json").read_text(encoding="utf-8"))["sources"] for q in s["quotes"]]
        found = 0
        for page in ("README.md", "README-CN.md"):
            for q in quoted((CH / page).read_text(encoding="utf-8")):
                found += 1
                self.assertTrue(any(norm(q) in k for k in known), f"{page}: not in evidence/sources.json: {q[:90]}")
        self.assertGreaterEqual(found, 20)


if __name__ == "__main__":
    unittest.main()
