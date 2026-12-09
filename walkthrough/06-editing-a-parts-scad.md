# 06 — Editing a part's SCAD

Written by `tests/e2e/test_scad_loop.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

A part's SCAD is edited in the page. The Part view lays the part out with its SCAD in a window beside the world. A failing line is checked once typing stops and marked where it is. A change is rendered soon after its check passes and drawn as an applied variant, then saved as a variant in git and listed with what it changes. A second round saves another variant and draws the first again. The last steps show the name a save keeps, OpenSCAD's own keys, a draft kept over a reload and the editor's undo kept while another part is edited. Every step uses the page's own controls.

**Runtime-bound.** It drives a real browser against a real server of its own, with the OpenSCAD every test server runs and a temporary cache of variants. A variant is saved into a clone of the checkout the server was given, never into the checkout's own refs. The run checks that those refs are as it found them. It needs no network, and refuses one.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. Part › Edit, and the Part view lays the part out

Choose Part › Edit on calibration_cube's ring, then Panels › Windows › Part view. Selected has the staged changes' bar. Parameters is under it, with Variants, History and Readiness as tabs behind. The part's SCAD is in an editor in a window of its own beside the world.

![Part › Edit, and the Part view lays the part out](screenshots/06-01-part-edit-and-the-part-view-lays-the-part-out.png)

## 2. A failing line is checked once typing stops, and marked where it is

Type an assertion at the end that this part fails. The SCAD is checked once, when typing stops. OpenSCAD evaluates the edited SCAD beside the part and renders nothing. Its error is marked on line 125, listed under the stage bar in Selected and said above the code.

![A failing line is checked once typing stops, and marked where it is](screenshots/06-02-a-failing-line-is-checked-once-typing-stops-and-ma.png)

## 3. A change that reads is rendered soon after its check

Replace the line with a smaller cube on top. It is checked once typing stops, and rendered 300 ms after the check passes, as Apply renders, from the edited SCAD written beside the part. It is drawn in this tab 15 mm tall, as an applied variant that is not saved. The part is taller than the envelope its numbers declare, so the envelope's line turns amber and says by how much. The part's own SCAD is not touched.

![A change that reads is rendered soon after its check](screenshots/06-03-a-change-that-reads-is-rendered-soon-after-its-che.png)

```
calibration_cube regenerated from its edited SCAD: an applied variant, not saved; Save in the SCAD editor, or Part › Save, keeps it in git
```

## 4. Part › Save keeps it as a variant in git

Choose Part › Save on calibration_cube's ring. The edited SCAD, with its values in it, is committed to refs/apothecary/variants/calibration_cube/variant-1, the name the editor offered. Nothing in the checkout changes. A merge, done by hand, would bring it. Press the Variants tab to bring it in front of Parameters. Variants lists the variant with what it changes against the part's SCAD, and says that HEAD does not hold it.

![Part › Save keeps it as a variant in git](screenshots/06-04-part-save-keeps-it-as-a-variant-in-git.png)

```
calibration_cube saved as the variant variant-1, a commit on refs/apothecary/variants/calibration_cube/variant-1; nothing in the checkout changed. Next, ⚒ Make calibration_cube on ender3, in the header, takes it there to be made. (⌗39)
```

## 5. Fullscreen maximises the SCAD editor

Choose Part › View › Fullscreen. The SCAD editor's window is maximised over the windows, as its stack's own button or a double-click on its tab would do. Esc in the editor, the window's restore or the same cell puts it back.

![Fullscreen maximises the SCAD editor](screenshots/06-05-fullscreen-maximises-the-scad-editor.png)

## 6. Round two: a name, a change and Save

In the SCAD editor, type a name, taller, and make the top as big as the cube. It is rendered once it reads, 20 mm tall. Press Ctrl+S in the editor, OpenSCAD's key, which saves as the editor's Save does. Variants lists both variants, newest first, and follows each Save.

![Round two: a name, a change and Save](screenshots/06-06-round-two-a-name-a-change-and-save.png)

```
calibration_cube saved as the variant taller, a commit on refs/apothecary/variants/calibration_cube/taller; nothing in the checkout changed. Next, ⚒ Make calibration_cube on ender3, in the header, takes it there to be made.
```

## 7. Part › Variants draws the first again

Choose Part › Variants › variant-1 › Draw on calibration_cube's ring. Its SCAD is back in the editor, with the controls on its values. It is drawn 15 mm tall again, and the name it saves under is its own.

![Part › Variants draws the first again](screenshots/06-07-part-variants-draws-the-first-again.png)

## 8. The name box lets go of a variant once the text moves on

Type a comment after variant-1's last line. The name box clears and shows variant-2 greyed, so Save would keep the edit under a name of its own and never over variant-1 unasked. Press Ctrl+Z in the editor. variant-1's text and its name are back.

## 9. Save asks before it replaces a variant

Type taller in the name box, with the text still variant-1's, and press Ctrl+S. The name is taken, so Save asks first, and Save again would replace it. Type another name, short-top, and press Ctrl+S. It is saved beside the others.

```
calibration_cube: a variant named taller is saved already. Save again to replace it, or give this one another name
```

## 10. F5 checks and draws at once, and a part under the floor is flagged

Make the last line a small cube 12 mm under the part, and press F5 in the editor, OpenSCAD's key. The SCAD is checked at once and drawn as soon as it reads, with no reload. Drawn where it stands, the part reaches under the floor. The envelope's line says by how far, beside what it measures against what it declares. F6 or Ctrl+Enter would render it as Apply does.

![F5 checks and draws at once, and a part under the floor is flagged](screenshots/06-10-f5-checks-and-draws-at-once-and-a-part-under-the-f.png)

```
calibration_cube regenerated from its edited SCAD: an applied variant, not saved; Save in the SCAD editor, or Part › Save, keeps it in git
```

## 11. A draft is kept over a reload, and put back

Type a line that does not read at the end, then reload the page. The browser asks before leaving. The status line names the part with work kept in this tab. Part › Edit draws what the address names and puts the draft back in the editor, as the note under the bar says. Revert would let it go.

![A draft is kept over a reload, and put back](screenshots/06-11-a-draft-is-kept-over-a-reload-and-put-back.png)

```
Put back from before the reload: its SCAD edited from short-top. Apply draws it. Revert discards it.
```

## 12. The draft put back is checked, and the editor keeps its undo while another part is edited

The draft put back in the editor is checked, and its refusal is marked. Open v_slot's editor, then calibration_cube's again. Its text is as it was left, and Ctrl+Z undoes putting it back, as it would have before v_slot was opened.

## What this page does not show

- **Making a variant the part's source.** That is a merge done by hand (`git merge refs/apothecary/variants/<part>/<name>`). No control in the page writes the checkout.
- **A part without a model.** Its controls come from what its SCAD declares, where the OpenSCAD in use lists them. calibration_cube has a model.
- **When a variant was saved, and where the server keeps it.** Both differ on every run. The lists' times are blanked in the pictures. The server's clone of the checkout is named as the test server's variants repository in the words, and blanked where the status line shows it.
- **The way back to the saved part.** Part › Defaults, then Apply, draws the part's own SCAD and numbers again, as walkthrough 04 does for its numbers.

Run it yourself:

```sh
uv run pytest tests/e2e/test_scad_loop.py --start-server   # this page alone
uv run apothecary test all                                 # with every browser test
```
