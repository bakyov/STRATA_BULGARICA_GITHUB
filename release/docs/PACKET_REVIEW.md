# Private packet review

**Scope at the 19 December 2026 audit.** A separate SQLite file preserves the original packet bytes, record order, branch names, full commit IDs, Git blob IDs and SHA-256 values. All entries carry the state **Unreviewed**. Staff can inspect them as leads and read complete analyses in their original languages. The public application does not include this database. The tool has no approval, merge, issue, release, upload or paid service operation.

| Scope | Packets | Document records | Claims | Complete analysis texts |
| --- | ---: | ---: | ---: | ---: |
| 3.0 checkpoint | 44 | 413 | 818 | 27 |
| Additional branch paths | 19 | 65 | 120 | 20 |
| Total | 63 | 478 | 938 | 47 |

The 1,463 rows cover the packet material found in the [branch inventory](INVENTORY.json). One additional version of an existing path matched a failed import. Its superseding version is in the checkpoint. The failed version remains traceable through the receipt and is excluded here.

## Review a finding

Start with the exact source-language record. Read the question or claim, the cited primary source at the locator, and the strongest contrary account. Distinguish the institution speaking from the entity being indexed. A matching source identifier establishes a link. It gives no assurance that the body was read, remains accessible or supports the proposition.

- **Duplicate** marks case-folded, whitespace-normalised, Unicode-normalised claim wording. Thirteen groups contain 44 rows, often because a statement was indexed for several countries. Keep every attribution and avoid counting these rows as independent support.
- **Context** identifies different claims using the same address or item and normalised locator. Nine rows require a comparison of their complete passages.
- **Attribution** marks the same wording with differing source, actor, date or legal-status information. It also marks different actors sharing a source locator with different wording. Two rows triggered this review. A shared section may legitimately quote several officials. No contradiction is established automatically.
- **Unresolved** marks missing identity links. Of 1,179 claim and analysis reference uses, 964 matched both the SQLite catalogue and a packet document, 60 matched only the catalogue, and 155 matched only packet metadata. None lacked both. The 155 have no corresponding item in the baseline catalogue. The checks do not establish full-text access.

The flag counts overlap. A row outside these groups can still contain an error, a paraphrase or a translation of another finding. Interpretations and source reliability require separate examination. Take a verified original into the evidence workflow before using its contents for a judgement.

## Local use

Keep the file at `protected/staging/packets.sqlite3` in the private owner distribution. Use a protected storage volume and retain its backup with the rest of the private archive. Never copy it to the static site or commit it to Git. From the release directory run these commands to validate and search an existing file.

```sh
python3 packet_review.py verify protected/staging/packets.sqlite3
python3 packet_review.py search protected/staging/packets.sqlite3 --scope branch --kind analysis
python3 packet_review.py search protected/staging/packets.sqlite3 --flag attribution
python3 packet_review.py search protected/staging/packets.sqlite3 --term "G20" --offset 0
python3 packet_review.py search protected/staging/packets.sqlite3 --record 1
python3 -m unittest discover -s tests -p test_packet_review.py -v
```

Search uses literal text in original fields, identifiers, packet names and branches. The 20-row pages favour analyses. A selected record shows its complete text and original JSON values, reference metadata, links to staged document rows and comparable claims. Record numbers apply only to this snapshot. Use the commit, path, ordinal and digest for a durable citation.

## Rebuild on an offline machine

Use the exact base checkout described in [the inventory](INVENTORY.md). The input SQLite checkpoint must be stopped and free of journal sidecars. Use a new destination. A local Git clone must already contain the pinned objects, including the 19 candidate packets. The command reads the recorded commit and path without checking out a branch. Network protocols and lazy fetching are disabled.

```sh
python3 packet_review.py build protected/staging/packets.sqlite3 --root /private/base --repo /private/clone
```

Alternatively put each additional raw JSON file in a local directory with its 40-character Git blob identifier followed by `.json`. Keep the original line endings and encoding. The remaining 44 files come from the base checkout.

```sh
python3 packet_review.py build protected/staging/packets.sqlite3 --root /private/base --directory /private/candidates
```

The build verifies a pinned digest over each scope, branch, revision, path and source digest, and checks the source SQLite file before and after the read. The staged receipt also binds all projected rows, references, relationships and counts. Each search opens an immutable read-only connection and verifies the receipt, original bytes and database integrity. A mismatch stops the operation. For a future revision, retain this snapshot, audit the replacement origins and review new pins under version control. The historical ledger and the live editorial database remain independent.
