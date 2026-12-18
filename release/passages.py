"""Offline, deterministic source-text projection. Keep raw bytes separately."""
import csv
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
from xml.parsers import expat
import zipfile
import zlib

VERSION = 'passages/1'
MAX_BYTES = 16 * 1024 * 1024
MAX_CHARS = 2_000_000
MAX_PASSAGES = 20_000
MAX_SLICE = 2_400
MAX_DEPTH = 128
EXTENSIONS = {'txt': 'txt', 'text': 'txt', 'md': 'txt', 'html': 'html', 'htm': 'html',
              'docx': 'docx', 'json': 'json', 'csv': 'csv', 'pdf': 'pdf'}


def _check(text):
    if len(text) > MAX_CHARS or re.search(r'[\x00-\x08\x0b\x0e-\x1f\ud800-\udfff]', text):
        raise ValueError('Text exceeds the limit or contains invalid characters.')
    return text


def _paragraphs(text, prefix=''):
    # Keep line breaks within a paragraph, including indented clauses and tables.
    first, lines = 0, []
    for line, value in enumerate(io.StringIO(text, newline=None), 1):
        if value.strip():
            if not lines:
                first = line
            lines.append(value.rstrip('\n'))
        elif lines:
            yield f'{prefix}line {first}', '\n'.join(lines)
            lines = []
    if lines:
        yield f'{prefix}line {first}', '\n'.join(lines)


class _HTML(HTMLParser):
    blocks = set('address article aside blockquote br div dl dt dd figcaption footer h1 h2 h3 h4 h5 h6 header hr li main p pre section tr'.split())
    skip = set('head script style template noscript svg iframe object'.split())
    void = set('area base br col embed hr img input link meta param source track wbr'.split())

    def __init__(self):
        super().__init__()
        self.hidden = []
        self.buffer = []
        self.rows = []
        self.line = 0

    def flush(self):
        if self.buffer:
            text = ' '.join(''.join(self.buffer).split())
            self.buffer.clear()
            if text:
                if len(self.rows) >= MAX_PASSAGES:
                    raise ValueError('Too many HTML blocks.')
                self.rows.append((f'HTML block {len(self.rows)+1}, line {self.line}', text))

    def handle_starttag(self, tag, attrs):
        if tag == 'body' and self.hidden == ['head']:
            self.hidden.clear()  # An HTML head end tag may be omitted.
        values = dict(attrs)
        hidden = (tag in self.skip or 'hidden' in values or
                  str(values.get('aria-hidden')).lower() == 'true' or
                  re.search(r'\b(display\s*:\s*none|visibility\s*:\s*hidden)\b',
                            values.get('style') or '', re.I))
        if self.hidden or hidden:
            if tag not in self.void:
                if len(self.hidden) >= MAX_DEPTH:
                    raise ValueError('HTML nesting exceeds the limit.')
                self.hidden.append(tag)
        elif tag in self.blocks:
            self.flush()
        elif tag in ('td', 'th'):
            self.handle_data(' ')

    def handle_endtag(self, tag):
        if self.hidden:
            if tag in self.hidden:
                while self.hidden.pop() != tag:
                    pass
        elif tag in self.blocks:
            self.flush()

    def handle_data(self, data):
        if not self.hidden:
            if not self.buffer:
                if not data.strip():
                    return
                self.line = self.getpos()[0] + data[:len(data) - len(data.lstrip())].count('\n')
            self.buffer.append(data)

    def parse(self, text):
        self.feed(text)
        self.close()
        self.flush()
        return self.rows


def _docx(raw):
    # Parse only the main document. No extraction to disk or external relationships.
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if len(archive.infolist()) > 4096 or archive.namelist().count('word/document.xml') != 1:
            raise ValueError('Invalid DOCX main part or excessive file count.')
        part = archive.getinfo('word/document.xml')
        if (part.file_size > MAX_BYTES or part.flag_bits & 0x61 or
                part.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
            raise ValueError('DOCX main part too large, encrypted or unsupported.')
        xml = archive.read(part)
    parser = expat.ParserCreate(namespace_separator='|')
    word = {'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
            'http://purl.oclc.org/ooxml/wordprocessingml/main'}
    stack, rows, buffer = [], [], []
    number = 0
    hidden = False

    def reject(*_):
        raise ValueError('DOCX document type definitions are forbidden.')

    def start(name, attrs):
        nonlocal number, hidden
        if len(stack) >= MAX_DEPTH:
            raise ValueError('DOCX nesting exceeds the limit.')
        uri, _, local = name.rpartition('|')
        tag = local if uri in word else ''
        if not stack and tag != 'document':
            raise ValueError('Expected a WordprocessingML main document.')
        stack.append(tag)
        if 'body' not in stack or 'del' in stack or 'moveFrom' in stack:
            return
        if stack[-3:] == ['r', 'rPr', 'vanish']:
            hidden = attrs.get(uri + '|val', 'true').lower() not in ('0', 'false', 'off')
        if hidden:
            return
        if tag == 'p':
            if stack.count('p') > 1:
                raise ValueError('Nested DOCX paragraphs require manual review.')
            number += 1
        elif 'p' in stack and tag in ('tab', 'br', 'cr'):
            buffer.append('\t' if tag == 'tab' else '\n')

    def data(text):
        if (stack and stack[-1] == 't' and 'body' in stack and 'p' in stack
                and 'del' not in stack and 'moveFrom' not in stack and not hidden):
            buffer.append(text)

    def end(name):
        nonlocal hidden
        tag = stack.pop()
        if tag == 'r':
            hidden = False
        if tag == 'p' and 'del' not in stack and 'moveFrom' not in stack and buffer:
            if len(rows) >= MAX_PASSAGES:
                raise ValueError('Too many DOCX paragraphs.')
            rows.append((f'DOCX body paragraph {number}', ''.join(buffer)))
            buffer.clear()

    parser.StartDoctypeDeclHandler = reject
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = data
    parser.Parse(xml, True)
    return rows


def _pdf(raw):
    if not raw.startswith(b'%PDF-'):
        raise ValueError('Invalid PDF header.')
    tool = shutil.which('pdftotext')
    if not tool:
        raise ValueError('Install Poppler pdftotext locally to extract PDF text.')
    # The source name never enters a shell, the filesystem or the converter arguments.
    with tempfile.TemporaryFile() as source:
        source.write(raw)
        source.seek(0)
        with subprocess.Popen([tool, '-layout', '-enc', 'UTF-8', '-eol', 'unix', '-', '-'],
                              stdin=source, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            deadline = threading.Timer(20, proc.kill)
            deadline.start()
            try:
                output = proc.stdout.read(MAX_CHARS * 4 + 1)
                if len(output) > MAX_CHARS * 4:
                    proc.kill()
                    raise ValueError('PDF text exceeds the limit.')
                if proc.wait():
                    raise ValueError('PDF conversion failed or timed out.')
            finally:
                deadline.cancel()
    text = _check(output.decode('utf-8'))
    for i, page in enumerate(re.finditer(r'[^\f]*(?:\f|$)', text), 1):
        yield from _paragraphs(page.group().rstrip('\f'), f'PDF page {i}, ')


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError('Repeated JSON keys are ambiguous.')
    return result


def _invalid_number(_):
    raise ValueError('Invalid JSON number.')


def _json(value, pointer='', depth=0):
    if depth > MAX_DEPTH or len(pointer) > 1024:
        raise ValueError('JSON nesting or path exceeds the limit.')
    if isinstance(value, (dict, list)):
        children = value.items() if isinstance(value, dict) else enumerate(value)
        for key, child in children:
            token = _check(str(key)).replace('~', '~0').replace('/', '~1')
            yield from _json(child, pointer + '/' + token, depth+1)
    else:
        text = value if isinstance(value, str) else json.dumps(value)
        yield 'JSON pointer ' + json.dumps(pointer, ensure_ascii=False), _check(text)


def _rows(raw, fmt):
    if fmt == 'docx':
        return _docx(raw)
    if fmt == 'pdf':
        return _pdf(raw)
    text = _check(raw.decode('utf-8-sig'))
    if fmt == 'html':
        return _HTML().parse(text)
    if fmt == 'json':
        return _json(json.loads(text, object_pairs_hook=_unique, parse_float=str, parse_int=str,
                                parse_constant=_invalid_number))
    if fmt == 'csv':
        return _csv(text)
    return _paragraphs(text)


def _csv(text):
    stream = io.StringIO(text, newline='')
    start = 0
    for i, fields in enumerate(csv.reader(stream, strict=True), 1):
        end = stream.tell()
        if fields:
            yield f'CSV row {i}', text[start:end].rstrip('\r\n')
        start = end


def _fragments(value):
    first = 0
    while first < len(value):
        end = min(first + MAX_SLICE, len(value))
        if end < len(value):
            # Preserve the separator in the slice for lossless reconstruction.
            boundary = value.rfind(' ', first + MAX_SLICE // 2, end)
            if boundary >= 0:
                end = boundary + 1
        yield first, value[first:end]
        first = end


def extract(raw: bytes, filename: str) -> dict:
    """Return a version-bound text projection and addressable, non-overlapping slices."""
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError('Require non-empty original bytes up to 16 MiB.')
    if not isinstance(filename, str) or '\x00' in filename or not (fmt := EXTENSIONS.get(Path(filename).suffix[1:].lower())):
        raise ValueError('Use TXT, MD, HTML, JSON, CSV, DOCX or PDF.')
    digest = hashlib.sha256(raw).hexdigest()
    passages, parts = [], []
    length = 0
    try:
        for location, value in _rows(raw, fmt):
            if not value.strip():
                continue
            start = length + (2 if parts else 0)
            length = start + len(value)
            if length > MAX_CHARS:
                raise ValueError('Extracted text exceeds the limit.')
            parts.append(value)
            for offset, fragment in _fragments(value):
                if len(passages) >= MAX_PASSAGES:
                    raise ValueError('Too many passages.')
                loc = location + (f', character {offset+1}' if len(value) > MAX_SLICE else '')
                key = json.dumps([VERSION, digest, fmt, loc, start+offset, fragment], ensure_ascii=False)
                identifier = 'P-' + hashlib.sha256(key.encode()).hexdigest()
                passages.append(dict(id=identifier, locator=loc, text=fragment, start=start+offset,
                                     end=start+offset+len(fragment)))
    except (OSError, UnicodeError, expat.ExpatError, zipfile.BadZipFile, zlib.error, csv.Error,
            RecursionError, AssertionError, LookupError, json.JSONDecodeError) as exc:
        raise ValueError('Cannot extract this document. Check format, encoding and integrity.') from exc
    if not passages:
        raise ValueError('No readable text. Inspect the original or supply a separate OCR transcript.')
    return dict(sha256=digest, format=fmt, text='\n\n'.join(parts), passages=passages)


def verify(raw: bytes, filename: str, result: dict) -> bool:
    """Replay extraction and require exact structure, types and values. No factual judgement."""
    try:
        expected = extract(raw, filename)
        return (expected == result and json.dumps(expected, sort_keys=True) ==
                json.dumps(result, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError, RecursionError):
        return False
