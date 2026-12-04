"""Render project SVG artwork into the PNG and ICO files used by the UI."""

from pathlib import Path

from PIL import Image
from PyQt6.QtCore import QRectF
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer


ROOT = Path(__file__).resolve().parents[1] / "pyvoyager" / "assets"
ART = {
    "banners/settings_banner.svg": ("banners/settings_banner.png", 2400, 520),
    "banners/appearance_banner.svg": ("banners/appearance_banner.png", 2400, 520),
    "banners/offline_banner.svg": ("banners/offline_banner.png", 2400, 600),
    "banners/downloads_banner.svg": ("banners/downloads_banner.png", 2400, 600),
    "banners/updates_banner.svg": ("banners/updates_banner.png", 2400, 600),
    "brand/PyVoyager-logo.svg": ("brand/PyVoyager-Logo.png", 1024, 1024),
}


def render_svg(source: Path, output: Path, width: int, height: int) -> None:
    renderer = QSvgRenderer(str(source))
    if not renderer.isValid():
        raise ValueError(f"Invalid SVG: {source}")
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, width, height))
    painter.end()
    if not image.save(str(output), "PNG"):
        raise OSError(f"Could not write: {output}")


def main() -> None:
    for source_name, (output_name, width, height) in ART.items():
        render_svg(ROOT / source_name, ROOT / output_name, width, height)

    icon = Image.open(ROOT / "brand/PyVoyager-Logo.png").convert("RGBA")
    icon.save(ROOT / "brand/PyVoyager-Logo.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(f"Rendered {len(ART)} PNG files and brand/PyVoyager-Logo.ico")


if __name__ == "__main__":
    main()
