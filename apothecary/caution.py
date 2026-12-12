"""The caution, in the words every place that says it uses.

Apothecary heats a printer, moves its axes, turns a router's bit and flashes boards.
``README.md`` opens on the caution in full. ``apothecary serve`` prints it before its
own lines, and ``apothecary --help`` carries its head.
"""

from __future__ import annotations

HEAD = "CAUTION: Apothecary drives real machines. Use exceeding caution and good judgement."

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
