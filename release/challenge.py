"""Private, local hypothesis comparisons. The caller owns access checks and transaction."""
import heapq
import json
import re
import unicodedata

import analytics
import lab


LIMIT = 20
CUES = re.compile(
    r"\b(?:no|not|never|unless|however|without|incomplete|revers\w*|disput\w*|delay\w*|"
    r"cancel\w*|fail\w*|suspend\w*|denied|despite|rather|except\w*|rejected|"
    r"\u043d\u0435|\u043d\u044f\u043c\u0430|\u043e\u0442\u043a\u0430\u0437\w*|\u0437\u0430\u0431\u0430\u0432\w*|\u043e\u0431\u0430\u0447\u0435|nu|fără|însă|amân\w*)\b", re.I)
NOTICE = ("Search covers stored passages and released evidence records. Wording and prior "
          "challenges prioritise leads. Check each original, date and source independence. "
          "Paraphrases and translations can be missed. No match cannot confirm a hypothesis.")


def _normal(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _words(text):
    return {w for w in re.findall(r"[^\W_]{2,}", _normal(text))
            if w not in {"of", "an", "the", "in", "to", "at", "on", "and", "or", "is", "by", "for"}}


def _records(db):
    for source, passage, locator, body, raw, challenged in db.execute("""
        SELECT s.id,p.id,p.locator,p.text,s.meta,EXISTS(
            SELECT 1 FROM lab_link l WHERE l.source=s.id AND l.passage=p.id AND l.stance='challenges')
        FROM lab_passage p JOIN lab_source s ON s.id=p.source ORDER BY s.id,p.start"""):
        meta = json.loads(raw)
        yield dict(kind="Passage", source=source, passage=passage, title=meta["title"],
                   locator=meta["scope"] + " · " + locator, text=body,
                   date=meta["date"], url=meta["url"]), challenged, " ".join(meta.get("topics", []))
    for k, raw, excerpt, selected in db.execute("""
        SELECT e.id,e.data,r.body,f.source FROM an_objects e
        LEFT JOIN an_raw r ON r.id=e.id
        LEFT JOIN lab_referral f ON f.proposal=(
            SELECT a.id FROM an_objects a JOIN an_edges x ON x.src=a.id
            WHERE x.dst=e.id AND a.kind='Proposal' AND json_extract(a.data,'$.details.Evidence')=e.id
            ORDER BY a.id LIMIT 1)
        WHERE e.kind='Evidence' AND e.released=1 ORDER BY e.id"""):
        e = json.loads(raw)
        d = e["details"]
        locator = ("Original extract" if excerpt else "Register summary") + " · " + d.get("Locator", k)
        yield dict(kind="Approved evidence", source=k, passage="", title=e["title"],
                   locator=locator, text=excerpt or e["summary"], date=d.get("Publication date", ""),
                   url=e["url"], related_source=selected), e["status"] == "Disputed", e["summary"]


def search(db, query):
    """Rank by prior counter-use, textual cues and topic overlap, without calling an LLM."""
    term = query.get("term")
    if not isinstance(term, str) or not 2 <= len(term.strip()) <= 180 or not (wanted := _words(term)):
        raise ValueError("Provide a search term of 2–180 characters with a meaningful word or number.")
    exclude = {x for x in (query.get("source1"), query.get("source2")) if isinstance(x, str) and x}
    scanned = matched = 0

    def candidates():
        nonlocal scanned, matched
        for item, challenged, tags in _records(db):
            related = item.pop("related_source", None)
            if item["source"] in exclude or related in exclude:
                continue
            scanned += 1
            body = item["text"]
            words = _words(body)
            shared = wanted & (words | _words(item["title"] + " " + tags))
            if not shared:
                continue
            matched += 1
            cue = bool(CUES.search(body))
            reasons = []
            if challenged:
                reasons.append("Prior challenge or dispute")
            if cue:
                reasons.append("Possible exception or contrary wording")
            reasons.append(("Text match" if shared & words else "Metadata or summary match only")
                           + " · " + ", ".join(sorted(shared)[:6]))
            item["reason"] = ". ".join(reasons)
            # Original source text stays in its own language. Preview excerpts are never citations.
            if len(body) > 500:
                start = max(0, min((_normal(body).find(w) for w in shared & words), default=0) - 140)
                start = min(start, len(body) - 500)
                item["text"] = ("…" if start else "") + body[start:start+500] + ("…" if start+500 < len(body) else "")
            yield (int(challenged), int(cue), len(shared & words), len(shared), item["date"]), item

    hits = [item for _, item in heapq.nlargest(LIMIT, candidates(), key=lambda pair: pair[0])]
    return dict(hits=hits, scanned=scanned, matched=matched, limit=LIMIT, notice=NOTICE)


def _field(data, key, minimum=10, maximum=1200):
    value = data.get(key)
    if (not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum
            or not analytics._english(value) or not re.search("[A-Za-z]", value)):
        raise ValueError(f"Provide {key.replace('_',' ')} in English ({minimum}–{maximum} characters).")
    return value.strip()


def create(db, user, data):
    """Append two linked staff hypotheses or return an existing identical comparison."""
    if user["role"] not in analytics.ROLES or not user["email"]:
        raise PermissionError()
    topic = _field(data, "topic", 3, 140)
    selected, verified = [], {}
    for i in ("1", "2"):
        source, passage = data.get("source"+i), data.get("passage"+i)
        if not all(isinstance(k, str) and 1 <= len(k) <= 120 for k in (source, passage)):
            raise ValueError("Select two identifiable source passages.")
        if source not in verified:
            verified[source] = lab.verify_source(db, source)["passages"]
        hits = [p for p in verified[source] if p["id"] == passage]
        if len(hits) != 1:
            raise ValueError("The chosen passage does not belong to this source.")
        selected.append(dict(file=source, passage=passage, quote=hits[0]["text"]))
    if _normal(selected[0]["quote"]) == _normal(selected[1]["quote"]):
        raise ValueError("Choose passages with distinct content. Repetition adds no new evidence.")
    pair = []
    for side in ("a", "b"):
        item = dict(kind="hypothesis", title=_field(data, "title_"+side, 3, 140),
                    statement=_field(data, "statement_"+side), test=_field(data, "test_"+side),
                    topics=[topic], citations=[], author=user["email"], status="Staff draft")
        for i, passage in enumerate(selected, 1):
            suffix = side+str(i)
            stance = data.get("stance_"+suffix)
            if stance not in ("supports", "challenges"):
                raise ValueError("Assign each passage to supports or challenges for each hypothesis.")
            item["citations"].append(dict(passage, stance=stance, reason=_field(data, "reason_"+suffix)))
        if all(e["stance"] != "challenges" for e in item["citations"]):
            raise ValueError("Identify a genuine challenge to each explanation before saving.")
        pair.append(item)
    if any(_normal(pair[0][field]) == _normal(pair[1][field]) for field in ("title", "statement")):
        raise ValueError("Write two distinct explanations with distinct titles.")
    if all(a["stance"] == b["stance"] for a,b in zip(pair[0]["citations"], pair[1]["citations"])):
        raise ValueError("Choose at least one passage that distinguishes the explanations.")
    prefix = "ACH-" + lab.digest(pair)[:24].upper()
    names = [prefix+"-A", prefix+"-B"]
    ids = ["CASE-"+name for name in names]
    existing = db.execute("SELECT COUNT(*) FROM lab_node WHERE id IN (?,?)", ids).fetchone()[0]
    if existing == 2:
        return dict(ids=ids, message="This comparison is already recorded.")
    if existing:
        raise ValueError("The existing comparison is incomplete. Check the ledger.")
    found = search(db, dict(term=topic, source1=selected[0]["file"], source2=selected[1]["file"]))
    leads = found.pop("hits")
    found["leads"] = [{k: row[k] for k in ("kind","source","passage","reason","date")} for row in leads]
    found["term"] = topic
    # Keep both inserts in the enclosing transaction even if there is no earlier write.
    if not db.in_transaction:
        db.execute("BEGIN")
    db.execute("SAVEPOINT ach_pair")
    try:
        for i, item in enumerate(pair):
            item.update(id=names[i], alternative=names[1-i], contrary_search=found)
            lab.attach(db, item, {k: k for k in verified})
    except Exception:
        db.execute("ROLLBACK TO ach_pair")
        raise
    finally:
        db.execute("RELEASE ach_pair")
    return dict(ids=ids, message=f"Two staff hypotheses saved. Review {len(leads)} additional search leads. "
                                 "No forecast or approved assessment changed.")


def opportunities(db):
    """Evidence-gated prompts to test a possible intervention, never an automatic assessment."""
    prompts = {
        "Delayed": "Identify a dated recovery milestone with the responsible institution.",
        "Not implemented": "Test whether a specific missing measure could be delivered with a partner.",
        "Partially implemented": "Identify one unmet deliverable and test a narrowly targeted contribution.",
        "Reversed": "Check the authority and conditions needed to reinstate the measure.",
    }
    out = []
    for key, raw in db.execute("SELECT id,data FROM an_objects WHERE kind='Commitment' ORDER BY id"):
        record = json.loads(raw)
        details = record["details"]
        gap = details.get("Implementation gap")
        if record["status"] not in prompts or not isinstance(gap, str) or not gap.strip():
            continue
        evidence = [k for k, in db.execute("""
            SELECT DISTINCT e.id FROM an_edges a JOIN an_objects e ON e.id=a.dst
            WHERE a.src=? AND e.kind='Evidence' AND e.released=1
            AND e.status IN ('Reviewed','Used in assessment','Corroborated')
            AND length(trim(json_extract(e.data,'$.url')))>0
            AND length(trim(json_extract(e.data,'$.details.Locator')))>0 ORDER BY e.id""", (key,))]
        if evidence:
            out.append(dict(target=key, title=record["title"], status=record["status"],
                            reason="Recorded implementation gap · "+gap.strip(), evidence=evidence,
                            test=prompts[record["status"]]+" Verify against the stated criterion · "
                            +str(details.get("Implementation criteria") or "request a measurable milestone")))
    return out
