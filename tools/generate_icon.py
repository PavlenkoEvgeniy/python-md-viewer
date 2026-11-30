"""Generate the application icon in PNG, ICO and ICNS formats.

The source image is drawn procedurally, so the repository does not need an
external design file. Run from the project root::

    python tools/generate_icon.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
LINUX_ICON = ROOT / "packaging" / "linux" / "markdown-viewer.png"

SIZE = 1024
TOP = (79, 70, 229)
BOTTOM = (124, 58, 237)
TEXT = (255, 255, 255)
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
)


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in FONT_CANDIDATES:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _gradient(width: int, height: int) -> Image.Image:
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        ratio = y / max(height - 1, 1)
        color = tuple(round(TOP[i] + (BOTTOM[i] - TOP[i]) * ratio) for i in range(3))
        for x in range(width):
            pixels[x, y] = color
    return image


def _rounded_mask(size: int, radius: int) -> Image.Image:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=radius, fill=255)
    return mask


def build_icon() -> Image.Image:
    base = _gradient(SIZE, SIZE).convert("RGBA")
    base.putalpha(_rounded_mask(SIZE, 220))

    draw = ImageDraw.Draw(base)
    font = _font(500)
    text = "M↓"
    box = draw.textbbox((0, 0), text, font=font)
    x = (SIZE - (box[2] - box[0])) / 2 - box[0]
    y = (SIZE - (box[3] - box[1])) / 2 - box[1] - 20
    draw.text((x, y), text, font=font, fill=TEXT)

    underline = 90
    draw.rounded_rectangle(
        (SIZE // 2 - underline, SIZE - 230, SIZE // 2 + underline, SIZE - 190),
        radius=20,
        fill=TEXT,
    )
    return base


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    LINUX_ICON.parent.mkdir(parents=True, exist_ok=True)

    icon = build_icon()
    icon.save(ASSETS / "icon.png", format="PNG")

    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    icon.save(ASSETS / "icon.ico", format="ICO", sizes=ico_sizes)

    try:
        icon.save(ASSETS / "icon.icns", format="ICNS")
    except (OSError, ValueError):
        # Pillow may lack ICNS write support; fall back to a PNG payload with
        # the expected extension so the repository stays buildable.
        icon.resize((512, 512), Image.Resampling.LANCZOS).save(ASSETS / "icon.icns", format="PNG")

    icon.resize((256, 256), Image.Resampling.LANCZOS).save(LINUX_ICON, format="PNG")


if __name__ == "__main__":
    main()
