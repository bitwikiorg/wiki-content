#!/usr/bin/env python3
"""Exact direction and cross-depth arithmetic check for one actual Markov example."""

import argparse
import json
import re
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BLOCK = re.compile(r"{{#mermaid:(stateDiagram-v2[\s\S]*?)\n}}")
EDGE = re.compile(r"([A-Z]) --> ([A-Z]): ([0-9]+) percent")
EQUATION = re.compile(r"chance of going from Running to Stopped in two steps is <math>([0-9.]+)\(([0-9.]+)\)\+([0-9.]+)\(([0-9.]+)\)=([0-9.]+)</math>")


def inputs():
    simple = (ROOT / "Main/Markov chain/Simple.mediawiki").read_text(encoding="utf-8")
    technical = (ROOT / "Main/Markov chain/Technical.mediawiki").read_text(encoding="utf-8")
    candidates = BLOCK.findall(simple)
    if len(candidates) != 1:
        raise ValueError(f"expected one Markov state diagram, found {len(candidates)}")
    diagram = candidates[0]
    opposite = {"20": "40", "40": "20", "60": "80", "80": "60"}
    altered = EDGE.sub(lambda m: f"{m[1]} --> {m[2]}: {opposite[m[3]]} percent", diagram)
    return diagram, altered, technical


def model(diagram):
    labels = dict(re.findall(r'state "(Running|Stopped)" as ([A-Z])', diagram))
    if set(labels) != {"Running", "Stopped"} or len(set(labels.values())) != 2:
        raise ValueError("state identifiers are absent or ambiguous")
    edges = EDGE.findall(diagram)
    probs = {(a, b): Fraction(int(p), 100) for a, b, p in edges}
    if len(edges) != 4 or set(probs) != {(a, b) for a in labels.values() for b in labels.values()}:
        raise ValueError("two-state example requires four unique directed cells")
    if any(sum(p for (source, _), p in probs.items() if source == a) != 1 for a in labels.values()):
        raise ValueError("outgoing probabilities do not sum to one")
    return probs, labels["Running"], labels["Stopped"]


def compare(diagram, technical):
    probs, r, s = model(diagram)
    steps = (probs[r, r], probs[r, s], probs[r, s], probs[s, s])
    two_step = steps[0] * steps[1] + steps[2] * steps[3]
    match = EQUATION.search(technical)
    if not match:
        raise ValueError("two-step claim locator changed; inspect the new Technical wording")
    claim = tuple(map(Fraction, match.groups()))
    return two_step, claim[-1], (*steps, two_step) == claim


class Fidelity(unittest.TestCase):
    def test_authored_state_arrows_fit_technical_claim(self):
        diagram, _, tech = inputs()
        self.assertEqual(compare(diagram, tech), (Fraction(28, 100), Fraction(28, 100), True))

    def test_same_labels_and_valid_rows_do_not_guarantee_same_claim(self):
        diagram, altered, tech = inputs()
        self.assertCountEqual([p for _, _, p in EDGE.findall(diagram)], [p for _, _, p in EDGE.findall(altered)])
        self.assertEqual(compare(altered, tech), (Fraction(56, 100), Fraction(28, 100), False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit-fixture", type=Path, help="Write source-derived cases to a scratch JSON path for the optional browser test.")
    args, unittest_args = parser.parse_known_args()
    if args.emit_fixture:
        authored, mutant, tech = inputs()
        args.emit_fixture.write_text(json.dumps([
            {"state_source": case, "matches_technical": compare(case, tech)[-1]}
            for case in [authored, mutant]
        ], indent=2) + "\n", encoding="utf-8")
    unittest.main(argv=[__file__, *unittest_args])
