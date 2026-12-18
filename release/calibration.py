"""Offline forecast diagnostics and reproducible, retrospective Bulgarian HICP replay."""
import argparse
from bisect import bisect_right
import csv
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import io
import json
import math
from pathlib import Path
from statistics import median


DATA = Path(__file__).resolve().parent / "benchmark"
SOURCE = "https://fred.stlouisfed.org/data/CP0000BGM086NEST"
CHECK = "https://www.nsi.bg/en/file/33557/inflation_and_consumer_price_indices.pdf#page=2"
DIGESTS = {
    "bulgaria_hicp.csv": "ef1a866b4e45019161cdfd4960899e6ac0c33e102287ff45838354159da74f3c",
    "nsi_hicp_2025.csv": "f36e7f77d36a3f26e977e7d104ee0c950400a4f7eeaf2a1e5f6882e5f2596f22",
}
BOUNDARIES = tuple(Decimal(f"0.{k}") for k in range(1, 10))


def _number(x):
    if isinstance(x, bool) or not isinstance(x, (int, float, Decimal)):
        raise ValueError("A finite number is required.")
    try:
        if math.isfinite(x):
            return float(x)
    except OverflowError:
        pass
    raise ValueError("A finite number is required.")


def band_index(probability):
    """Assign the stated decimal to [0, .1), ... , [.9, 1] without rounding a product."""
    _number(probability)
    if not 0 <= probability <= 1:
        raise ValueError("A probability must be between zero and one.")
    return bisect_right(BOUNDARIES, Decimal(str(probability)))


def score(pairs):
    """Score one (probability, binary outcome) per original. None means unavailable."""
    groups = defaultdict(list)
    losses = []
    excluded = events = 0
    for probability, outcome in pairs:
        if probability is not None:
            band = band_index(probability)
            p = float(probability)
        if outcome is not None and (not isinstance(outcome, (int, float)) or outcome not in (0, 1)):
            raise ValueError("Provide 0, 1 or None for the outcome.")
        if probability is None or outcome is None:
            excluded += 1
            continue
        events += int(outcome)
        losses.append((p - outcome) ** 2)
        groups[band].append((p, outcome))

    calibration = []
    gap = 0
    for k, entries in sorted(groups.items()):
        n = len(entries)
        prediction = math.fsum(p for p, _ in entries) / n
        observed = sum(y for _, y in entries) / n
        gap += n * abs(prediction - observed)
        calibration.append(dict(band=f"{k*10}–{k*10+10}%", count=n,
                                mean_probability=round(prediction, 5), event_rate=round(observed, 5)))
    count = len(losses)
    return dict(eligible=count, excluded=excluded, events=events,
                mean_brier=round(math.fsum(losses) / count, 6) if count else None,
                calibration=calibration, ece=round(gap / count, 6) if count else None)


def anomaly(history, value, *, threshold=3.5, minimum=12):
    """Compare one observation to prior values only. Review flags do not imply causality."""
    data = [_number(v) for v in history]
    x, limit = _number(value), _number(threshold)
    if type(minimum) is not int or minimum < 3 or limit <= 0:
        raise ValueError("Require at least three observations and a positive threshold.")
    result = dict(count=len(data), threshold=limit, robust_z=None, flagged=None)
    if len(data) < minimum:
        return dict(result, status="Insufficient history",
                    reason=f"Need at least {minimum} prior observations.")
    centre = _number(median(data))
    mad = _number(median(abs(v - centre) for v in data))
    result.update(median=centre, mad=mad)
    if not mad:
        changed = x != centre
        result.update(flagged=changed, status="Review" if changed else "Stable",
                      reason="Zero median absolute deviation. " +
                      ("Observation differs from the median." if changed else "Observation equals the median."))
        return result
    z = _number(0.67448975 * (x - centre) / mad)
    flagged = abs(z) >= limit
    result.update(robust_z=z, flagged=flagged, status="Review" if flagged else "Stable",
                  reason=("Absolute robust score meets the review threshold." if flagged
                          else "Absolute robust score is below the review threshold."))
    return result


def _read(name):
    raw = (DATA / name).read_bytes().replace(b"\r\n", b"\n")
    if sha256(raw).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Unverified benchmark data in {name}.")
    return list(csv.DictReader(io.StringIO(raw.decode("ascii"))))


def _series():
    # Keep exact hundredths when classifying a threshold crossing.
    rows = _read("bulgaria_hicp.csv")
    points = [(row["month"], int(row["index"].replace(".", ""))) for row in rows]
    months = [f"{i // 12:04d}-{i % 12 + 1:02d}" for i in range(2010 * 12 + 11, 2026 * 12)]
    if [m for m, _ in points] != months or any(v <= 0 for _, v in points):
        raise ValueError("Incomplete, unordered or invalid index history.")
    return points


def _check(points):
    """Cross-check a separate publication. Keep the discrepant comparison visible."""
    discrepancies = []
    checks = _read("nsi_hicp_2025.csv")
    if [r["month"] for r in checks] != [m for m, _ in points[-12:]]:
        raise ValueError("NSI check requires all twelve months of 2025.")
    for i, row in enumerate(checks, len(points) - 12):
        for lag, field in [(1, "monthly_percent"), (12, "annual_percent")]:
            prev, current = points[i-lag][1], points[i][1]
            pct = (Decimal((current - prev) * 100) / prev).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
            published = Decimal(row[field])
            if pct != published:
                discrepancies.append(dict(month=row["month"], measure=field, derived=float(pct),
                                          published=float(published)))
    return dict(source=CHECK, compared=24, matched=24 - len(discrepancies), differences=discrepancies)


def _rate(events):
    # Beta(1,1) smoothing is identical for all candidate and reference rates.
    return (sum(events) + 1) / (len(events) + 2)


def _replay(points):
    changes = []
    for (_, previous), (month, current) in zip(points, points[1:]):
        changes.append((month, int((current - previous) * 200 >= previous),
                        100 * (current - previous) / previous))
    for i in range(60, len(changes)):
        month, observed, pct = changes[i]
        # At the start of month t, t-1 data may be unpublished. Withhold it.
        known = changes[:i-1]
        outcomes = [y for _, y, _ in known]
        seasonal = [y for date, y, _ in known if date[-2:] == month[-2:]]
        # Diagnosis occurs after release, distinct from a forward prediction.
        evidence = anomaly([v for _, _, v in changes[i-36:i]], pct)
        # Keep the target fixed. Admit one more eligible month into a twelve-month window.
        incoming, outgoing = known[-1], known[-13]
        reason = ('The incoming and outgoing months both reached the threshold.' if incoming[1] else
                  'Both incoming and outgoing months were below the threshold.') if incoming[1]==outgoing[1] else (
                  'A threshold event replaced a non-event.' if incoming[1] else 'A non-event replaced a threshold event.')
        revision = dict(previous_cutoff=known[-2][0], dropped=outgoing[0], admitted=incoming[0],
                        before=_rate(outcomes[-13:-1]), after=_rate(outcomes[-12:]), reason=reason)
        yield dict(month=month, trained_through=known[-1][0], outcome=observed, revision=revision,
                   model=_rate(seasonal), baseline=_rate(outcomes), recent=_rate(outcomes[-12:]),
                   change_pct=round(pct, 6), diagnostic=evidence)


def _metrics(rows):
    scores = {key: score((r[key], r["outcome"]) for r in rows) for key in ("model", "baseline", "recent")}
    error = {key: math.fsum((r[key] - r["outcome"])**2 for r in rows) for key in scores}
    skill = 1 - error["model"] / error["baseline"] if error["baseline"] else None
    return dict(scores, skill=round(skill, 6) if skill is not None else None)


def benchmark(*, detail=False):
    """Walk forward on a fixed historical snapshot, without writing to the live register."""
    points = _series()
    rows = list(_replay(points))
    by_year = defaultdict(list)
    for row in rows:
        by_year[row["month"][:4]].append(row)
    yearly, sensitivity = [], []
    for year, window in sorted(by_year.items()):
        metrics = _metrics(window)
        yearly.append(dict(year=year, events=metrics["model"]["events"], skill=metrics["skill"],
                           **{k: metrics[k]["mean_brier"] for k in ("model", "baseline", "recent")}))
        # Remove each year's losses in turn. Keep all earlier training inputs unchanged.
        reduced = _metrics([r for r in rows if r["month"][:4] != year])
        sensitivity.append(dict(omitted=year, eligible=reduced["model"]["eligible"],
                                **{k: reduced[k]["mean_brier"] for k in ("model", "baseline", "recent")}))
    alerts = [r["month"] for r in rows if r["diagnostic"]["flagged"]]
    result = dict(_metrics(rows), first=rows[0]["month"], last=rows[-1]["month"],
                  name="Bulgaria HICP · Retrospective replay", source=SOURCE,
                  vintage="2026-07-17", observations=len(points), cross_check=_check(points),
                  question="Will Bulgaria's all-items HICP rise by at least 0.5% month on month?",
                  method="Same-month frequencies against expanding and trailing 12-month rates. One-month data gap.",
                  annual=yearly, leave_one_year_out=sensitivity, alerts=len(alerts), review_months=alerts,
                  limitations="Revised data and dependent observations. Retrospective replay only. "
                              "Review flags describe released data. No prospective performance claim.")
    if detail:
        result.update(rows=rows, sha256=DIGESTS.copy())
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detail", action="store_true", help="Include each target, cut-off and review diagnostic.")
    print(json.dumps(benchmark(detail=parser.parse_args().detail), ensure_ascii=False, allow_nan=False, indent=2))
