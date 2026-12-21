# Thimir Cut

**திமிர்** (Thimir, "swagger, attitude") is a slanted display typeface for Tamil and Latin with a confident, chisel-cut edge. Strokes end in sharp angled cuts and lean forward together, so headlines feel quick and bold. It comes in three weights, **Light**, **Regular** and **Bold**, and is made for posters, titles, film and event graphics, packaging and social media.

![Thimir Cut specimen](documentation/specimen.png)

## Character set

- the full Tamil Unicode block (72 characters), with complete Tamil OpenType shaping: conjuncts, vowel signs, க்ஷ, ஸ்ரீ and Tamil numerals
- the Google Fonts Latin Core set: English and most Western, Central and Eastern European languages (Polish, Czech, Romanian, Turkish, Latvian and more), with combining accents
- digits, punctuation, ₹, € and the dotted circle

## Download

| Weight | Desktop | Web |
| --- | --- | --- |
| Light | [ThimirCut-Light.ttf](fonts/ttf/ThimirCut-Light.ttf) | [ThimirCut-Light.woff2](fonts/webfonts/ThimirCut-Light.woff2) |
| Regular | [ThimirCut-Regular.ttf](fonts/ttf/ThimirCut-Regular.ttf) | [ThimirCut-Regular.woff2](fonts/webfonts/ThimirCut-Regular.woff2) |
| Bold | [ThimirCut-Bold.ttf](fonts/ttf/ThimirCut-Bold.ttf) | [ThimirCut-Bold.woff2](fonts/webfonts/ThimirCut-Bold.woff2) |

```css
@font-face {
  font-family: "Thimir Cut";
  src: url("ThimirCut-Regular.woff2") format("woff2");
  font-weight: 400;
  font-display: swap;
}
```

## Building

```bash
python -m pip install -r requirements.txt
python scripts/build.py          # sources/ -> fonts/
python scripts/test_font.py      # coverage and shaping checks
python scripts/render_specimen.py
```

Each weight has editable sources in `sources/`:

- `ThimirCut-<Weight>.ufo`: the letter drawings and widths. Open it in a font editor such as [FontForge](https://fontforge.org), [Fontra](https://fontra.xyz), Glyphs or RoboFont, redraw any letter, then run `python scripts/build.py`.
- `ThimirCut-<Weight>.layout.ttx`: the character map and the Tamil OpenType shaping rules.

Keep glyph names and Unicode values as they are, because the Tamil shaping rules refer to glyphs by name.

`build.py` joins the two, adds the accented Latin letters (each accent is taken from the font's own accent shapes, ´ ` ¨ ¯ ¸ and the dot of i, or cut to the same stroke thickness), adds mark positioning for combining accents, attaches the dotted circle to the Tamil vowel signs, and sets the names, metrics and rendering tables. `test_font.py` checks that every Tamil character and the whole Latin Core set are present and that 319 Tamil strings shape exactly as the sources define.

## Credits and license

Designed by Fawzar. The letterforms are adapted from **Noto Sans Tamil**, **Noto Sans**, **Noto Sans Math** and **Noto Sans Symbols 2**, © 2015–2018 Google Inc. and Google LLC, used under the SIL Open Font License.

Thimir Cut is licensed under the [SIL Open Font License 1.1](OFL.txt). You can use it free in personal and commercial work, and bundle, modify and share it. You can't sell the font on its own.
