"""Render assets/header.png (1280x640): the README header and the GitHub social preview.

Run: uv run --with pillow python assets/make_header.py <dir with Inter-Bold.ttf and Inter-Regular.ttf>
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONTS, OUT = Path(sys.argv[1]), Path(__file__).with_name("header.png")
W, H, PAD = 1280, 640, 72
BG, FG, MUTED, BLUE, BORDER = "#ffffff", "#020817", "#64748b", "#2563eb", "#e2e8f0"


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
mark = font("Inter-Bold.ttf", 30)
d.text((PAD, PAD), "pi-my-last-email", font=mark, fill=FG)
tag = "github.com/getbeton/pi-my-last-email"
small = font("Inter-Regular.ttf", 24)
d.text((W - PAD - d.textlength(tag, font=small), PAD + 6), tag, font=small, fill=MUTED)

big = font("Inter-Bold.ttf", 88)
y = 176
d.text((PAD, y), "Per my last email,", font=big, fill=FG)
d.text((PAD, y + 104), "Pi already did it.", font=big, fill=BLUE)
sub = font("Inter-Regular.ttf", 32)
d.text((PAD, y + 236), "A full Pi agent on your own server. Email it a task;", font=sub, fill=MUTED)
d.text((PAD, y + 280), "it does the work and replies in the thread.", font=sub, fill=MUTED)

d.line((PAD, H - PAD - 44, W - PAD, H - PAD - 44), fill=BORDER, width=2)
foot = font("Inter-Regular.ttf", 26)
d.text((PAD, H - PAD - 26), "-- Sent from my Pi", font=foot, fill=MUTED)
right = "One command install  ·  any mailbox  ·  any model"
d.text((W - PAD - d.textlength(right, font=foot), H - PAD - 26), right, font=foot, fill=FG)
img.save(OUT, optimize=True)
print(OUT)
