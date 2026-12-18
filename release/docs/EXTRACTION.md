# Evidence extraction and replay

Run this example in the release directory. It reads a saved source extract and prints its first local citation.

```python
from pathlib import Path
import passages

source = Path("casebook/decision.txt")
raw = source.read_bytes()
record = passages.extract(raw, source.name)
if not passages.verify(raw, source.name, record):
    raise ValueError("Re-extraction failed. Hold the source for review.")
part = record["passages"][0]
assert record["text"][part["start"]:part["end"]] == part["text"]
print(record["sha256"], part["id"], part["locator"])
```

The caller retains the original bytes, filename, origin, source language, access scope, publication date, acquisition time and external locator. Keep the saved rendition with the evidence record. A URL may later return a correction or a different language version. Give revised material its own record. A transcript, translation or quoted excerpt needs a separate link to its parent.

## Reading a citation

The SHA-256 digest covers the supplied bytes. Paragraphs, rows or other units are joined with two line feeds. Each passage contains a slice of this derived text. Offsets count Unicode code points from zero and exclude the end position. In JavaScript use `Array.from(text).slice(start, end).join("")` for equivalent indexing. A passage ID binds the extractor version, source digest, format, locator, offset and text. Renaming a file within the same format keeps the ID stable.

A local locator refers to the supplied rendition. For an excerpt, also cite its exact article, page or paragraph in the original. Check the surrounding text for definitions, exceptions, dates, amendments and contrary material. Retain the distinct meanings of a statement by a party, a verified fact and an analytical judgement.

| Input | Unit and locator | Scope of review |
| --- | --- | --- |
| UTF-8 TXT, TEXT or Markdown | Paragraph and first line | Retains internal line breaks, standardises line endings and skips blank paragraphs. Markdown remains plain text. |
| UTF-8 HTML or HTM | Text block and initial source line | Decodes entities and collapses whitespace. Skips scripts, styles, the head, templates, embedded content and common explicit hidden states. No JavaScript, layout or external CSS processing. Compare complex pages with a saved rendering. |
| DOCX | Main body paragraph number, including table paragraphs | Reads text runs, tabs and breaks. Omits deletions, moved originals and directly hidden runs. Check inherited styles, fields, comments, headers, footnotes, embedded objects, column structure and change history separately. Nested paragraphs require manual review. |
| UTF-8 JSON | Escaped JSON pointer for each non-blank scalar | Preserves numeric spelling and rejects duplicate keys. Consult the original for scalar types, empty containers and schema. |
| UTF-8 CSV | Logical row number, including the header | Uses standard comma and quote syntax. Keeps quoting and multiline fields. Verify headings, units and missing values manually. |
| PDF | Physical page and first line in converted text | Requires a local Poppler `pdftotext` executable on PATH. Records text in layout mode. Blank or image-only pages may be absent from mixed documents. An entirely empty extraction fails. Check page labels, tables, reading order, scans, annotations and signatures against the original. |

## Operating limits

The parser accepts up to 16 MiB of input and 2,000,000 characters in the text projection. Text inputs have the same decoded character limit. A result can contain up to 20,000 passages, each up to 2,400 characters. Long units split at a space where practical, with a one-based character locator. Adjacent slices retain their original separators. Some parsers impose additional field or nesting limits. The DOCX main part must fit 16 MiB uncompressed. The archive may contain at most 4,096 entries. The reader rejects document type definitions, encrypted main parts and unsupported compression. PDF conversion has a 20-second deadline and an output limit. A rejected input raises `ValueError`. Keep it for review and record the reason.

Use an isolated, resource-limited worker for unfamiliar documents. Keep converters patched, pin their versions for replay and limit access to temporary storage. The library treats the filename as a format hint and never opens it. No URL is fetched, no document code runs and no model is called. Treat all projected text as untrusted data and escape it when rendering.

`verify` repeats conversion against the original bytes and compares all fields. A failed replay can indicate altered data, changed parser behaviour or a missing converter. Investigate before replacing any projection. A successful replay establishes reproducibility only. Authenticity, completeness, corroboration, legal effect and the relevance of a quote require other checks.

Run `python -m unittest discover -s tests -p test_passages.py -v` in the release directory. The PDF conversion test skips when Poppler is absent.
