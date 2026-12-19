# 31 — What the router needs

Written by `tests/e2e/test_router_needs.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

The router's Machine, not its log, says what stops work. A controller in alarm says what clears it before anything moves. A line that did not go stays in the **Needs you** card until one goes. Each axis's home says beside its button which way it will seek and what the port must show first. A home not proved does not go. [docs/cnc.md](../docs/cnc.md#what-the-state-asks-of-a-person) is the reference. [Page 24](24-a-cut-from-the-card.md) is a cut from the same Machine once nothing is asked.

**Runtime-bound.** It drives a real browser against a real server of its own. The router is the simulated GRBL controller on a fake port, pinned to cnc_router's controller. It starts in alarm and is held to the homing proof, as the real one is. Nothing opens a real port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. In alarm, Needs you says what clears it

Choose cnc_router in Site, press Open in its Device line, then choose Panels › Windows › Machine view on the canvas ring. The controller came up in alarm. The Machine's **Needs you** card says so before anything is asked, and says nothing moves until Unlock (`$X`) or a home.

![In alarm, Needs you says what clears it](screenshots/31-01-in-alarm-needs-you-says-what-clears-it.png)

## 2. A jog in alarm is greyed, and its tip says why

Arm ⚙ Control and set the pad's step to 1 mm. The controller takes no jog in alarm, so Z+ is greyed with the reason in its tip. Unlock is not greyed.

![A jog in alarm is greyed, and its tip says why](screenshots/31-02-a-jog-in-alarm-is-greyed-and-its-tip-says-why.png)

## 3. Each axis's home, beside its button: not proved, and what to do first

Under the pad, each axis says which way its home seeks, whether its switch was seen, whether the axis was jogged that way, and what to do first. A Home not yet proved is greyed.

![Each axis's home, beside its button: not proved, and what to do first](screenshots/31-03-each-axis-s-home-beside-its-button-not-proved-and-.png)

## 4. Unlock in the card: the alarm is cleared, and a cut still waits

Press the card's own Unlock, which sends `$X`. The alarm is cleared, and the line that went clears the one that did not. The one line left says no cut starts until each axis has been homed or given a work zero on this port. Unlock does neither.

![Unlock in the card: the alarm is cleared, and a cut still waits](screenshots/31-04-unlock-in-the-card-the-alarm-is-cleared-and-a-cut-.png)

## 5. A home not proved is greyed, and its tip says why

Until Z has shown its switch or its way, Home Z is greyed. Its tip gives the reason in the controller's own figures for where Z will seek and how fast. Nothing is sent and the router has not moved.

![A home not proved is greyed, and its tip says why](screenshots/31-05-a-home-not-proved-is-greyed-and-its-tip-says-why.png)

## 6. Jogged the way it homes, Z has shown its way

Press Z+. The jog goes, so the card no longer says a line did not go, and Z's line says its way is shown. Its switch is not, so Home Z stays greyed. A switch is pressed by hand at the bench.

![Jogged the way it homes, Z has shown its way](screenshots/31-06-jogged-the-way-it-homes-z-has-shown-its-way.png)

## 7. Armed, the router says so on its badge and its row in Site

Control was armed in the Machine at the second step. The router's badge in the world and its row in Site say so, with the time its control has left. The deck's two long presses arm it the same way.

![Armed, the router says so on its badge and its row in Site](screenshots/31-07-armed-the-router-says-so-on-its-badge-and-its-row-.png)

## 8. On the ring, a home not proved is greyed with the same reason

Choose Device › Control › Home on cnc_router's ring. Z is greyed from the same answer as the pad's Home Z. Chosen by its digit anyway, Z does nothing. The ring stays with the reason under it, and the status line says the reason with the cell's address.

![On the ring, a home not proved is greyed with the same reason](screenshots/31-08-on-the-ring-a-home-not-proved-is-greyed-with-the-s.png)

## What this page does not show

- **A limit switch pressed.** The simulated router has no switch to press, so no home here is proved. Section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md) presses each.
- **What changes on every run.** Moments, the time an armed latch has left, the tool's position and the log are blanked in the pictures.

Run it yourself:

```sh
uv run pytest tests/e2e/test_router_needs.py --start-server   # this page alone
uv run apothecary test all                                    # with every browser test
```
