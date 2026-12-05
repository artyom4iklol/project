"""Export viiiz2 SVG files to 2× PNG with the local HSE Sans font."""
import argparse
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QFontDatabase, QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("viiiz2", type=Path, help="Checkout containing public/fonts")
    args = parser.parse_args()
    app = QGuiApplication([])
    for weight in ("Regular", "SemiBold", "Bold"):
        file = args.viiiz2 / "public" / "fonts" / f"HSESans-{weight}.otf"
        font_id = QFontDatabase.addApplicationFont(str(file))
        if font_id < 0 or "HSE Sans" not in QFontDatabase.applicationFontFamilies(font_id):
            raise SystemExit(f"Could not load HSE Sans from {file}")

    figures = Path(__file__).resolve().parent
    sources = sorted((figures / "viiiz_svg").glob("*.svg"))
    if not sources:
        raise SystemExit("Run render_viiiz_native.mjs before rendering PNG files.")
    output = figures / "viiiz_png"
    output.mkdir(exist_ok=True)
    for svg in sources:
        renderer = QSvgRenderer(str(svg))
        if not renderer.isValid():
            raise SystemExit(f"Invalid SVG: {svg}")
        size = renderer.defaultSize() * 2
        image = QImage(size, QImage.Format.Format_RGB32)
        image.fill(0xFFFFFFFF)
        painter = QPainter(image)
        painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        renderer.render(painter, QRectF(0, 0, size.width(), size.height()))
        painter.end()
        if not image.save(str(output / f"{svg.stem}.png")):
            raise SystemExit(f"Could not save PNG for {svg}")
    print(f"Exported {len(sources)} PNG files")


if __name__ == "__main__":
    main()
