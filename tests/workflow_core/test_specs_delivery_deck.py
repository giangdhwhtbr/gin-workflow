"""`gin specs delivery render --decks`: one slide deck per language (gin-workflow-dsu6, US-5)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_specs_delivery as base  # noqa: E402
from delivery_fixtures import write_bytes  # noqa: E402
from specs_fixtures import SCRIPTS, commit_all, write  # noqa: E402
from workflow_core import executables, specs_cli, specs_delivery_deck, specs_delivery_render  # noqa: E402

HAS_PPTX = importlib.util.find_spec("pptx") is not None
RENDER_DIR = base.RENDER_DIR


def png(width: int = 40, height: int = 20) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    rows = b"".join(b"\x00" + b"\xff\xff\xff" * width for _ in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class DeckBase(unittest.TestCase):
    context = base.RenderTests.context
    configure = base.RenderTests.configure
    bilingual = base.RenderTests.bilingual
    fill = base.RenderTests.fill

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = base.make_delivery_repo(Path(self._directory.name)).resolve()
        for name in ("sign-in", "reset"):
            write_bytes(self.root, f"docs/specs/auth/assets/2026-05-11/legacy/{name}.png", png())
        commit_all(self.root, "images")
        self.bilingual()
        self.fill()

    def cli(self, *args: str) -> tuple[int, str]:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()):
            code = specs_cli.main(["delivery", "render", *args, "--repository", str(self.root)])
        return code, errors.getvalue()

    def fake_mmdc(self) -> str:
        script = Path(self._directory.name) / "mmdc"
        image = Path(self._directory.name) / "diagram.png"
        image.write_bytes(png(60, 30))
        script.write_text(f'#!/bin/sh\n[ "$1" = "-i" ] && [ -f "$2" ] && [ "$3" = "-o" ] && cp "{image}" "$4"\n')
        script.chmod(script.stat().st_mode | stat.S_IEXEC)
        return str(script)


@unittest.skipUnless(HAS_PPTX, "python-pptx is not installed")
class DeckTests(DeckBase):
    def read(self, lang: str):
        from pptx import Presentation
        return Presentation(str(self.root / RENDER_DIR / f"deck-{lang}.pptx"))

    @staticmethod
    def texts(slide) -> list[str]:
        return [shape.text_frame.text for shape in slide.shapes if shape.has_text_frame]

    def test_render_decks_writes_one_deck_per_language(self):
        # REQ US-5 AC1
        with mock.patch.object(executables, "tool", return_value=None):
            code, _ = self.cli("--decks")
        self.assertEqual(0, code)
        folder = self.root / RENDER_DIR
        self.assertEqual({"delivery.html", "deck-en.pptx", "deck-vi.pptx"}, {p.name for p in folder.iterdir()})
        for lang in ("en", "vi"):
            presentation = self.read(lang)
            self.assertEqual((12192000, 6858000), (presentation.slide_width, presentation.slide_height))

    def test_deck_slides_title_purpose_screens_and_six_statement_requirements(self):
        # REQ US-5 AC2
        statements = [f"The system SHALL do thing {n}." for n in range(1, 8)]
        chapters = [{"title": "Auth", "purpose": "Staff sign in.",
                     "screens": [{"title": "Sign-in form", "image": png(),
                                  "boxes": [{"n": 1, "x": 10, "y": 20, "w": 30, "h": 8, "label": "Email field"}],
                                  "use_case": "Sign-in"}],
                     "diagrams": [], "requirements": statements}]
        data, left = specs_delivery_deck.deck("en", "Acme", "2026-01-02", chapters, None)
        self.assertEqual([], left)
        from pptx import Presentation
        slides = Presentation(io.BytesIO(data)).slides
        self.assertEqual(5, len(slides))
        self.assertEqual(["Acme", "2026-01-02"], self.texts(slides[0]))
        self.assertIn("Staff sign in.", self.texts(slides[1]))
        shapes = list(slides[2].shapes)
        self.assertEqual(1, sum(1 for s in shapes if s.shape_type == 13))
        self.assertIn("1", self.texts(slides[2]))
        self.assertIn("1. Email field", self.texts(slides[2]))
        self.assertIn("Sign-in", self.texts(slides[2]))
        counts = [len(self.texts(slides[n])[-1].splitlines()) for n in (3, 4)]
        self.assertEqual([6, 1], counts)

    def test_deck_text_uses_translations_and_fallbacks_of_the_page(self):
        # REQ US-5 AC2
        code, _ = self.cli("--decks")
        self.assertEqual(0, code)
        every = [t for s in self.read("vi").slides for t in self.texts(s)]
        self.assertTrue(any("VI body auth/purpose" in t for t in every), every)
        self.assertTrue(any("1. Email field" in t for t in every))

    def test_diagram_slide_when_mmdc_draws_it(self):
        with mock.patch.object(executables, "tool", return_value=self.fake_mmdc()):
            code, errors = self.cli("--decks")
        self.assertEqual((0, ""), (code, errors))
        pictures = [s for slide in self.read("en").slides for s in slide.shapes if s.shape_type == 13]
        self.assertEqual(2 + 2, len(pictures))  # two screens and two diagrams

    def test_diagram_left_out_without_mmdc(self):
        with mock.patch.object(executables, "tool", return_value=None):
            code, errors = self.cli("--decks")
        self.assertEqual(0, code)
        self.assertIn("diagram left out of the deck: auth/diagrams/login-activity (en)", errors)
        self.assertIn("billing/diagrams/invoice-state (vi)", errors)


class DeckAlwaysTests(DeckBase):
    def test_missing_pptx_exits_2_with_install_command_and_writes_nothing(self):
        # REQ US-5 AC3
        with mock.patch.dict(sys.modules, {"pptx": None}):
            code, errors = self.cli("--decks")
        self.assertEqual(2, code)
        self.assertIn("Install it with: python3 -m pip install python-pptx", errors)
        self.assertFalse((self.root / RENDER_DIR).exists())

    def test_render_without_decks_does_not_import_pptx(self):
        # REQ US-5 AC4
        code = ("import sys; from workflow_core import specs_cli; "
                f"c = specs_cli.main(['delivery', 'render', '--repository', {str(self.root)!r}]); "
                "print(c, 'pptx' in sys.modules)")
        done = subprocess.run([sys.executable, "-c", code], cwd=SCRIPTS, text=True, capture_output=True, check=False)
        self.assertEqual("0 False", done.stdout.strip().splitlines()[-1], done.stdout + done.stderr)
        self.assertTrue((self.root / RENDER_DIR / "delivery.html").is_file())


if __name__ == "__main__":
    unittest.main()
