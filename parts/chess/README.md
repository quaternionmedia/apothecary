# Chess

The six pieces of [scad-chess](https://github.com/quaternionmedia/scad-chess), each a
part: `chess_pawn`, `chess_rook`, `chess_knight`, `chess_bishop`, `chess_queen` and
`chess_king`. scad-chess is a submodule at `parts/chess/scad-chess`, under CC BY 4.0. Its
[README](scad-chess/README.md) names the people who made it.

A piece's shape is the source's own module. Its folder here holds one small SCAD,
`chess_pawn/chess_pawn.scad`, which uses the source's file and calls that module at the
numbers set in it. Nothing of a piece is drawn a second time.

## Using it

```bash
git submodule update --init                     # scad-chess, if the clone was made without it
uv run apothecary parts list | grep chess
uv run apothecary parts info chess_king
```

## On a board

The site `chess` (`apothecary/chess_site.py`, `/viewer/sites/chess`) is a board of 8 by
8 squares at the source's 32 mm, with the full set of 32 on their squares as a game
starts: white on ranks 1 and 2, black on 7 and 8, turned to face white. Each piece is
its part at the part's own numbers. The Site window lists each kind once with how many
there are, as `chess_pawn ×16`, and opens a page of them. The six parts stand on the
board's continent in the universe, and not on the Things shelf.

## Numbers

| Number | As shipped | |
|---|---|---|
| `scale` | 1 | The piece's size. 1 is the source's, for a square of 32 mm |
| `segments` | 64 | How many sides the body has: 4 is square, 6 hexagonal, 64 round |
| `cutouts` | 6 | The rook's: cuts in its rim |
| `dfix` | 1 | The knight's: the horse's width against its base, for a body of few sides |
| `rfix` | 15 | The queen's: its crown turned about the axis, in degrees |

The pawn is turned from a bar on the router's rotary
([docs/cam.md](../../docs/cam.md#on-the-rotary)), and has the bar and the cut among its
numbers. They draw nothing:

| Number | As shipped | |
|---|---|---|
| `bar` | 22 | The round bar it is turned from, across |
| `tool` | 1 | The end mill it is turned with, across. It is cut only where that one is fitted |
| `toward_tailstock` | base | The end of the piece that faces the tailstock: `base` or `head` |
| `neck`, `neck_length` | 4, 3 | The neck left to hold the piece to the bar |
| `grip` | 20 | The bar left in the chuck past the neck |

[Walkthrough page 70](../../walkthrough/70-a-pawn-turned.md) writes its file.

A piece's size is what OpenSCAD makes of the source's SVG profiles. The box a part
answers is measured from a render (`apothecary/projects/parts/chess.py`), and
`tests/test_chess.py` renders each piece and holds the box to it.

## A profile

`chess.section(piece)` is a piece as OpenSCAD cuts it through its axis, and
`chess.profile(piece)` its radius along the axis, from its foot to its top. The pawn's
cut is kept as `chess_pawn/chess_pawn.section.json`, written by `chess.keep("pawn")` and
never by hand, so reading it runs nothing. A piece with none kept is cut when asked, and
that runs OpenSCAD. [Walkthrough page 69](../../walkthrough/69-a-pawns-profile-read.md) reads the
pawn's.

The knight's horse and the queen's crown are meshes in the source. Every piece prints as
it is drawn. [The plan](../../governance/qm/project/plans/chess-on-the-rotary-2026-12-17.md) is to cut
them on the router's rotary.
