# Cables

Cables, each kept as a circuit: its two plugs, the wire between each pair of contacts,
how each is checked with a meter and the ways such a cable fails
([docs/circuits.md](../../docs/circuits.md#cables)).

| Part | What it is |
|---|---|
| `usb_a_to_b` | USB-A to USB-B |
| `usb_a_to_micro_b` | USB-A to Micro-B |
| `usb_a_to_c` | USB-A to USB-C, USB 2.0 |

A cable here has no SCAD and is no part of the library's shapes: its folder holds a
`circuit.json` alone, written from the USB specifications.
