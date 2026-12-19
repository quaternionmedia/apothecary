# 20 — A part through the router

**Hermetic.** The controller here is the simulated one, and nothing opens a port. `uv
run pytest` and `apothecary test run` run this page as a doctest, so every value shown
is the value the run computed. The examples drive the seam in this process against the
simulated controller (`grbl.SimulatedRouter`), whose moves take no time. The real router
is section I of [governance/qm/project/bench-checklist.md](../governance/qm/project/bench-checklist.md).

This page takes one part round the subtractive loop: a design that says how it is cut,
the toolpath written from it, the cut streamed from here, the job watched, the cut
measured against the design, and the design changed and cut again.
[docs/cam.md](../docs/cam.md) is the reference for the toolpath,
[docs/cnc.md](../docs/cnc.md) for the router, and [the
plan](../governance/qm/project/plans/subtractive-loop-2026-11-04.md) for what comes next. [Page
24](24-a-cut-from-the-card.md) is the same cut from the page's Cut card, pictured step
by step. [Page 56](56-a-router-calibrated-by-a-face.md) is the 😮 of the last section,
cut and measured in the page.

## The design: a coupon on the router's table

The garage holds a router coupon, a plate with a pocket and a column of holes
(`parts/router_coupon`). It lies on a spoilboard on the router's table. Its stock's
front-left corner is at the working area's, and the plate is `stock_margin` in from it:

    >>> from apothecary.example_hierarchy import CNC_ROUTER_POSITION, create_example_site
    >>> from apothecary.projects.parts import anolex_4060_evo_ultra_2 as anolex
    >>> site = create_example_site()
    >>> coupon = next(piece for piece in site.children if piece.name == "router_coupon")
    >>> coupon.part_ref
    'router_coupon'
    >>> zero = CNC_ROUTER_POSITION + anolex.WORK_ORIGIN
    >>> (coupon.position.x - zero.x, coupon.position.y - zero.y, coupon.position.z - zero.z)
    (10.0, 10.0, 5.0)

Beside its geometry the part says how it is cut: the stock it comes from, and the
operations that make it, in order. They are the pocket, the holes and the outline, each
sized by a parameter:

    >>> from apothecary.projects.parts.router_coupon import DEFAULT as part, Params
    >>> cuts = part.cuts()
    >>> (cuts.stock.x, cuts.stock.y, cuts.stock.thickness)
    (140.0, 100.0, 10.0)
    >>> [(op.kind, op.depth) for op in cuts.operations]
    [('pocket', 4.0), ('hole', 10.5), ('hole', 10.5), ('outline', 10.5)]
    >>> (cuts.tool.label, cuts.feeds.cut, cuts.feeds.plunge, cuts.feeds.rpm)
    ('6 mm two-flute end mill', 800.0, 300.0, 12000)

## The toolpath

`apothecary.cam.toolpath.write` turns the cuts into GRBL's dialect. A header names what
the file is for. The tool is lifted first, whatever it stood at, and the spindle is
brought up to speed. Each operation follows in passes of two millimetres. Each pass is
announced on the line before it, so the cut can say where it is. The tool comes down
through the air at the rapid rate to half a millimetre over the stock, and is fed in
from there at the plunge's feed.

    >>> from apothecary.cam import toolpath
    >>> written = toolpath.write(cuts, "router_coupon")
    >>> print("\n".join(written.lines[:15]))
    (apothecary toolpath: router_coupon)
    (tool: 6 mm two-flute end mill, 6 mm, 2 flutes)
    (stock: 140 x 100 x 10 mm, zero at its front-left top corner)
    (feeds: cut 800, plunge 300 mm/min, 12000 rpm; 2 mm a pass)
    G21
    G90
    G17
    G54
    G0 Z5
    M3 S12000
    G4 P2
    (op 1/4 pass 1/2: pocket 40 x 30 at 30,35 to z -2)
    G0 X33 Y38
    G0 Z0.5
    G1 Z-2 F300
    >>> [(op.words, op.passes) for op in written.operations]
    [('pocket 40 x 30 at 30,35, 4 deep', 2), ('hole 3 mm at 110,36.667, 10.5 deep', 6), ('hole 3 mm at 110,63.333, 10.5 deep', 6), ('outline 120 x 80 at 10,10, 10.5 deep', 6)]
    >>> (len(written.lines), written.length_mm, written.time_s)
    (133, 3515.1, 275.3)

The holes are 3 mm and the tool is 6, so they cannot be cut as designed. The toolpath
bores them to the tool, and says so. The cut hands that fact back to the design.

    >>> for message in written.messages:
    ...     print(message)
    hole 3 mm at 110,36.667 is smaller than the 6 mm tool: bored to the tool
    hole 3 mm at 110,63.333 is smaller than the 6 mm tool: bored to the tool

The file is checked in the router's dialect, as any file kept for a router is. The check
returns the lines it would send, and every reason it may not be sent.

    >>> from apothecary.firmware import grbl
    >>> grbl.check_gcode(toolpath.text(written))
    (109, [])

## Kept, and cut from here

`apothecary.cam.service.cut_into` writes the toolpath for a router, keeps it
where the Cut card keeps a file, and records what made it beside the file. In
the page this is the Cut card's **Toolpath**, or Toolpath on the part's ring.

    >>> from apothecary.cam import service
    >>> from apothecary.cam.models import CutFor
    >>> PORT = "/dev/ttySIM"
    >>> record = service.cut_into("router_coupon", CutFor(name="cnc_router", site="garage", port=PORT))
    >>> (record.name, record.lines, record.problems)
    ('router_coupon-cnc_router.nc', 109, [])
    >>> service.get_record(record.file_id) == record
    True

The simulated controller is identified and the latch armed. The work zero is set at the
stock's corner where the tool stands, which is the pad's Zero. The toolpath's
coordinates count from that corner. Without it the first move would be outside the
travel, and the controller would say so.

    >>> from apothecary.firmware import devices, gcode, grbl
    >>> from apothecary.firmware.models import DeviceInfo
    >>> links = gcode.PrinterLinks(factory=grbl.SimulatedRouter)
    >>> link = links.open(PORT, 115200)
    >>> link._t.time_scale = 0   # its moves take no time on this page
    >>> info = grbl.identify_router(link)
    >>> devices.get_state().remember_device(DeviceInfo(port=PORT, label="the simulated router", printer=info))
    >>> _ = links.control.arm(PORT)
    >>> devices.printer_control(PORT, "G10 L20 P1 X0 Y0 Z0", links=links).lines
    ['ok']

The cut is a job of the router. It is streamed a line at a time with the planner's room
counted, and names the operation it is in as it goes.

    >>> job = devices.start_print(PORT, record.file_id, links=links)
    >>> job.thread.join(10)
    >>> (job.stage, job.error, job.sent, job.total)
    ('done', None, 109, 109)
    >>> job.snapshot()["operation"]
    'op 4/4 pass 6/6: outline 120 x 80 at 10,10 to z -10.5'

## Watched

The job is a record of the router's, as a print's is of the printer's. The next poll
finds the controller idle, its spindle off, and the tool back over the zero at the safe
height.

    >>> (job.record.kind, job.record.machine.kind, job.record.outcome, job.record.detail["sent"])
    ('cut', 'router', 'done', 109)
    >>> status = devices.printer_status(PORT, links=links)
    >>> (status.state, status.spindle.on, status.work_position)
    ('idle', False, {'x': 0.0, 'y': 0.0, 'z': 5.0, 'a': 0.0})

A cut that takes time is watched the same way, poll by poll. The Machine's progress line
names the operation beside the percentage, the badge reads *running · cut*, and the
Status card shows the tool moving in the work zero and in machine coordinates. The cards
are page 19's, and `tests/e2e/test_router_ui.py` drives one in a browser.

## As cut, measured against the design

The simulated controller keeps every block it runs. The cutting moves at a depth,
widened by the tool's radius, are the material gone. The pocket as cut is the pocket as
designed, and each hole is the tool's width, not the design's.

    >>> from apothecary.cam import measure
    >>> trace = link._t.trace
    >>> pocket = cuts.operations[0]
    >>> around = (pocket.x - 1, pocket.y - 1, pocket.x + pocket.w + 1, pocket.y + pocket.h + 1)
    >>> measure.size(measure.extent(trace, z=-pocket.depth, tool_diameter=cuts.tool.diameter, within=around))
    (40.0, 30.0)
    >>> hole = cuts.operations[1]
    >>> around = (hole.x - 5, hole.y - 5, hole.x + 5, hole.y + 5)
    >>> measure.size(measure.extent(trace, z=-1, tool_diameter=cuts.tool.diameter, within=around))
    (6.0, 6.0)
    >>> hole.diameter
    3.0

## The iteration

The design changes where the cut said it must. The holes become 8 mm, wider than the
tool, so they are bored in circles. The toolpath has no message, and the second cut
leaves holes of the size designed.

    >>> cuts = part.cuts(Params(hole_diameter=8).model_dump())
    >>> written = toolpath.write(cuts, "router_coupon")
    >>> (written.messages, written.operations[1].words)
    ([], 'hole 8 mm at 110,36.667, 10.5 deep')
    >>> kept = devices.save_print_file("router_coupon-8mm.nc", toolpath.text(written).encode(), machine="router")
    >>> link._t.trace.clear()
    >>> job = devices.start_print(PORT, kept.id, links=links)
    >>> job.thread.join(10)
    >>> job.stage
    'done'
    >>> hole = cuts.operations[1]
    >>> around = (hole.x - 6, hole.y - 6, hole.x + 6, hole.y + 6)
    >>> measure.size(measure.extent(link._t.trace, z=-1, tool_diameter=cuts.tool.diameter, within=around))
    (8.0, 8.0)
    >>> links.close(PORT)
    True

In the page the same change is made in the part's editor: Part › Edit, the hole's size,
then Apply. Toolpath on the variant drawn and ▶ Cut follow.
`tests/e2e/test_router_ui.py` goes round it in a browser.

## Measured by hand, fed back

The simulated tool cuts exactly its diameter. A real one runs out or bends, and cuts
wider. The piece made to find out by how much is a 😮 (`parts/router_emoji`). Its face is
cut around from outside, and its eyes and mouth are bored inside. Each is named in its
cuts, so its toolpath says what to measure.

    >>> router = CutFor(name="cnc_router", site="garage", path="cnc_router", port=PORT)
    >>> emoji = service.cut_into("router_emoji", router)
    >>> for feature in emoji.features:
    ...     print(feature.side, "|", feature.words)
    inside | eye: the hole across, 10 mm
    inside | mouth: the hole across, 20 mm
    outside | face: the disc across, 60 mm
    >>> emoji.allowance is None
    True

Cut the piece, measure each feature across with calipers, and type what it measures. In
the page that is under *measured* in the part's Feedback window, where the measurement
is filed in the piece's drawer. The holes come out big and the face small by about the
same amount, which is the tool's. What is left, the same way on both in proportion to
their size, is the scale: the controller's steps per millimetre. The scale is said, and
not applied.

    >>> from apothecary.cam import measured
    >>> kept = measured.measure(emoji, {"eye": 10.12, "mouth": 20.14, "face": 59.84})
    >>> print(measured.said(kept.measurements[-1]))
    router_emoji measured eye +0.12, mouth +0.14, face -0.16 mm against what was designed; scale -0.04%, the steps per millimetre's, not applied; tool_allowance +0.000 -> +0.136 mm
    >>> (kept.router, kept.tool, kept.value)
    ('cnc_router', 6.0, 0.136)

The allowance is kept for this router and its 6 mm tool, and the router's next toolpath
takes it. Every offset is made with the tool as wide as it cuts, so the face's path
stands a little further out.

    >>> again = service.cut_into("router_emoji", router)
    >>> (again.allowance.value, again.allowance.origin)
    (0.136, 'measured')
    >>> (emoji.bounds.min[:2], again.bounds.min[:2])
    ([4.0, 4.0], [3.864, 3.864])

A size that is not of the piece is refused, and nothing is kept:

    >>> measured.measure(again, {"face": 64})
    Traceback (most recent call last):
    apothecary.cam.measured.Refused: face 64 mm against 60 mm designed is more than 5% off: not this toolpath's piece, or measured across something else -- measure it again, or choose the file it was cut from

This page does not show the bench. The real controller has been identified and polled
once, and no real piece has been measured by hand.
