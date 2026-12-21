#!/usr/bin/env python3
"""Check the built fonts.

- every assigned Tamil code point and the Google Fonts Latin Core set are present;
- Tamil shapes exactly as in the UFO + layout sources, with no .notdef or dotted circle;
- combining accents attach to Latin letters and to the dotted circle.

    python scripts/test_font.py
"""
from pathlib import Path
import sys, unicodedata

import glyphsets
import tempfile
import uharfbuzz as hb
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build import load  # noqa: E402
WEIGHTS = ("Light", "Regular", "Bold")
VOWELS = "அஆஇஈஉஊஎஏஐஒஓஔஃ"
CONSONANTS = "கஙசஞடணதநபமயரலவழளறனஜஷஸஹஶ"
SIGNS = ["", "ா", "ி", "ீ", "ு", "ூ", "ெ", "ே", "ை", "ொ", "ோ", "ௌ", "்"]
WORDS = ["தமிழ் திமிர்", "க்ஷ", "ஸ்ரீ", "௧௨௩௪௫௬௭௮௯௦", "ௐ", "₹ 2026", "யாதும் ஊரே யாவரும் கேளிர்"]
LATIN = ["Thimir Cut 2026", "Łódź, Kraków, Gdańsk", "Ștefan Țepeș", "Dvořák", "Şişli", "Ģirts Ķiķis",
         "Nguyễn", "„Grüße“ ‚so‘"]


def shaper(path):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    order = TTFont(path).getGlyphOrder()

    def shape(text):
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(font, buf, {})
        return [(order[i.codepoint], p.x_advance, p.x_offset, p.y_offset)
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]
    return shape


def main():
    core = glyphsets.unicodes_per_glyphset("GF_Latin_Core")
    tamil = [c for c in range(0xB80, 0xC00) if unicodedata.category(chr(c)) != "Cn"]
    for w in WEIGHTS:
        out = ROOT / f"fonts/ttf/ThimirCut-{w}.ttf"
        src = Path(tempfile.mkdtemp()) / f"{w}-source.ttf"
        load(w).save(src)
        cmap = TTFont(out).getBestCmap()
        missing = [hex(c) for c in tamil + list(core) if c not in cmap]
        assert not missing, (w, "missing", missing)
        a, b = shaper(out), shaper(src)
        texts = list(VOWELS) + [c + s for c in CONSONANTS for s in SIGNS] + WORDS
        for t in texts:
            ra = a(t)
            names = [g for g, *_ in ra]
            assert ".notdef" not in names and "uni25CC" not in names, (w, t, names)
            assert ra == b(t), (w, t, "Tamil shaping differs from source")
        for t in LATIN:
            names = [g for g, *_ in a(t)]
            assert ".notdef" not in names, (w, t, names)
        # A combining acute on x and on the dotted circle must be moved by mark positioning.
        for base in ("x", "\u25cc", "Q"):
            r = a(base + "́")
            assert r[1][2] != 0 or r[1][3] != 0, (w, base, "combining accent not positioned")
        print(f"PASS {w}: {len(cmap)} characters, Latin Core complete, {len(texts)} Tamil strings "
              f"identical to source, {len(LATIN)} Latin strings clean")


if __name__ == "__main__":
    sys.exit(main())
