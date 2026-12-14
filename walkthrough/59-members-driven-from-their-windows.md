# 59 — Members driven from their windows

Written by `tests/e2e/test_member_windows.py`, and
rewritten by every run of the browser suite (`uv run apothecary test
all`), though not by the quicker `apothecary test run`.
Each numbered step is written as the run reaches it, after the assertions
before it pass, and what a step shows is what the run had then. The
opening, the notes under it and the list of what the page does not show
are the test's fixed words. Editing the page by hand is editing the output
of a program: the next run puts it back.

joe and alfred are the family's members that watch a job. Each is driven from a window of its own beside Members. The window shows what the member says and the choices it keeps. It hands the member a token from the hub, which is never shown. It starts and stops the member's following, and has the hub shut the member down and start it up. It shows what the hub keeps running for the member, and a preview of what the member made. The page asks this server, which asks the member. [docs/family.md](../docs/family.md#a-members-window) is the reference, and [page 22](22-the-irl-hub.md) runs the hub itself.

**Runtime-bound.** It drives a real browser against a real server of its own. The server's table starts a joe and an alfred of the tests' own beside it, from `tests/member_fakes.py`. Each answers at its routes as the real one does, and keeps what it is sent while it runs. Nothing opens a microphone, a camera or a serial port.

Its pictures draw every part that OpenSCAD version 2021.01, the OpenSCAD its server runs, can build from an STL it built; a part it cannot build is drawn from an STL already there, or as its box.

---

## 1. joe's window, beside Members

⊞ Windows › joe opens joe's window, a tab beside Members, here maximised by its □. joe answers where the hub started it. It says it neither follows the hub nor listens yet, and holds no token. Its choices are what joe offers: the machines the hub has run jobs on, every microphone joe can open, and whether it listens when it starts.

![joe's window, beside Members](screenshots/59-01-joe-s-window-beside-members.png)

## 2. The microphone at the printer, and its machine, kept by joe

joe keeps a choice the moment it is made. Here those are the microphone at the printer, by its name, and the machine it is at. Asked again, joe says each came from a page. Under its acts is what joe heard last, which is nothing yet, since no job has run on its machine.

![The microphone at the printer, and its machine, kept by joe](screenshots/59-02-the-microphone-at-the-printer-and-its-machine-kept.png)

## 3. The microphone tested from joe's window

Test the microphone has joe record a second from the microphone it keeps, found by its name among the inputs as they are now, and say how loud it was. Nothing is kept.

```
UHD 4K Camera: USB Audio (hw:2,0): peak -12.0 dBFS, level -26.0 dBFS
```

## 4. A token handed to joe, shown nowhere

Hand joe a token makes joe a new token and gives it straight to joe, which keeps it. The answer the page reads says only that joe holds one. Members says so too.

```
joe holds a token; its window, Family › joe, hands it one
```

## 5. Start listening, from the ring

Each act of the window is a cell of Panels › Family › joe. Start there opens joe's window and does what its Start listening does. joe follows the hub now.

```
following the hub at http://127.0.0.1:<port>
```

## 6. What joe tells the hub, as it is told

What joe says of a job is kept by the hub. It is in joe's window the moment the hub's stream says it was kept, newest first, with the job it is about and its stage. The window does not ask for it again on a timer.

```
printing level within 6 dB of the job's baseline
```

## 7. alfred's window: its latest job as a timeline

alfred's window has the same shape as joe's, with alfred's own words. alfred follows the hub, and the stand-in for its database, a service the hub keeps for it, is up. Its preview is its latest job, with what alfred's report counts of it and the job as a timeline. The timeline is a slider along the job, with a mark at each of the hub's pictures and the job's stages under it. It shows the picture at or before where it is scrubbed. Here that is the last picture, taken after the job ended.

![alfred's window: its latest job as a timeline](screenshots/59-07-alfred-s-window-its-latest-job-as-a-timeline.png)

## 8. Scrubbed along the job

Earlier, a cell of Panels › Family › alfred, steps to the picture before. Moving the slider to the job's start shows its first picture. Each is a picture the hub keeps apart. A click on it opens it whole for a closer look.

```
1:00 into the job · printing · during
```

## 9. alfred, stopped following, then shut down

Press Stop following, then Stop alfred. The hub stops alfred and keeps it stopped. The window says nothing answers at alfred's address, and that a person stopped it.

![alfred, stopped following, then shut down](screenshots/59-09-alfred-stopped-following-then-shut-down.png)

## 10. alfred started up again

Start alfred has the hub start it as the server did. alfred answers again. Started afresh, it follows the hub as it does when it starts.

```
alfred at http://127.0.0.1:<port> answers; started by the hub: up, restarted 0 times
```

## 11. A page of another origin cannot drive a member

joe takes no request from a page other than its own, so this server forwards one only from a page of its own. A page elsewhere on this machine is refused before joe is asked, and joe goes on listening.

```
a member is driven from this server's own page, not from 'http://localhost:6283'
```

## What this page does not show

- **The real joe and alfred.** What they do with what they are told is for their own repositories to show: joe listening at a microphone while a job runs, alfred lining a job up against the camera's recordings. These stand-ins answer as each does and do nothing else.
- **A member's own page, opened.** Its window links to it where the table names one, and its name in Members opens it in a new tab, as page 25 shows.
- **A real database, or a real job heard.** alfred's service here is a plain server standing in for its database. joe's level and alfred's job are the stand-ins' own, since no microphone is opened and no job runs.
- **A token.** None is ever on the page. The hub makes it and hands it to the member, and the answer says only that the member holds one.
- **What changes on every run.** The members' addresses, on free ports, are blanked in the pictures and written `<port>` in what the page says.

Run it yourself:

```sh
uv run pytest tests/e2e/test_member_windows.py --start-server   # this page alone
uv run apothecary test all                                      # with every browser test
```
