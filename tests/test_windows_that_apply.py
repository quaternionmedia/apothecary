"""Which of the Part's windows apply to a piece: one answer, said in every place.

``menu.part_windows`` answers, for a piece, whether Motion, Feedback, the Badge and
Circuit each apply to it, and for each that does not, why. ``GET /menu/windows`` gives
the page that answer for the piece selected, and the canvas ring, told the same piece,
greys Panels › Part's cells by it: the sentence a window says is the sentence its cell
says.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from apothecary import sites
from apothecary.api import app
from apothecary.menu import (
    NOTHING_SELECTED,
    PART_WINDOWS,
    Context,
    PartSeen,
    PictureContext,
    Pointing,
    Verdict,
    part_windows,
    resolve,
)
from apothecary.routes.menu import _windows_seen

client = TestClient(app)

UNIVERSE = "apothecary"
GARAGE = "garage"


@pytest.fixture(autouse=True)
def the_garage_as_it_ships():
    sites.store.reset(GARAGE)


def _whys(answer) -> dict:
    return {window: (None if verdict.ok else verdict.why) for window, verdict in answer.items()}


class TestTheAnswer:
    def test_it_names_the_four_windows_always(self):
        for site, path in ((UNIVERSE, "badge"), (GARAGE, "workbench"), (GARAGE, None)):
            answer = _windows_seen(site, path)
            assert tuple(answer) == PART_WINDOWS
            assert all(v.ok or v.why for v in answer.values()), "one that does not apply says why"

    def test_the_badge_has_its_window_and_its_cabinet(self):
        said = _whys(_windows_seen(UNIVERSE, "badge"))
        assert said["badge"] is None and said["part-feedback"] is None
        assert said["motion"] == (
            "badge declares no motion: its pieces do not move against one another"
        )
        assert said["part-circuit"] == "badge has no circuit kept"

    def test_a_part_whose_pieces_move_has_motion(self):
        said = _whys(_windows_seen(UNIVERSE, "cycloidal_disc"))
        assert said["motion"] is None
        assert said["badge"] == "cycloidal_disc is no badge: the Badge window composes parts/badge"

    def test_a_machine_with_a_circuit_kept_has_circuit_and_no_cabinet(self):
        said = _whys(_windows_seen(GARAGE, "cnc_router"))
        assert said["part-circuit"] is None
        assert said["part-feedback"] == "cnc_router is a machine: no piece is made of it"

    def test_a_board_is_bought(self):
        said = _whys(_windows_seen(GARAGE, "esp32_blink"))
        assert said["part-feedback"] == "esp32_blink is a board: it is bought, not made"

    def test_a_printers_own_board_is_a_board(self):
        said = _whys(_windows_seen(GARAGE, "printer_1.frame_system.mainboard"))
        assert said["part-feedback"] == "mainboard is a board: it is bought, not made"

    def test_a_piece_inside_a_printer_is_not_made(self):
        """No piece of the garage is one: a part that is no board, inside a printer."""
        fan = SimpleNamespace(part_ref="fan_duct", sketch_ref=None, build_volume=None)
        about = PictureContext(printers=["printer_1"], part=PartSeen())
        said = _whys(part_windows("printer_1.hotend.fan_duct", fan, about))
        assert said["part-feedback"] == "fan_duct is part of a printer: no piece is made of it"
        # The same piece standing on a bench is made, and filed.
        about = PictureContext(printers=["printer_1"], part=PartSeen())
        assert _whys(part_windows("workbench.fan_duct", fan, about))["part-feedback"] is None

    def test_a_piece_drawn_from_no_part_has_none_of_them(self):
        said = _whys(_windows_seen(GARAGE, "workbench"))
        assert set(said.values()) == {"workbench is drawn from no part"}

    @pytest.mark.parametrize("path", [None, "", "no_such_piece"])
    def test_with_nothing_selected_feedback_and_circuit_still_apply(self, path):
        """Each lists every part's from a drop-down of its own; Motion and the Badge
        show a piece's and have none."""
        said = _whys(_windows_seen(GARAGE, path))
        assert said == {
            "motion": NOTHING_SELECTED,
            "part-feedback": None,
            "badge": NOTHING_SELECTED,
            "part-circuit": None,
        }

    def test_it_is_a_function_of_what_it_is_told(self):
        assert part_windows(None, None) == _windows_seen(None, None)


class TestTheRoute:
    def test_it_gives_the_answer_for_a_piece(self):
        body = client.get("/menu/windows", params={"site": UNIVERSE, "path": "badge"}).json()
        assert body == {
            window: verdict.model_dump()
            for window, verdict in _windows_seen(UNIVERSE, "badge").items()
        }
        assert list(body) == list(PART_WINDOWS)
        assert list(body["motion"]) == ["ok", "why", "kind"]

    def test_with_no_piece_it_answers_for_nothing_selected(self):
        body = client.get("/menu/windows", params={"site": GARAGE}).json()
        assert body["motion"] == {"ok": False, "why": NOTHING_SELECTED, "kind": None}
        assert body["part-circuit"]["ok"] is True

    def test_a_site_that_is_not_there_is_nothing_selected(self):
        body = client.get("/menu/windows", params={"site": "nowhere", "path": "badge"}).json()
        assert body["badge"]["why"] == NOTHING_SELECTED


def _cell(options, *ids):
    """The option reached by following ``ids`` down from ``options``."""
    found = None
    for option_id in ids:
        found = next(o for o in options if o.id == option_id)
        options = found.children or []
    return found


def _of_part(ring):
    return {cell.id: cell for cell in _cell(ring.options, "panels", "panels:part").children}


class TestTheCanvasRing:
    CANVAS = Context(pointing=Pointing.CANVAS)

    def test_told_nothing_it_greys_nothing(self):
        cells = _of_part(resolve(self.CANVAS, sites.store.get(GARAGE)))
        assert [c.enabled for c in cells.values()] == [True, True, True]

    def test_a_window_that_does_not_apply_has_its_cell_greyed_with_why(self):
        answer = _windows_seen(UNIVERSE, "badge")
        cells = _of_part(resolve(self.CANVAS, sites.store.get(UNIVERSE), windows=answer))
        assert cells["panel:badge"].enabled and cells["panel:badge"].why is None
        assert not cells["panel:motion"].enabled
        assert cells["panel:motion"].why == answer["motion"].why
        assert cells["panel:selected"].enabled, "Selected is every piece's"

    def test_greying_moves_no_cell(self):
        site = sites.store.get(UNIVERSE)
        plain = _of_part(resolve(self.CANVAS, site))
        greyed = _of_part(resolve(self.CANVAS, site, windows=part_windows(None, None)))
        assert [(c.id, c.cell) for c in plain.values()] == [(c.id, c.cell) for c in greyed.values()]

    def test_the_ring_told_the_piece_selected_says_what_the_route_says(self):
        """One answer in two places: Panels › Part's cells, and ``GET /menu/windows``."""
        for site, path in (
            (UNIVERSE, "badge"),
            (UNIVERSE, "cycloidal_disc"),
            (GARAGE, "workbench"),
        ):
            ring = client.post(
                "/menu/resolve",
                json={
                    "context": {"pointing": "canvas", "targets": []},
                    "site": site,
                    "selected": path,
                },
            ).json()
            cells = {
                c["id"]: c
                for c in next(
                    p
                    for p in next(o for o in ring["options"] if o["id"] == "panels")["children"]
                    if p["id"] == "panels:part"
                )["children"]
            }
            said = client.get("/menu/windows", params={"site": site, "path": path}).json()
            for window in ("motion", "badge"):
                assert cells[f"panel:{window}"]["enabled"] is said[window]["ok"], (path, window)
                assert cells[f"panel:{window}"]["why"] == said[window]["why"], (path, window)

    def test_with_no_piece_told_the_two_are_greyed_as_nothing_selected(self):
        ring = client.post(
            "/menu/resolve", json={"context": {"pointing": "canvas", "targets": []}, "site": GARAGE}
        ).json()
        panels = next(o for o in ring["options"] if o["id"] == "panels")["children"]
        cells = {
            c["id"]: c for c in next(p for p in panels if p["id"] == "panels:part")["children"]
        }
        assert cells["panel:motion"]["why"] == NOTHING_SELECTED
        assert cells["panel:badge"]["why"] == NOTHING_SELECTED
        assert cells["panel:selected"]["enabled"] is True


def test_a_verdict_that_does_not_apply_is_a_refusal_with_words():
    assert Verdict(ok=False, why=NOTHING_SELECTED).why.startswith("nothing is selected")
