# Liberation

The fonts a badge's word is drawn from (`apothecary/badges/words.py`). A word's letters
are read as outlines, as an emoji's shapes are, so a word is drawn the same on a machine
that has the fonts installed and on one that has not, and its size is known before
anything renders.

These are five of the Liberation Fonts, version 2.1.5: the ones a word is offered in
(`FONTS` in `apothecary/badges/words.py`).

| File | SHA-256 |
|---|---|
| `LiberationSans-Bold.ttf` | `3973aa5054fb467dd5627245d3dc82e37bf16fe075756156a570455871351582` |
| `LiberationSans-Regular.ttf` | `4659bc0c58c5028dd488ec928d41d9265db43d9b669fc14ca8b0832daca7b144` |
| `LiberationSerif-Bold.ttf` | `9e66c25e20868756bf12eb24a520a4552727c9cd108f577f7ae33e3c0110e39c` |
| `LiberationSerif-Italic.ttf` | `eaeaf7f2b12544ecde64290c1fa7ec403ff70fd58b313637b265400b20249242` |
| `LiberationMono-Bold.ttf` | `626655e94dd82f3f42549daf995c921b0915fa8ab1f4b839559e8892ea41d240` |

| | |
|---|---|
| From | Ubuntu 24.04's package `fonts-liberation`, version `1:2.1.5-3`, which builds [liberationfonts/liberation-fonts](https://github.com/liberationfonts/liberation-fonts) 2.1.5. Each file is the one that package installs, unmodified: it matches the package's own checksum, and names itself `Version 2.1.5` |
| Copyright | Digitized data copyright (c) 2010 Google Corporation, with Reserved Font Arimo, Tinos and Cousine. Copyright (c) 2012 Red Hat, Inc., with Reserved Font Name Liberation |
| Licence | SIL Open Font License 1.1, [`OFL.txt`](OFL.txt): the `LICENSE` file of that repository at its tag `2.1.5`, unmodified |

The licence lets the fonts be bundled and redistributed with any software, provided each
copy carries its copyright notice and the licence, which is `OFL.txt` here. They may not
be sold by themselves. The files are not changed: a changed one is a Modified Version
under the licence, which may not carry the reserved names.

To update them, replace each file with the one published, replace `OFL.txt` with that
version's `LICENSE`, and write the version and each SHA-256 above.
`tests/test_badge_fonts.py` checks each SHA-256.
