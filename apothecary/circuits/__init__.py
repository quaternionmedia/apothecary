"""A board's circuit, the readings taken on it, and what they say is wrong.

``models`` is the circuit: nets, connectors, components, test points, checks and failure
modes, each fact with where it came from. ``record`` reads a part's
(``parts/<part>/circuit.json``). ``readings`` files what a person read at the board, in
the state folder. ``diagnosis`` reads those against the failure modes: which are ruled
out, which remain, and the check to take next. ``seam`` writes all of it out as one graph
document, for codecarto. docs/circuits.md is the reference.

It solves nothing and holds no component's value. A failure nobody wrote down is not
found, and the order it gives checks in is a caution, not a safety system.
"""
