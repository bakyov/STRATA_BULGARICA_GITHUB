"""Reproducible historical replay, leakage, data integrity and score tests."""
from decimal import Decimal
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import calibration as c


class ForecastScores(unittest.TestCase):
    def test_replay_one_observation_changes_only_the_available_information(self):
        points=c._series()
        events=[int(q*200>=p*201) for (_,p),(_,q) in zip(points,points[1:])]
        for idx,r in enumerate(c._replay(points),60):
            before,after=(sum(events[idx-14:idx-2])+1)/14,(sum(events[idx-13:idx-1])+1)/14
            self.assertEqual(r['revision']['before'],before)
            self.assertEqual(r['revision']['after'],after)
            self.assertEqual((before==after),events[idx-14]==events[idx-2])
            self.assertEqual(r['revision']['admitted'],points[idx-1][0])
        alternate=list(points)
        alternate[-2:]=[('2025-11',90000),('2025-12',2000)]
        self.assertEqual(list(c._replay(alternate))[-1]['revision'],r['revision'])

    def test_exact_band_edges(self):
        for i in range(1, 10):
            point = i / 10
            self.assertEqual(c.band_index(math.nextafter(point, 0)), i - 1)
            self.assertEqual(c.band_index(point), i)
        self.assertEqual(c.band_index(Decimal("0.899999999999999999999999999999999")), 8)

    def test_denominator_and_boundaries(self):
        r = c.score([(0, 0), (0.1, 1), (Decimal("0.90"), 1), (1, 0), (None, 1), (.3, None)])
        self.assertEqual((r["eligible"], r["excluded"], r["events"]), (4, 2, 2))
        self.assertEqual(r["mean_brier"], 0.455)
        self.assertEqual(r["ece"], 0.45)
        self.assertEqual([x["count"] for x in r["calibration"]], [1, 1, 2])
        self.assertEqual(r["calibration"][-1], {"band": "90–100%", "count": 2,
                                               "mean_probability": 0.95, "event_rate": 0.5})

    def test_empty_and_invalid(self):
        self.assertIsNone(c.score([])["mean_brier"])
        self.assertIsNone(c.score([(None, 0)])["ece"])
        for pair in [(1.01, None), (-1, 0), (True, 1), (0, "0"), ("1", 1), (float("nan"), 0),
                     (1, float("inf")), (0.3, 0.5), (float("-inf"), None)]:
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                c.score([pair])

    def test_agreement_with_live_register_on_identical_input(self):
        import analytics
        pairs = [(r["model"], r["outcome"]) for r in c.benchmark(detail=True)["rows"]]
        rows = [{"details": {"Probability": p, "Outcome": "Yes" if y else "No",
                             "Brier score": (p - y)**2}} for p, y in pairs]
        a, b = analytics.performance(rows), c.score(pairs)
        for key in ["eligible", "excluded", "calibration", "mean_brier"]:
            self.assertEqual(a[key], b[key])


class Anomalies(unittest.TestCase):
    def test_short_and_flat(self):
        self.assertIsNone(c.anomaly([1] * 11, 99)["flagged"])
        self.assertIsNone(c.anomaly([2] * 12, 3)["robust_z"])
        self.assertTrue(c.anomaly([2] * 12, 3)["flagged"])
        self.assertFalse(c.anomaly([2] * 12, 2)["flagged"])

    def test_symmetric_and_robust(self):
        history = [-1, 0, 1] * 4
        self.assertFalse(c.anomaly(history, 2)["flagged"])
        for value in (8, -8):
            result = c.anomaly(history, value)
            self.assertTrue(result["flagged"])
            self.assertAlmostEqual(result["robust_z"], 0.67448975 * value)
        self.assertEqual(history, [-1, 0, 1] * 4)

    def test_invalid_inputs(self):
        for history, value, options in [([1], None, {}), ([float("nan")], 1, {}),
                                        ([], 1, {"threshold": 0}), ([], 1, {"minimum": 1})]:
            with self.assertRaises(ValueError):
                c.anomaly(history, value, **options)


class Replay(unittest.TestCase):
    def test_frozen_run_and_cross_check(self):
        b = c.benchmark()
        self.assertEqual((b["first"], b["last"], b["observations"]), ("2016-01", "2025-12", 181))
        self.assertEqual(b["model"]["eligible"], 120)
        self.assertEqual(b["model"]["events"], 39)
        self.assertEqual([b[k]["mean_brier"] for k in ("model", "baseline", "recent")],
                         [0.198270, 0.240257, 0.184014])
        self.assertEqual(b["annual"][6]["events"], 12)
        self.assertLess(b["annual"][6]["skill"], 0)
        self.assertEqual(b["alerts"], 5)
        self.assertEqual(b["cross_check"]["matched"], 23)
        self.assertEqual(b["cross_check"]["differences"], [
            dict(month="2025-09", measure="annual_percent", derived=4.0, published=4.1)])
        self.assertNotIn("rows", b)
        json.dumps(c.benchmark(detail=True), allow_nan=False)

    def test_no_access_to_lagged_or_future_observations(self):
        data = c._series()
        original = list(c._replay(data))
        self.assertEqual(original[0]["trained_through"], "2015-11")
        self.assertEqual(original[-1]["trained_through"], "2025-10")
        # Alter the withheld month, target and every later value. References
        # and model probabilities must remain identical through the target.
        for i in [0, 41, 118, 119]:
            first_unknown = 60 + i
            new = data[:first_unknown] + [(m, 100000) for m, _ in data[first_unknown:]]
            changed = list(c._replay(new))
            for k in ["model", "baseline", "recent"]:
                self.assertEqual([x[k] for x in original[:i+1]], [x[k] for x in changed[:i+1]])

    def test_year_sensitivity_is_paired_and_exposes_a_rank_reversal(self):
        windows = c.benchmark()["leave_one_year_out"]
        self.assertEqual(len(windows), 10)
        self.assertTrue(all(w["eligible"] == 108 for w in windows))
        self.assertEqual([w["omitted"] for w in windows if w["model"] < w["recent"]], ["2022"])
        self.assertEqual(windows[6]["model"], 0.149897)
        self.assertEqual(windows[6]["recent"], 0.196098)

    def test_inclusive_event_and_zero_reference_loss(self):
        points = [(m, 10000) for m, _ in c._series()[:62]]
        points[-1] = (points[-1][0], 10050)
        self.assertEqual(next(c._replay(points))["outcome"], 1)
        points[-1] = (points[-1][0], 10049)
        self.assertEqual(next(c._replay(points))["outcome"], 0)
        self.assertIsNone(c._metrics([dict(outcome=0, baseline=0, recent=0.1, model=0.2)])["skill"])

    def test_digest_and_windows_line_endings(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            for filename in c.DIGESTS:
                (path / filename).write_bytes((c.DATA / filename).read_bytes().replace(b"\r\n", b"\n")
                                               .replace(b"\n", b"\r\n"))
            with patch.object(c, "DATA", path):
                self.assertEqual(c.benchmark()["model"]["events"], 39)
                with (path / "bulgaria_hicp.csv").open("ab") as out:
                    out.write(b"2026-01,101.58\n")
                with self.assertRaisesRegex(ValueError, "Unverified benchmark data"):
                    c.benchmark()
