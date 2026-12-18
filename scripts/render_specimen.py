#!/usr/bin/env python3
"""Render documentation/specimen.png and documentation/article/thimir-cut-specimen.png."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BG, INK, RULE = "#ff6b52", "#1a0f0c", "#7a2a1c"


def font(weight, size):
    return ImageFont.truetype(str(ROOT / f"fonts/ttf/ThimirCut-{weight}.ttf"), size,
                              layout_engine=ImageFont.Layout.RAQM)


def specimen():
    W, H = 1800, 2100
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    y = 0
    for i, w in enumerate(("Light", "Regular", "Bold")):
        top = 40 + i * 690
        d.text((90, top + 50), f"THIMIR CUT  /  {w.upper()}", font=font("Bold", 34), fill=INK, anchor="ls")
        d.text((W / 2, top + 270), "தமிழ்  Tamil  123", font=font(w, 190), fill=INK, anchor="ms")
        d.text((W / 2, top + 420), "க ச ட ப ம   ABC   abc   890", font=font(w, 92), fill=INK, anchor="ms", language="ta")
        d.text((W / 2, top + 560), "திமிர்  Thimir  ௧௨௩  @ # ₹ %", font=font(w, 92), fill=INK, anchor="ms", language="ta")
        d.line((90, top + 650, W - 90, top + 650), fill=RULE, width=3)
    im.save(ROOT / "documentation/specimen.png", optimize=True)


def article():
    W, H = 2048, 1024
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((W / 2, 400), "திமிர்", font=font("Bold", 300), fill=INK, anchor="ms", language="ta")
    d.text((W / 2, 640), "Thimir Cut", font=font("Regular", 170), fill=INK, anchor="ms")
    d.text((W / 2, 860), "Łódź · Dvořák · Ștefan · தமிழ் · ₹ 2026", font=font("Light", 90), fill=INK, anchor="ms", language="ta")
    (ROOT / "documentation/article").mkdir(parents=True, exist_ok=True)
    im.save(ROOT / "documentation/article/thimir-cut-specimen.png", optimize=True)


if __name__ == "__main__":
    specimen(); article()
    print("Rendered documentation/specimen.png and documentation/article/thimir-cut-specimen.png")
