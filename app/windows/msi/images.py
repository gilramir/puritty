#!/usr/bin/env python3
"""The MSI's two pictures (docs/windows.md WS39), made from the icon and the
website's Geng screenshot:

  dialog.jpg  the Welcome and Finished screens' background: the icon on a
              panel 164 wide at the left, as WiX's own picture has it,
              white where the text goes (from x 180, 135 of the dialog's
              370 units: a panel that wide touches the text). The panel is
              site/static/images/geng-code.png, lines 81 to 126 from the
              left edge, dimmed toward the icon's screen color, and shaded
              behind the icon so it reads over the code.
  banner.jpg  the top of every other screen: white, the icon at the right,
              where no text is

WiX's size for them is 493x312 and 493x58, the pixels the dialog's 370x270
and its 370x44 banner are at 96 DPI. Windows Installer stretches a picture
to its control, so at 150% or 200% display scaling it is drawn bigger than
that; both are made at twice the size (SCALE), so they are shrunk there,
not enlarged.

Run again when the icon or the screenshot changes:
python3 app/windows/msi/images.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
ICON = HERE.parent.parent / "icon" / "png" / "256.png"
CODE = HERE.parent.parent.parent / "site" / "static" / "images" / "geng-code.png"
SCALE = 2
PANEL = (12, 37, 24)  # the icon's screen
WHITE = (255, 255, 255)
CODE_ROWS = (0, 960)  # the screenshot's lines 81 to 126, above Vim's status line
CODE_DIM = 0.55  # how far the code is blended toward PANEL


def px(n):
    return n * SCALE


def icon(size):
    return Image.open(ICON).convert("RGBA").resize((px(size), px(size)), Image.LANCZOS)


def on(bg, size, im, at):
    canvas = Image.new("RGB", size, bg)
    canvas.paste(im, at, im)
    return canvas


def code_panel(width, height):
    """The screenshot cut to the panel's shape from its left edge, dimmed."""
    top, bottom = CODE_ROWS
    code = Image.open(CODE).convert("RGB")
    cut = code.crop((0, top, (bottom - top) * width // height, bottom))
    cut = cut.resize((width, height), Image.LANCZOS)
    return Image.blend(cut, Image.new("RGB", (width, height), PANEL), CODE_DIM)


def shaded(panel, center, radius):
    """PANEL laid over the code around the icon, fading out at its edge."""
    mask = Image.new("L", panel.size, 0)
    x, y = center
    ImageDraw.Draw(mask).ellipse((x - radius, y - radius, x + radius, y + radius), fill=210)
    mask = mask.filter(ImageFilter.GaussianBlur(px(24)))
    return Image.composite(Image.new("RGB", panel.size, PANEL), panel, mask)


def main():
    width, height, panel_width = px(493), px(312), px(164)
    panel = shaded(code_panel(panel_width, height), (px(82), px(156)), px(80))
    mark = icon(128)
    panel.paste(mark, (px(18), px(92)), mark)
    dialog = Image.new("RGB", (width, height), WHITE)
    dialog.paste(panel, (0, 0))
    dialog.save(HERE / "dialog.jpg", quality=92)
    banner = on(WHITE, (width, px(58)), icon(48), (width - px(48 + 8), px(5)))
    banner.save(HERE / "banner.jpg", quality=92)


if __name__ == "__main__":
    main()
