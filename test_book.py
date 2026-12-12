import importlib.util
import io
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from guide import render
from prepare_book import chunks, epub_units, text_units


HERE = Path(__file__).parent


class ReadingTests(unittest.TestCase):
    def test_text(self):
        source = HERE / "sample.md"
        units = list(text_units(source, None))
        self.assertEqual(len(units), 1)
        self.assertIn("薄荷", units[0][2])
        raw = units[0][2] * 120
        parts = list(chunks(raw))
        self.assertEqual("".join(parts), raw)
        self.assertTrue(all(0 < len(p) <= 5500 for p in parts))

    def test_guide(self):
        index = dict(title="<标题>", units=[dict(location="第 1 页")], sha256="a" * 64)
        notes = json.loads((HERE / "notes.json").read_text(encoding="utf-8"))
        page = render(index, notes)
        self.assertIn("&lt;标题&gt;", page)
        self.assertEqual(page.count("<details>"), 2)
        self.assertNotIn("{{BODY}}", page)
        notes["sections"][0]["unit"] = 0
        with self.assertRaises(ValueError):
            render(index, notes)

    @unittest.skipUnless(importlib.util.find_spec("lxml"), "需要 lxml")
    def test_epub_spine(self):
        stream = io.BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.writestr("META-INF/container.xml",
                             '<container><rootfile full-path="book.opf"/></container>')
            archive.writestr("book.opf", """<package><manifest>
                <item id="one" href="part.xhtml" media-type="application/xhtml+xml"/>
                </manifest><spine><itemref idref="one"/><itemref idref="missing"/></spine></package>""")
            archive.writestr("part.xhtml", "<html><body><h1>日记</h1><p>窗台</p></body></html>")
        book = {"toc": [], "gaps": []}
        unit, = epub_units(stream, book)
        self.assertEqual(unit[:3], ("日记", "part.xhtml", "日记\n窗台"))
        self.assertEqual(book["gaps"][0]["location"], "missing")


if __name__ == "__main__":
    unittest.main()
