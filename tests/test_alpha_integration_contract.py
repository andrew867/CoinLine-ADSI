"""Deterministic handoff contract, distinct from native acceptance."""

import json
from pathlib import Path
import unittest

from alpha_pcm_fixture import vectors
from coinline_adsi import audio, wire


ROOT = Path(__file__).resolve().parents[1]


class IntegrationContractTests(unittest.TestCase):
    def test_long_frame_fixture_and_exact_gap(self):
        frame, cases, gap_start = vectors()
        self.assertEqual(vectors(), (frame, cases, gap_start))
        self.assertGreaterEqual(len(frame), 240)
        self.assertLessEqual(len(frame), wire.PAYLOAD_LIMIT + 4)
        self.assertEqual(audio.RATE, 8000)
        clean, damaged = cases["long-frame.pcm"], cases["long-frame-gap.pcm"]
        start = gap_start * 2
        self.assertEqual(len(clean), len(damaged))
        self.assertEqual(clean[:start], damaged[:start])
        self.assertEqual(damaged[start:start + 320], bytes(320))
        self.assertNotEqual(clean[start:start + 320], bytes(320))
        self.assertEqual(clean[start + 320:], damaged[start + 320:])

    def test_exact_free_aliases_and_separate_paid_control(self):
        fixture = json.loads((ROOT / "fixtures/scenarios/alpha-co-route-contract.json").read_text())
        routes = fixture["routes"]
        self.assertEqual({row["extension"] for row in routes}, {"2374", "6500", "6501", "6502", "6503", "6505", "6506", "6507", "6508"})
        aliases = [alias for row in routes for alias in row["aliases"]]
        self.assertEqual(len(aliases), 27)
        self.assertEqual(len(aliases), len(set(aliases)))
        for row in routes:
            short, ten, eleven = row["aliases"]
            self.assertEqual(short, row["extension"])
            self.assertEqual(eleven, "1" + ten)
            self.assertEqual(row["costCents"], 0)
        paid = fixture["ordinaryPaidControl"]
        self.assertGreater(paid["costCents"], 0)
        self.assertNotIn(paid["syntheticNumber"], aliases)
        self.assertTrue(set(fixture["excludedExtensions"]).isdisjoint(aliases))
