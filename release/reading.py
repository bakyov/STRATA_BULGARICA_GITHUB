"""Generate the public reading copy from approved-for-demonstration inputs only."""
from pathlib import Path
import json
import calibration

HERE=Path(__file__).resolve().parent


def projection():
    case=json.loads((HERE/'casebook'/'schengen.json').read_bytes())
    for item in case['items']:
        for citation in item['citations']:
            citation.pop('quote')
    result=calibration.benchmark()
    data=dict(case=case,performance=result)
    return ('const readingCopy = '+json.dumps(data,ensure_ascii=False,indent=2).replace('<',r'\u003c')+';\n')


if __name__=='__main__':
    (HERE/'public'/'reading.js').write_text(projection(),encoding='utf-8')
