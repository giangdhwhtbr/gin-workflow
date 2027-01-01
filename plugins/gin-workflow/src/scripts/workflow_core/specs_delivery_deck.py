"""The customer slide deck of `gin specs delivery render --decks`: one 16:9 `.pptx` per language, python-pptx optional.

`deck` writes a title slide, then per capability a purpose slide, one slide per screen (the image fitted to the slide,
a numbered rectangle per box, the legend, the linked use case), one slide per diagram that `mmdc` can draw, and
requirement slides of at most `STATEMENTS` statements."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import io
from pathlib import Path
import subprocess
import tempfile
from types import ModuleType
from typing import Any

from .models import DependencyUnavailableError

STATEMENTS = 6
WIDTH, HEIGHT = 40 / 3, 7.5
_MMDC_SECONDS = 60


def require_pptx() -> ModuleType:
    try:
        import pptx
    except ImportError as error:
        raise DependencyUnavailableError(
            "The 'python-pptx' package is required for --decks. "
            "Install it with: python3 -m pip install python-pptx"
        ) from error
    return pptx


def _text(slide: Any, util: Any, left: float, top: float, width: float, height: float, lines: Sequence[str],
          size: int = 18, bold: bool = False) -> Any:
    box = slide.shapes.add_textbox(util.Inches(left), util.Inches(top), util.Inches(width), util.Inches(height))
    frame = box.text_frame
    frame.word_wrap = True
    for index, line in enumerate(lines):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        for run in paragraph.runs:
            run.font.size = util.Pt(size)
            run.font.bold = bold
    return box


def _picture(slide: Any, util: Any, data: bytes, left: float, top: float, width: float, height: float) -> Any:
    """The image fitted inside the area, centred, with its proportions kept."""
    picture = slide.shapes.add_picture(io.BytesIO(data), util.Inches(left), util.Inches(top))
    scale = min(util.Inches(width) / picture.width, util.Inches(height) / picture.height)
    picture.width, picture.height = int(picture.width * scale), int(picture.height * scale)
    picture.left = util.Inches(left) + (util.Inches(width) - picture.width) // 2
    picture.top = util.Inches(top) + (util.Inches(height) - picture.height) // 2
    return picture


def _boxes(slide: Any, pptx: Any, picture: Any, boxes: Sequence[Mapping[str, Any]]) -> None:
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE

    for box in boxes:
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, picture.left + int(picture.width * box["x"] / 100),
            picture.top + int(picture.height * box["y"] / 100), int(picture.width * box["w"] / 100),
            int(picture.height * box["h"] / 100))
        shape.fill.background()
        shape.line.color.rgb = RGBColor(0xD0, 0x20, 0x20)
        shape.line.width = pptx.util.Pt(2)
        frame = shape.text_frame
        frame.text = str(box["n"])
        run = frame.paragraphs[0].runs[0]
        run.font.size = pptx.util.Pt(12)
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xD0, 0x20, 0x20)


def _diagram_png(mmdc: str, source: str) -> bytes | None:
    """The diagram drawn by `mmdc -i <in> -o <out>.png`, None when it exits non-zero or cannot run."""
    with tempfile.TemporaryDirectory() as folder:
        source_file, image = Path(folder) / "diagram.mmd", Path(folder) / "diagram.png"
        source_file.write_text(source, encoding="utf-8")
        try:
            done = subprocess.run([mmdc, "-i", str(source_file), "-o", str(image)], capture_output=True,
                                  check=False, timeout=_MMDC_SECONDS)
        except (OSError, subprocess.SubprocessError):
            return None
        if done.returncode != 0 or not image.is_file():
            return None
        return image.read_bytes()


def deck(lang: str, title: str, date: str, chapters: Sequence[Mapping[str, Any]],
         mmdc: str | None) -> tuple[bytes, list[str]]:
    """The deck bytes and the ids of the diagrams it left out.

    A chapter is `{"title", "purpose", "screens", "diagrams", "requirements"}`: `purpose` text or "", a screen
    `{"title", "image": bytes | None, "boxes": [{n, x, y, w, h, label}], "use_case": str}`, a diagram
    `{"id", "source"}` (Mermaid), and `requirements` a list of statements. `lang` is the language of the texts."""
    pptx = require_pptx()
    from pptx.util import Inches

    presentation = pptx.Presentation()
    presentation.core_properties.language = lang
    presentation.core_properties.title = title
    presentation.slide_width, presentation.slide_height = Inches(WIDTH), Inches(HEIGHT)
    blank = presentation.slide_layouts[6]
    util = pptx.util
    left_out: list[str] = []

    def slide(heading: str) -> Any:
        page = presentation.slides.add_slide(blank)
        _text(page, util, 0.5, 0.3, WIDTH - 1, 0.8, [heading], size=30, bold=True)
        return page

    first = presentation.slides.add_slide(blank)
    _text(first, util, 0.8, 2.6, WIDTH - 1.6, 1.4, [title], size=44, bold=True)
    _text(first, util, 0.8, 4.2, WIDTH - 1.6, 0.6, [date], size=20)
    for chapter in chapters:
        name = chapter["title"]
        if chapter.get("purpose"):
            _text(slide(name), util, 0.5, 1.4, WIDTH - 1, 5.4, [chapter["purpose"]], size=22)
        for screen in chapter.get("screens", ()):
            page = slide(f"{name}: {screen['title']}")
            if screen.get("image"):
                try:
                    picture = _picture(page, util, screen["image"], 0.4, 1.2, 8.6, 5.6)
                except Exception as error:
                    raise ValueError(f"cannot place the image of screen {screen['title']}: {error}") from error
                _boxes(page, pptx, picture, screen.get("boxes", ()))
            _text(page, util, 9.2, 1.2, 3.7, 4.6, [f"{box['n']}. {box['label']}" for box in screen.get("boxes", ())],
                  size=14)
            if screen.get("use_case"):
                _text(page, util, 9.2, 6.0, 3.7, 0.9, [screen["use_case"]], size=14)
        for diagram in chapter.get("diagrams", ()):
            png = _diagram_png(mmdc, diagram["source"]) if mmdc else None
            if png is None:
                left_out.append(diagram["id"])
                continue
            _picture(slide(f"{name}: {diagram['id'].rsplit('/', 1)[-1]}"), util, png, 0.5, 1.3, WIDTH - 1, 5.6)
        statements = list(chapter.get("requirements", ()))
        pages = [statements[at:at + STATEMENTS] for at in range(0, len(statements), STATEMENTS)]
        for number, group in enumerate(pages, 1):
            suffix = f" ({number}/{len(pages)})" if len(pages) > 1 else ""
            _text(slide(f"{name}: Requirements{suffix}"), util, 0.5, 1.4,
                  WIDTH - 1, 5.4, group, size=18)
    stream = io.BytesIO()
    presentation.save(stream)
    return stream.getvalue(), left_out
