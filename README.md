# Scribbly Cursive

![Sample](documentation/image1.png)

Scribbly Cursive is a casual handwriting font traced from a real pencil letter written by a primary-school child in the UK. It keeps the uneven, lively strokes of the original handwriting.

## Character set

Google Fonts **Latin Core**: basic Latin, accented letters for Western and Central European languages, digits, punctuation and common symbols.

## How it was made

The letter shapes were traced from photographs of the handwritten letter. Digits, punctuation and a few letters come from a second sample of the same child's handwriting drawn on screen. Accents, symbols and extra Latin letters were drawn in the same pencil-stroke style, and accented letters are composed from base letters plus accent components. This was done with help from an AI assistant (Anthropic's Claude) using Python, fontTools and shapely; `scripts/make_source.py` is the script that generated the accents, symbols and composites.

## Building

The editable source is `sources/ScribblyCursive.glyphs` (Glyphs format, also opens in GlyphsApp and can be converted with glyphsLib), built with [gftools builder](https://github.com/googlefonts/gftools):

```
make build
```

The fonts are written to `fonts/`. Run the Google Fonts checks with `make test`.

## License

This Font Software is licensed under the SIL Open Font License, Version 1.1. See [OFL.txt](OFL.txt).
