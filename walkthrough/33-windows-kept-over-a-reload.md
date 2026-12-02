# 33 — Windows kept over a reload

Written by `tests/e2e/test_windows_over_a_reload.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

Windows opened on the page become its layout. A reload lays them out again where they were, and the world keeps the room it had. Four windows the page's own layout leaves closed are opened from ⊞ Windows: Models, Marks, the Workspace and the Deck. Then the page is reloaded. [docs/viewer.md](../docs/viewer.md#the-windows) is the reference.

**Runtime-bound.** It drives a real browser against a real server of its own, on the garage as the code has it. The browser remembers the layout, as it remembers the reader's. Nothing is kept on the server.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Models, Marks, the Workspace and the Deck, opened from ⊞ Windows

Choose the four from the header's ⊞ Windows. Models, Marks and the Deck are tabs of the one stack beside the world, and Models takes its room from the world's. The Workspace is a tab of the stack under Selected, beside Pictures, Bench and Settings. Each comes to the front as it opens. The browser remembers the layout a moment after each change.

![Models, Marks, the Workspace and the Deck, opened from ⊞ Windows](screenshots/33-01-models-marks-the-workspace-and-the-deck-opened-fro.png)

## 2. Reloaded, each is open where it was, and the world as wide

Reload the page. The four are open again, each in the stack it was in, and the world has the room it had. No window of the page is one a reload closes. The Workspace's tab comes back last in its stack, where the remembered layout holds it. Before the reload, the tab row drew it ahead of Settings.

![Reloaded, each is open where it was, and the world as wide](screenshots/33-02-reloaded-each-is-open-where-it-was-and-the-world-a.png)

## What this page does not show

- **Another browser.** The layout is this browser's own. Another browser, or this one with its site data cleared, opens the page's own layout.
- **What changes on every run.** Moments, how many observations the Workspace's hour holds and a temperature are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_windows_over_a_reload.py --start-server   # this page alone
uv run apothecary test all                                             # with every browser test
```
