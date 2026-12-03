#!/usr/bin/env python3
"""The MSI's two pictures (docs/windows.md WS39), made from the icon:

  dialog.jpg  493x312, the Welcome and Finished screens' background: the
              icon on a panel 164 wide at the left, as WiX's own picture
              has it, white where the text goes (from x 180, 135 of the
              dialog's 370 units: a panel that wide touches the text)
  banner.jpg  493x58, the top of every other screen: white, the icon at
              the right, where no text is

Run again when the icon changes: python3 app/windows/msi/images.py
"""
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ICON = HERE.parent.parent / "icon" / "png" / "256.png"
PANEL = (12, 37, 24)  # the icon's screen
WHITE = (255, 255, 255)


def icon(size):
    return Image.open(ICON).convert("RGBA").resize((size, size), Image.LANCZOS)


def on(bg, size, im, at):
    canvas = Image.new("RGB", size, bg)
    canvas.paste(im, at, im)
    return canvas


def main():
    dialog = Image.new("RGB", (493, 312), WHITE)
    panel = on(PANEL, (164, 312), icon(128), (18, 92))
    dialog.paste(panel, (0, 0))
    dialog.save(HERE / "dialog.jpg", quality=92)
    banner = on(WHITE, (493, 58), icon(48), (493 - 48 - 8, 5))
    banner.save(HERE / "banner.jpg", quality=92)


if __name__ == "__main__":
    main()
