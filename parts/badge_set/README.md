# Badge set

Several badges as one part, beside the single [badge](../badge/README.md). `made` says
how:

| `made` | |
|---|---|
| `plate` | several marks engraved in one plate: `marks`, each a face, a word or an emoji with its size, on a plate `width` by `height` (a round one `width` across) |
| `batch` | separate badges laid out for one job, `gap` between them: `badges`, each the single badge's own fields. One file of several solids, which a printer is given whole |
| `joined` | the same badges held as one piece, by what `join` says |

The presets are each way of making it: `plate`, `batch`, and the four joins.

## Laid out, and moved by hand

`lay` stands the marks or the badges in a `row`, in a `grid` of `columns` read as a page
is, the top row first, or `placed`. Each mark and each badge has an `at`, which moves it
from where the layout puts it, and a `turn` about its own middle: in a row or a grid
`at` is a nudge, and placed it is the place itself. A badge turned takes its plate with
it, and the row makes room. A set's frame is the box round everything in it, its
front-left corner the origin.

## Joined

| `join` | | its numbers |
|---|---|---|
| `tabs` | a thin, narrow tab at the bottom between neighbours, snapped or cut after making | `tab_width`, `tab_thickness` |
| `bars` | a bar between neighbours as thick as the thinner of the two plates: the piece stays one | `bar_width` |
| `overlap` | nothing between them: each plate stands `overlap` into the next | `overlap` |
| `runner` | a strip below each row, with a stub up into each badge | `runner_width`, `runner_off`, `stub_width` |

A tab or a bar stands between each badge and the next along a row, in a grid also the
one below, and placed each and the next in the list. `pairs` names them outright, as
`1-2 2-3`. It reaches a millimetre into each plate it joins and stops short of a hanging
hole. A joined piece is one solid: every plate and join together, and then every
badge's ink and hole cut from it, so an engraving where two plates overlap is not
filled by the other.

## Built in Python, and what is wrong with it said

The part is built by its wrapper, `apothecary/projects/parts/badge_set.py`, from
`apothecary/badges`, as the badge is: `badge_set.scad` is what it generates at the
defaults, rewritten by `apothecary parts render badge_set -o
parts/badge_set/badge_set.scad`.

It is drawn as asked, and `apothecary parts problems badge_set` says what is wrong with
it: every problem a [single badge](../badge/README.md#what-is-wrong-with-it-as-drawn)
has, said of the mark or the badge it is of by its place in the list, and of the set:

| | |
|---|---|
| `touching` | two badges' plates touch or run together. In a batch they are then one piece where they meet, and its mesh is not closed there, which is why a batch keeps a gap |
| `too_close` | the router's tool does not pass between two plates, or between the runner and the badges |
| `too_fine` | a tab, a bar or a stub finer than the nozzle that prints it |
| `off_bed` | the set is larger than the bed or the stock it is made on, where that size is named |

## The lists

`marks` and `badges` are lists, and the page's Parameters has no editor for a list: they
are the Badge window's to edit. At the command line `-p` takes either as JSON:

```bash
uv run apothecary parts problems badge_set@tabs -p 'badges=[{"kind": "emoji", "emoji": "⭐", "diameter": 30, "thickness": 3, "depth": 1}, {"kind": "face", "face": "wink", "diameter": 30, "stroke": 2, "thickness": 3, "depth": 1, "at": [0, -6], "turn": 15}]'
```
