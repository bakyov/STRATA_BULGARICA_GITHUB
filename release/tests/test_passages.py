"""Public extraction contract and error paths with controlled inputs."""
import copy
from hashlib import sha256
import io
import json
import shutil
import unittest
from unittest.mock import patch
import zipfile

import passages


def docx(body, extra=''):
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('word/document.xml', extra + '''<w:document
            xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:body>''' + body + '</w:body></w:document>')
        z.writestr('word/header1.xml', 'Outside the scope')
    return raw.getvalue()


class PassageTest(unittest.TestCase):
    def checked(self, raw, filename):
        result = passages.extract(raw, filename)
        self.assertEqual(result['sha256'], sha256(raw).hexdigest())
        self.assertTrue(passages.verify(raw, filename, json.loads(json.dumps(result))))
        self.assertEqual(result, passages.extract(raw, 'another.' + filename.split('.')[-1]))
        self.assertEqual(len(result['passages']), len({p['id'] for p in result['passages']}))
        end = 0
        for p in result['passages']:
            self.assertGreaterEqual(p['start'], end)
            self.assertEqual(p['text'], result['text'][p['start']:p['end']])
            self.assertLessEqual(len(p['text']), passages.MAX_SLICE)
            self.assertTrue(p['locator'])
            end = p['end']
        self.assertEqual(end, len(result['text']))
        return result

    def test_text_source_language_and_duplicate_paragraphs(self):
        raw = '\ufeff\u0410\u043a\u0442\r\n\U0001f4d6\r\n\r\n\u0410\u043a\u0442\r\n\U0001f4d6'.encode()
        out = self.checked(raw, 'record.TXT')
        self.assertEqual(out['text'], raw.decode('utf-8-sig').replace('\r\n', '\n'))
        self.assertEqual([p['locator'] for p in out['passages']], ['line 1', 'line 4'])
        self.assertEqual(out['passages'][0]['end'], 5)
        self.assertFalse(passages.verify(raw + b'\n', 'record.txt', out))

    def test_long_lines_not_truncated(self):
        raw = ('abc ' * 1500 + 'X' * 4803).encode()
        out = self.checked(raw, 'instrument.md')
        self.assertEqual(''.join(p['text'] for p in out['passages']), raw.decode())
        self.assertIn('character 1', out['passages'][0]['locator'])

    def test_verifier_rejects_modified_metadata_offsets_text_and_types(self):
        raw = b'First\n\nSecond'
        base = self.checked(raw, 'd.txt')
        for field in base['passages'][0]:
            out = copy.deepcopy(base)
            out['passages'][0][field] = False if field == 'start' else 'changed'
            self.assertFalse(passages.verify(raw, 'd.txt', out))
        self.assertFalse(passages.verify(raw, 'd.txt', dict(base, extra=True)))
        self.assertFalse(passages.verify(raw, 'd.html', base))
        self.assertFalse(passages.verify(b'', 'd.txt', base))

    def test_html_visible_blocks_only(self):
        out = self.checked(b'''<html><head><title>Title</title></head><body>
            <p>A <b>visible</b> &amp; readable clause.</p>
            <script>ignore()</script><style>body{}</style>
            <div hidden><p>Hidden</p></div><div style="display: none">Other</div>
            <template>Template</template><a aria-hidden="true">Hidden</a>
            <table><tr><th>One</th><th>Two</th></tr></table></body></html>''', 'd.htm')
        self.assertEqual(out['text'], 'A visible & readable clause.\n\nOne Two')
        self.assertIn('HTML block 1', out['passages'][0]['locator'])

    def test_html_locator_starts_at_content(self):
        raw = b'<html>\n   <body>\n     <span>One</span>\n<p>\n Two</p></body></html>'
        out = self.checked(raw, 'd.html')
        self.assertEqual([p['locator'] for p in out['passages']],
                         ['HTML block 1, line 3', 'HTML block 2, line 5'])
        self.assertEqual(self.checked(b'<head><title>X</title><body>Title', 'd.htm')['text'], 'Title')

    def test_json_paths_precision_and_null(self):
        out = self.checked(b'{"a/b~": ["X",2.30000000000000000001,false,null]}', 'd.json')
        self.assertEqual(out['text'], 'X\n\n2.30000000000000000001\n\nfalse\n\nnull')
        self.assertIn('/a~1b~0/1', out['passages'][1]['locator'])

    def test_csv_rows_keep_quoted_linebreaks_and_whitespace(self):
        raw = b'Name,Record\r\nOne,"quoted\r\nline"\r\nTwo,  amount\r\n'
        out = self.checked(raw, 'd.csv')
        self.assertEqual(out['passages'][1]['text'], 'One,"quoted\r\nline"')
        self.assertEqual(out['passages'][2]['locator'], 'CSV row 3')
        self.assertEqual(out['passages'][2]['text'], 'Two,  amount')

    def test_docx_body_runs_table_and_deletions(self):
        raw = docx('''<w:p><w:r><w:t>Article </w:t></w:r>
            <w:del><w:r><w:t>old</w:t></w:r></w:del><w:r><w:t>2</w:t></w:r></w:p>
            <w:tbl><w:tr><w:tc><w:p><w:r><w:t>A</w:t><w:tab/><w:t>B</w:t>
            <w:br/><w:t>C</w:t></w:r></w:p></w:tc></w:tr></w:tbl>''')
        out = self.checked(raw, 'd.docx')
        self.assertEqual(out['text'], 'Article 2\n\nA\tB\nC')
        self.assertIn('paragraph 2', out['passages'][1]['locator'])

    def test_docx_hidden_runs(self):
        raw = docx('''<w:p><w:r><w:rPr><w:vanish/></w:rPr><w:t>Hidden</w:t><w:br/></w:r>
            <w:r><w:t>Visible</w:t></w:r>
            <w:r><w:rPr><w:vanish w:val="false"/></w:rPr><w:t> text</w:t></w:r></w:p>''')
        self.assertEqual(self.checked(raw, 'd.docx')['text'], 'Visible text')

    @unittest.skipUnless(shutil.which('pdftotext'), 'Poppler is optional')
    def test_pdf_pages_and_empty_scans(self):
        from reportlab.pdfgen.canvas import Canvas
        raw = io.BytesIO()
        pdf = Canvas(raw)
        for label in ('First page', '', 'Third page'):
            if label:
                pdf.drawString(72, 680, label)
            pdf.showPage()
        pdf.save()
        out = self.checked(raw.getvalue(), 'source.pdf')
        self.assertEqual(out['text'].strip(), 'First page\n\nThird page')
        self.assertIn('page 3', out['passages'][1]['locator'])
        raw = io.BytesIO()
        pdf = Canvas(raw)
        pdf.showPage()
        pdf.save()
        with self.assertRaisesRegex(ValueError, 'No readable text'):
            passages.extract(raw.getvalue(), 'blank.pdf')

    def test_missing_pdf_converter(self):
        with patch.object(passages.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(ValueError, 'Poppler'):
                passages.extract(b'%PDF-1.6', 'd.pdf')

    def test_reject_ambiguous_malformed_or_unsupported_inputs(self):
        invalid = [
            (b'', 'txt'), (b'\xff', 'txt'), (b'\x00x', 'txt'), (b' \n ', 'txt'),
            (b'{"key":1,"key":2}', 'json'), (b'NaN', 'json'), (b'["\\ud800"]', 'json'),
            (b'[', 'json'), (b'["a",[]' + b']' * 129, 'json'),
            (b'"bad', 'csv'), (b'no', 'pdf'), (b'no', 'exe'), (b'no', 'docx'),
            (docx('<w:p>'), 'docx'), (docx('', '<!DOCTYPE x>'), 'docx'),
            (b'<script>code()</script>', 'html'),
        ]
        for raw, fmt in invalid:
            with self.subTest(fmt=fmt, size=len(raw)), self.assertRaises(ValueError):
                passages.extract(raw, 'd.' + fmt)

    def test_no_partial_results_at_limits(self):
        for limit in ('MAX_BYTES', 'MAX_CHARS', 'MAX_PASSAGES'):
            with self.subTest(limit=limit), patch.object(passages, limit, 1):
                with self.assertRaises(ValueError):
                    passages.extract(b'a\n\nb', 'd.txt')
        with self.assertRaisesRegex(ValueError, 'nesting'):
            passages.extract(b'[' * 130 + b'1' + b']' * 130, 'd.json')
