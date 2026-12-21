import json
import re
import struct
from html.parser import HTMLParser
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        shutil.copyfile(ROOT / "README.md", self.root / "README.md")

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_each_public_page_describes_its_own_web_app_and_preview(self):
        class Tags(HTMLParser):
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "meta":
                    tags[attrs.get("name") or attrs.get("property")] = attrs.get("content")
                if tag == "link" and attrs.get("rel") == "canonical":
                    tags["canonical"] = attrs["href"]

        build(self.root)
        site = self.root / "dist"
        base = "https://coolcode.ca/airpair/"
        image = (site / "share.png").read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", image[16:24]), (1200, 630))
        descriptions = set()
        for path, keyword in [("", "AQHI"), ("airnow/", "Washington"), ("taiwan/", "Taiwan")]:
            html = (site / path / "index.html").read_text(encoding="utf-8")
            tags = {}
            Tags().feed(html)
            title = re.search(r"<title>(.*?)</title>", html)[1]
            descriptions.add(tags["description"])
            self.assertIn(keyword, title)
            self.assertEqual(tags["canonical"], base + path)
            self.assertEqual(tags["og:url"], tags["canonical"])
            self.assertEqual(tags["twitter:card"], "summary_large_image")
            for kind in ("og:", "twitter:"):
                self.assertEqual(tags[kind+"title"], title)
                self.assertEqual(tags[kind+"description"], tags["description"])
                self.assertEqual(tags[kind+"image"], base + "share.png")
                self.assertTrue(tags[kind+"image:alt"])
            [record] = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
            app = json.loads(record)
            self.assertEqual(app["@type"], "WebApplication")
            self.assertEqual(app["url"], tags["canonical"])
            self.assertEqual(app["description"], tags["description"])
            self.assertEqual(app["image"], tags["og:image"])
        self.assertEqual(len(descriptions), 3)

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_requires_a_source_sentence_and_a_guide_note(self):
        (self.root / "README.md").write_text("# A tool")
        with self.assertRaisesRegex(ValueError, "README note"):
            metadata(self.root)
        self.edit(data_info={"mode": "local", "detail": ""})
        with self.assertRaisesRegex(ValueError, "homepage card"):
            metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
