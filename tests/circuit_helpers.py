"""A small board made for the circuit tests: a 12 V input, a regulator making 5 V, a
socket with both on it and a serial cable, and three ways it fails."""

from __future__ import annotations

SILK = {"how": "silkscreen", "said": "printed beside it"}
GUESS = {"how": "inferred", "said": "from the order a cable of this kind is wired in"}


def board() -> dict:
    return {
        "part": "toy_board",
        "about": "A board made for a test.",
        "board": {"name": "TOY-1", "wide": 60, "deep": 40, "source": SILK},
        "nets": [
            {"name": "12V", "volts": 12, "side": "motor", "source": SILK},
            {"name": "5V", "volts": 5, "side": "logic", "source": SILK},
            {"name": "GND", "volts": 0, "side": "logic", "source": SILK},
            {"name": "SIG", "side": "logic", "source": GUESS},
        ],
        "connectors": [
            {
                "name": "J1",
                "first": "the end nearest the board's corner",
                "at": {"x": 50, "y": 5},
                "source": SILK,
                "pins": [
                    {"number": 1, "name": "DC", "net": "12V", "source": GUESS},
                    {"number": 2, "name": "GND", "net": "GND", "source": GUESS},
                    {"number": 3, "name": "SIG", "net": "SIG", "source": GUESS},
                ],
            }
        ],
        "components": [
            {
                "name": "U1",
                "what": "the regulator that makes 5 V",
                "marking": "1117",
                "nets": ["12V", "5V", "GND"],
                "at": {"x": 10, "y": 30},
                "source": SILK,
            },
            {"name": "U2", "what": "the serial chip", "nets": ["5V", "GND"], "source": GUESS},
        ],
        "points": [
            {"name": "IN+", "net": "12V", "at": {"x": 5, "y": 5}, "source": SILK},
            {"name": "IN-", "net": "GND", "source": SILK},
            {"name": "U1 tab", "net": "5V", "source": GUESS},
        ],
        "checks": [
            {
                "name": "pin-order",
                "kind": "continuity",
                "power": "off",
                "between": ["J1.2", "IN-"],
                "words": "Continuity from J1's second pin to the input's negative terminal.",
                "outcomes": [
                    {"name": "joined", "words": "the pin is ground"},
                    {"name": "open", "words": "the pin is not ground"},
                ],
                "confirms": {"outcome": "joined", "places": ["J1.2"]},
            },
            {
                "name": "rail-5v",
                "kind": "voltage",
                "power": "on",
                "between": ["U1 tab", "IN-"],
                "words": "Volts from the regulator's tab to the input's negative terminal.",
                "outcomes": [
                    {"name": "missing", "words": "no 5 V", "most": 0.5},
                    {"name": "low", "words": "5 V is low", "least": 0.5, "most": 4.75},
                    {"name": "good", "words": "5 V is there", "least": 4.75, "most": 5.25},
                    {"name": "high", "words": "5 V is too high", "least": 5.25},
                ],
            },
            {
                "name": "signal-pin",
                "kind": "look",
                "power": "off",
                "between": ["J1.3"],
                "words": "Look at J1's third pin.",
                "outcomes": [
                    {"name": "clean", "words": "the pin is bright"},
                    {"name": "burnt", "words": "the pin is browned"},
                ],
            },
            {
                "name": "cable",
                "kind": "act",
                "power": "cabled",
                "words": "Plug the serial cable in and see whether the computer lists it.",
                "outcomes": [
                    {"name": "listed", "words": "the computer lists it"},
                    {"name": "silent", "words": "the computer lists nothing"},
                ],
                "needs": {"rail-5v": ["good"]},
            },
        ],
        "modes": [
            {
                "name": "regulator",
                "title": "The regulator is dead",
                "words": "U1 makes no 5 V.",
                "affects": ["U1", "5V"],
                "allows": {"rail-5v": ["missing", "low"]},
                "fix": "Replace U1.",
            },
            {
                "name": "burnt-pin",
                "title": "The signal pin took the input's voltage",
                "words": "12 V reached SIG.",
                "affects": ["J1.3", "U2"],
                "allows": {"signal-pin": ["burnt"], "rail-5v": ["good", "low"]},
                "fix": "Replace U2.",
            },
            {
                "name": "serial-chip",
                "title": "The serial chip is dead",
                "words": "U2 alone failed.",
                "affects": ["U2"],
                "allows": {"rail-5v": ["good"], "cable": ["silent"], "signal-pin": ["clean"]},
                "fix": "Replace U2, or use another serial adapter.",
            },
        ],
    }
