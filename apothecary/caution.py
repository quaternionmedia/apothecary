"""The caution, in the words every place that says it uses.

Apothecary heats a printer, moves its axes, turns a router's bit and flashes boards.
``README.md`` opens on the caution in full. ``apothecary serve`` prints it before its
own lines, and ``apothecary --help`` carries its head. The page shows it in a machine's
Machine before that machine's control is armed for the first time, and the server keeps
that it was acknowledged with the board (``firmware/api.py``, ``static/widgets/machine.js``).
"""

from __future__ import annotations

import os

# What the caution says first. A terminal line says what it is before it; the page's card
# is titled.
WORDS = "Apothecary drives real machines. Use exceeding caution and good judgement."
HEAD = f"CAUTION: {WORDS}"

LINES = (
    "A printer's heaters burn, and can start a fire. A router's bit cuts whatever it reaches.",
    "A moving axis crushes what is in its way. A flashed board runs whatever it was sent.",
    "Stay at a machine while it heats, moves or cuts, with a hand near its own power switch.",
    "The page's checks and refusals are not a safety system, and they can be wrong.",
    "The code is free under the MIT licence, as it is, with no warranty of any kind.",
    "Its authors accept no liability for damage, injury or loss from its use.",
)

# Under ``serve --simulated`` no board is opened, so the caution is one line.
SIMULATED = (
    "CAUTION: without --simulated, this drives real machines. No warranty, no liability: README.md."
)

# The line the help carries, under its usage.
HELP = f"{HEAD} No warranty, no liability: README.md."


def said() -> dict:
    """The caution as the page shows it: its head and its lines."""
    return {"head": WORDS, "lines": list(LINES)}


# A server whose machines are all scripted for a test asks nobody: ``APOTHECARY_CAUTION=read``
# takes the caution as read for every machine. ``serve --simulated`` does not set it.
ENV = "APOTHECARY_CAUTION"


def taken_as_read() -> bool:
    return os.environ.get(ENV, "").strip().lower() == "read"
