"""The Liberation fonts a badge's word is drawn from, copied in
(``apothecary/fonts/liberation``): each file the one its README names, and their licence
beside them."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from fontTools.ttLib import TTFont

FOLDER = Path(__file__).parents[1] / "apothecary" / "fonts" / "liberation"
ROOT = FOLDER.parents[2]


def test_each_font_is_the_file_its_readme_names_and_says_its_own_version():
    """Every font in the folder is in the README with its SHA-256, and none is named
    there that is not in the folder. Each says in its own name table the version the
    README gives and the licence beside it."""
    readme = (FOLDER / "README.md").read_text(encoding="utf-8")
    named = dict(re.findall(r"\| `(Liberation[\w-]+\.ttf)` \| `([0-9a-f]{64})` \|", readme))
    files = sorted(path.name for path in FOLDER.glob("*.ttf"))
    assert files == sorted(named) and files
    (version,) = set(re.findall(r"version (\d+\.\d+\.\d+)", readme))
    for name in files:
        path = FOLDER / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == named[name], name
        names = TTFont(str(path))["name"]
        assert names.getDebugName(5) == f"Version {version}", name
        assert "SIL Open Font License, Version 1.1" in names.getDebugName(13), name
        assert "Red Hat" in names.getDebugName(0) and "Google" in names.getDebugName(0), name


def test_their_licence_is_beside_them_and_named_for_reuse():
    """The licence is the fonts' own: their copyright lines, then the Open Font License
    1.1, which lets them be bundled. REUSE.toml names the folder under it."""
    licence = (FOLDER / "OFL.txt").read_text(encoding="utf-8")
    assert licence.startswith("Digitized data copyright (c) 2010 Google Corporation")
    assert "Copyright (c) 2012 Red Hat, Inc." in licence
    assert "Reserved Font Name Liberation" in " ".join(licence.split())
    assert "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007" in licence
    assert "can be bundled, embedded," in licence
    reuse = (ROOT / "REUSE.toml").read_text(encoding="utf-8")
    assert '"apothecary/fonts/liberation/*.ttf", "apothecary/fonts/liberation/OFL.txt"' in reuse
    assert (ROOT / "LICENSES" / "OFL-1.1.txt").is_file()
