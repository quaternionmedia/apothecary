"""The router's controller board: its circuit as kept beside the part, and the order
its diagnosis takes its checks in."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from apothecary.circuits import diagnosis, readings, record

ROUTER = "anolex_4060_evo_ultra_2"


def at(minutes: int) -> datetime:
    return datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes)


def test_the_router_s_board_is_kept_and_holds_together():
    board_ = record.of(ROUTER)
    assert ROUTER in record.parts()
    assert board_.board.name == "A-X5.8.6"
    assert [p.name for p in board_.connector("A-CLM").pins] == ["EN", "DIR", "STP", "GND", "DC"]
    assert board_.place("A-CLM.GND") == ("A-CLM.4", "GND")
    # Every mode can be told from every other by some check it speaks of.
    for one in board_.modes:
        for other in board_.modes:
            if one is other:
                continue
            apart = [
                c
                for c in set(one.allows) & set(other.allows)
                if not set(one.allows[c]) & set(other.allows[c])
            ]
            assert apart, f"no check tells {one.name} from {other.name}"


def test_the_router_s_cable_goes_in_only_after_its_rails_and_its_socket_read_good():
    board_ = record.of(ROUTER)
    assert board_.check("usb").power == "cabled"
    assert board_.check("usb").needs == {
        "rail-5v": ["good"],
        "rail-3v3": ["good"],
        "usb-socket": ["safe"],
    }
    # Walk the diagnosis with the board sound: the cable is the last thing offered.
    sound = {
        "supply-short": "clear",
        "grounds-joined": "joined",
        "logic-load": "clear",
        "rail-24v": "good",
        "rail-5v": "good",
        "rail-3v3": "good",
        "wifi": "up",
        "usb-socket": "safe",
        "usb": "listed",
    }
    taken: list = []
    order: list = []
    found = diagnosis.diagnose(board_, taken)
    while found.next is not None:
        check = board_.check(found.next.check)
        order.append((check.name, check.power))
        taken.append(
            readings.read_as(check, sound[check.name]).model_copy(
                update={"id": f"r{len(taken) + 1}", "at": at(len(taken))}
            )
        )
        found = diagnosis.diagnose(board_, taken)
    powers = [power for _, power in order]
    assert powers == sorted(powers, key=["off", "on", "cabled"].index)
    # One failure remains once the cable is listed, so nothing more is asked.
    assert order[-1] == ("usb", "cabled")
    assert order.index(("usb-socket", "on")) < order.index(("usb", "cabled"))
    assert found.remain == ["board-sound"]


def test_a_router_that_says_its_version_has_power_and_a_processor_that_runs():
    board_ = record.of(ROUTER)
    assert board_.check("answers").needs == {"usb": ["listed"]}
    taken = [
        readings.read_as(board_.check(name), said).model_copy(update={"id": f"r{n}", "at": at(n)})
        for n, (name, said) in enumerate([("usb", "listed"), ("answers", "answers")], 1)
    ]
    found = diagnosis.diagnose(board_, taken)
    assert "supply-shorted" not in found.remain
    assert "through-isolators" not in found.remain
    assert "board-sound" in found.remain
    # Silent while listed, the board is not the sound one.
    taken[1] = readings.read_as(board_.check("answers"), "silent").model_copy(
        update={"id": "r2", "at": at(2)}
    )
    assert "board-sound" not in diagnosis.diagnose(board_, taken).remain


def test_the_router_s_wifi_check_looks_on_the_house_s_network_too():
    # A controller that joins the house's network makes none of its own.
    wifi = record.of(ROUTER).check("wifi")
    assert "house's network" in wifi.words


def test_the_router_s_wifi_check_is_left_untaken_where_the_radio_is_off():
    # No page opens on a sound board whose radio is off, and absent would rule it out.
    board_ = record.of(ROUTER)
    assert "untaken where the radio is turned off" in board_.check("wifi").words
    assert "absent" not in board_.mode("board-sound").allows["wifi"]
