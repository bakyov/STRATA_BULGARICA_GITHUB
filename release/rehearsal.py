"""Generate two unsigned editions from the public, fixed historical replay."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile

import analytics
import editions
import lab


def _fresh():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    analytics.init(db, include_private=False)
    lab.init(db)
    return db


def _verified(db):
    """Match only the fixed case, linked passages and benchmark to an isolated replay."""
    with closing(_fresh()) as reference:
        run = lab.replay(reference)["run"]

        def selected(sql, params=()):
            expected = [tuple(row) for row in reference.execute(sql, params)]
            actual = [tuple(row) for row in db.execute(sql, params)]
            if not expected or actual != expected:
                raise ValueError("Missing or altered historical replay. Check the source ledger before preparing drafts.")
            return actual

        result = json.loads(selected("SELECT data FROM lab_run WHERE id=?", (run,))[0][0])
        if "HICP-" + lab.digest(result) != run:
            raise ValueError("Forecast replay digest mismatch.")
        sources = {}
        for (key,) in reference.execute("SELECT id FROM lab_source ORDER BY id"):
            sha, meta, name = selected("SELECT sha,meta,filename FROM lab_source WHERE id=?", (key,))[0]
            extraction = lab.verify_source(db, key)
            sources[key] = dict(json.loads(meta), key=key, sha=sha, name=name,
                                passages=len(extraction["passages"]))
        claims = {}
        links = {}
        for (key,) in reference.execute("SELECT id FROM lab_node ORDER BY id"):
            kind, raw = selected("SELECT kind,data FROM lab_node WHERE id=?", (key,))[0]
            item = json.loads(raw)
            edges = selected("""SELECT source,passage,stance,quote,reason FROM lab_link
                                WHERE node=? ORDER BY source,passage,stance,quote,reason""", (key,))
            if kind != item["kind"] or any(source not in sources for source, *_ in edges):
                raise ValueError("Unverified case link.")
            claims[item["id"]] = item
            links[item["id"]] = [dict(source=s, passage=p, stance=stance) for s,p,stance,_,_ in edges]
    return run, result, sources, claims, links


def _section(topic, title, references, *paragraphs, new=False):
    return {"topic": topic, "title": title, "paragraphs": list(paragraphs),
            "references": references, "break": new}


def _source(record, label):
    return dict(id=label, title=f"{record['issuer']} · {record['title']}. {record['scope']}",
                date=record["date"], url=record["url"])


def _decision(sources, items, links):
    selected = {edge["source"] for edges in links.values() for edge in edges}
    rows = sorted((sources[k] for k in selected), key=lambda s: (s["date"], s["name"]))
    codes = {s["key"]: f"D{i:02}" for i, s in enumerate(rows, 1)}

    def refs(*names):
        return sorted({codes[e["source"]] for name in names for e in links[name]})

    def markers(references):
        return "  " + " ".join(f"[{k}]" for k in references)

    def statement(name):
        return items[name]["statement"] + markers(refs(name))

    law, road, land = (items[k] for k in ("LAW", "ROAD", "LAND"))
    check, pilot = items["REPLAY"], items["PILOT"]
    sections = [
        _section("Interpretation · Ruse to Giurgiu", "What did the driver stop for?", refs("MOVE", "DELAY"),
                 "> " + statement("MOVE"), statement("DELAY")),
        _section("Fact and legal assessment", "The scope of the decision", refs("DATES", "ACT", "LAW"),
                 statement("DATES"), statement("ACT"), statement("LAW"), law["limit"]),
        _section("Retrospective test", check["title"], refs("QUESTION", "REPLAY"),
                 statement("QUESTION"), check["resolution"] +
                 markers(sorted(set(refs("REPLAY")) - set(refs("QUESTION"))))),
        _section("Implementation", "Two deadlines, two different tests", refs("PLEDGE", "ROAD", "LAND"),
                 {"table": [["Milestone", "Due", "Observed", "Finding"],
                            ["Both lanes", "Christmas " + road["due"][:4], road["observed"], road["status"]],
                            ["Checks lifted", land["due"], land["observed"], land["status"]]]},
                 statement("ROAD"), statement("LAND"), new=True),
        _section("December 2024 · reconstructed warning", "Could the journey still take longer?",
                 refs("ACCESS", "CAPACITY", "PAYMENT"),
                 "> " + statement("ACCESS"), "## Lane availability", statement("CAPACITY"),
                 "## Payment handling", statement("PAYMENT"), items["PAYMENT"]["test"]),
        _section("Competing hypotheses", "What explains the January queues?", refs("WORKS", "CHECKS", "LAW"),
                 "## Hypothesis A · " + items["WORKS"]["title"], statement("WORKS"), items["WORKS"]["test"],
                 "## Hypothesis B · " + items["CHECKS"]["title"], statement("CHECKS"), items["CHECKS"]["test"],
                 "> " + law["test"], new=True),
        _section("Opportunity · proposed measurement", pilot["title"], refs("PILOT"), statement("PILOT"),
                 pilot["measure"], pilot["test"]),
        _section("Falsification tests", "What would reopen the assessment?", refs("MOVE","LAND","ROAD","DELAY"),
                 {"table": [["Finding", "Evidence to seek"],
                            ["Lane access", road["test"]], ["Land checks", land["test"]],
                            ["Cause of delay", items["MOVE"]["test"]], ["Travel risk", items["DELAY"]["test"]]]},
                 new=True),
    ]
    return dict(product="Sofia Decision Review", title="A queue on the Ruse–Giurgiu bridge",
                period="Schengen  /  Historical case", cutoff=rows[-1]["date"], version=1,
                sections=sections, sources=[_source(s, codes[s["key"]]) for s in rows],
                notes="Dates identify publication. These are selected extracts from the original-language record. "
                      "The regional statement distributed by BTA counts as one account. The Romanian police review "
                      "covers a wider area and a longer period. This historical assessment supplies no current travel advice.")


def _forecast(run, result, sources):
    values = result["model"]
    cross = result["cross_check"]
    index, check = [sources[result["inputs"][f]["source"]] for f in ("bulgaria_hicp.csv", "nsi_hicp_2025.csv")]
    losses = [("Same calendar month", "model"), ("All earlier months", "baseline"), ("Last twelve months", "recent")]
    stress = next(w for w in result["leave_one_year_out"] if w["omitted"] == "2022")
    shock = next(w for w in result["annual"] if w["year"] == "2022")
    event = next(w for w in cross["differences"] if w["month"] == "2025-09" and w["measure"] == "annual_percent")
    totals = result["reassessments"]
    bands = [["Estimate", "Months", "Mean forecast", "Observed"]]
    for b in values["calibration"]:
        bands.append([b["band"], str(b["count"]), f'{b["mean_probability"]:.1%}', f'{b["event_rate"]:.1%}'])
    sections = [
        _section("Retrospective forecast evaluation", "The result turns on 2022", ["H1"],
                 "> The trailing twelve-month rate had the lowest overall error. Remove 2022 from the scoring "
                 "sample and the seasonal approach takes the lead. The ranking is sensitive to one exceptional year.",
                 result["question"] + f' From {result["first"]} through {result["last"]}, the threshold was met '
                 f'in {values["events"]} of {values["eligible"]} months. All three methods faced the same targets.',
                 {"bars": [(name, result[k]["mean_brier"]) for name, k in losses],
                  "caption": "Mean Brier loss across all targets · lower is better"},
                 f'The seasonal method cut squared error by {result["skill"]:.2%} against the expanding baseline. '
                 f'In 2022, prices crossed the threshold in {shock["events"]} months. The seasonal method recorded '
                 f'a loss of {shock["model"]:.6f}, against {shock["recent"]:.6f} for the trailing rate.'),
        _section("Sensitivity", "How much weight should one year carry?", ["H1"],
                 f'Leaving 2022 out of the scoring sample reduces seasonal loss to {stress["model"]:.6f}, '
                 f'below the trailing loss of {stress["recent"]:.6f} on {stress["eligible"]} matched months. '
                 "This was the only reversal in ten annual omission checks. All training histories stayed intact.",
                 f'The post-release screen flagged {result["alerts"]} unusual monthly changes against the prior '
                 f'36 observations. Review months were {", ".join(result["review_months"])}. '
                 'Lead time is untested.',
                 f'The newest eligible month raised {totals["raised"]} trailing estimates and lowered {totals["lowered"]}. '
                 f'For {totals["retained"]}, it replaced a month in the same class. The estimate held steady.'),
        _section("Calibration", "Where the seasonal model fell short", ["H1"],
                 "Six of sixteen events in the lowest band occurred. The upper bands have small samples.",
                 {"table": bands},
                 f'The weighted absolute gap was {values["ece"]:.2%}. Inputs end two months before the target. '
                 "Each rate adds one event and two trials to the counts.", new=True),
        _section("Source comparison", "One discrepancy remains open", ["H1", "H2"],
                 f'Of {cross["compared"]} monthly and annual changes for 2025, {cross["matched"]} matched the '
                 f'published Bulgarian figures at one decimal place. The September annual rate reconstructed '
                 f'from index levels was {event["derived"]:.1f}%, against {event["published"]:.1f}% published. '
                 "Rounding and revisions remain possible explanations. Only monthly changes determine the event.",
                 result["limitations"]),
    ]
    return dict(product="Strategic Outlook", title="How seasonal is Bulgaria’s inflation?",
                period="Bulgaria  /  Historical HICP replay", cutoff=index["date"], version=1,
                sections=sections, sources=[_source(index, "H1"), _source(check, "H2")],
                notes=f'Run {run[:17]} · {result["observations"]} monthly all-items index readings, 2025 = 100. '
                      "The publications draw on the same statistical process. No live forecasts were scored.")


def prepare(db):
    """Return read-only, unsigned decision and forecast inputs for editions.html or editions.pdf."""
    run, result, sources, items, links = _verified(db)
    documents = _decision(sources, items, links), _forecast(run, result, sources)
    for document in documents:
        editions.check(document)
    return documents


def _receipt(db, paths):
    run, result, sources, items, links = _verified(db)
    counts = {table: db.execute("SELECT COUNT(*) FROM lab_" + table).fetchone()[0] for table in lab.TABLES}
    labels = {"H1": result["inputs"]["bulgaria_hicp.csv"]["source"],
              "H2": result["inputs"]["nsi_hicp_2025.csv"]["source"]}
    case = sorted((s for k,s in sources.items() if k not in labels.values()), key=lambda s: (s["date"], s["name"]))
    labels.update({f"D{i:02}": s["key"] for i,s in enumerate(case,1)})
    changes = []
    for key, item in sorted(items.items(), key=lambda pair: pair[1]["as_of"]):
        if not item.get("supersedes"):
            continue
        previous = item["supersedes"]
        added = {r["source"] for r in links[key]} - {r["source"] for r in links[previous]}
        impacts = [dict(row) for row in db.execute(
            "SELECT source,signal,reason FROM lab_impact WHERE target=? ORDER BY n", ("CASE-" + previous,))
            if row["source"] in added]
        changes.append(dict(prior=previous, successor=key, effective_evidence_date=item["as_of"],
                            earlier_statement=items[previous]["statement"], later_statement=item["statement"],
                            new_sources=sorted(added), automated_screen=impacts))
    return dict(schema="strata.rehearsal/1", generated=datetime.now(timezone.utc).isoformat(),
                status="Unsigned private drafts", published=False, paid_calls=0,
                counts=counts, verified_projections=len(sources), case_links=links,
                reference_codes=labels,
                historical_changes=changes,
                change_scope="Prewritten, dated case assessments selected as supporting extracts become available. "
                             "Automated screening suggests review only. No human review is implied.",
                evidence_scope="Reproducible extraction of bounded public excerpts and tables. No signature or approval.",
                source_manifest={k: {field: s[field] for field in ("name","url","date","sha","passages","scope")}
                                 for k, s in sources.items()},
                review_candidates=dict(db.execute("SELECT signal,count(*) FROM lab_impact GROUP BY signal")),
                claim_types=dict(Counter(i["kind"] for i in items.values())),
                opposing_uses=len(lab.opposition(db)), prospective_questions_scored=0,
                excluded_questions=[{"id": "CASE-QUESTION", "resolution": "CASE-REPLAY",
                                     "reason": items["REPLAY"]["resolution"]}],
                historical_run=run, historical_evaluation=result,
                files={p.name: dict(bytes=p.stat().st_size, sha256=lab.digest(p.read_bytes())) for p in paths})


def generate(destination=None):
    """Run on a new in-memory database and never overwrite an existing output directory."""
    public = [lab.HERE / "public", lab.HERE.parent / "site"]
    path = Path(destination if destination else tempfile.gettempdir()).resolve()
    if any(path.is_relative_to(folder.resolve()) for folder in public):
        raise ValueError("A private destination outside the public site is required.")
    with closing(_fresh()) as db, db:
        lab.replay(db)
        documents = prepare(db)
        if destination:
            path.mkdir(mode=0o700, exist_ok=False)
        else:
            path = Path(tempfile.mkdtemp(prefix="strata-rehearsal-", dir=path))
        files = []
        for draft, stem in zip(documents, ("Danube-Decision-Review", "Bulgaria-Forecast-Assessment")):
            files.extend(editions.render(draft, path, stem))
        with (path / "receipt.json").open("x", encoding="utf-8") as file:
            json.dump(_receipt(db, files), file, ensure_ascii=False, indent=2, allow_nan=False)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", help="A new private folder, defaulting to a temporary directory.")
    print(generate(parser.parse_args().destination))
