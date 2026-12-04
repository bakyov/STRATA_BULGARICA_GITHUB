"""Build a portable single-file snapshot of the public STRATA interface (no server, no network).

    python engine/standalone.py STRATA_BULGARICA.html

Embeds site/data/observatory.json, both stylesheets, the interface script and the intro.
The file is a static snapshot: it is not updated by the engine.
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(output, root=ROOT):
    site = Path(root) / 'site'
    h = (site / 'index.html').read_text(encoding='utf-8')
    css = (site / 'intelligence-workspace.css').read_text(encoding='utf-8') + '\n' + (site / 'observatory.css').read_text(encoding='utf-8')
    data = (site / 'data/observatory.json').read_text(encoding='utf-8').replace('</', '<\\/')
    js = (site / 'observatory.js').read_text(encoding='utf-8')
    h = h.replace('<link rel="stylesheet" href="intelligence-workspace.css"><link rel="stylesheet" href="observatory.css">', '<style>' + css + '</style>')
    h = h.replace('<script src="observatory.js"></script>', '<script type="application/json" id="observatoryData">' + data + '</script><script>' + js + '</script>')
    h = h.replace('<script src="intro.js"></script>', '<script>' + (site / 'intro.js').read_text(encoding='utf-8') + '</script>')
    if 'observatoryData' not in h or '<style>' not in h:
        raise RuntimeError('Шаблонът на index.html е променен; самостоятелната снимка не е изградена.')
    Path(output).write_text(h, encoding='utf-8')
    return output


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('output')
    print(build(p.parse_args().output))
