"""Известия в GitHub за състоянието на наблюдението. Изпълнява се от работния процес; изисква `gh` и GH_TOKEN.

Три известия, които се отварят при проблем и се затварят сами при възстановяване:
  1. източници с три или повече последователни неуспеха;
  2. предупреждения за изправни източници (пренасочване, остаряла емисия, сертификат, бавен отговор);
  3. двигателят не е обновявал данните повече от зададения брой часове (режим --heartbeat).
"""
import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAIL = 'STRATA: източници, които не отговарят'
WARN = 'STRATA: предупреждения за източници'
BEAT = 'STRATA: наблюдението не е обновявано'
WN = {'moved': 'адресът е пренасочен', 'slow': 'бавен отговор', 'cert_invalid': 'невалиден сертификат', 'cert_expiring': 'сертификатът изтича скоро', 'empty_feed': 'празна емисия', 'stale_feed': 'емисията е остаряла', 'future_dates': 'материали с бъдеща дата'}


def body_fail(rows):
    lines = [f"- **{r['name']}** ({r['pillar']}): {r['url']}, {r['state']}, {r['fails']} проверки подред. {r.get('error', '')}".rstrip() for r in rows[:60]]
    return 'Източници с поне три последователни неуспеха. Адресът може да е сменен или да е нужен друг начин на достъп. Поправете адреса в `engine/actors.json`.\n\n' + '\n'.join(lines)


def body_warn(rows):
    lines = [f"- **{r['name']}** ({r['pillar']}): {r['url']}, {', '.join(WN.get(w, w) for w in r['warn'])}" for r in rows[:80]]
    return 'Източници, които отговарят, но имат отклонение.\n\n' + '\n'.join(lines)


def hours_since(stamp, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    return (now - dt.datetime.fromisoformat(stamp)).total_seconds() / 3600


def plan(title, rows, body, existing):
    """Връща действие: ('create'|'edit'|'close'|None, номер, текст)."""
    num = existing.get(title)
    if rows and num:
        return ('edit', num, body)
    if rows:
        return ('create', None, body)
    if num:
        return ('close', num, 'Проблемът е отстранен.')
    return (None, None, '')


def gh(*args):
    return subprocess.run(['gh', *args], capture_output=True, text=True)


def existing_issues():
    out = gh('issue', 'list', '--state', 'open', '--limit', '100', '--json', 'number,title').stdout or '[]'
    return {i['title']: i['number'] for i in json.loads(out)}


def apply(title, action):
    kind, num, text = action
    if kind == 'create':
        gh('issue', 'create', '--title', title, '--body', text)
    elif kind == 'edit':
        gh('issue', 'edit', str(num), '--body', text)
    elif kind == 'close':
        gh('issue', 'close', str(num), '--comment', text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--heartbeat', type=float, help='най-много часове от последното обновяване')
    a = ap.parse_args(argv)
    data = json.loads((ROOT / 'site/data/actor_alerts.json').read_text(encoding='utf-8')) if (ROOT / 'site/data/actor_alerts.json').exists() else {}
    ex = existing_issues()
    if a.heartbeat is not None:
        age = hours_since(data['generated']) if data.get('generated') else 10 ** 6
        stale = [age] if age > a.heartbeat else []
        text = f'Последното обновяване на данните за субектите е преди повече от {a.heartbeat:g} часа ({data.get("generated", "няма данни")}). Проверете раздела Actions: работният процес може да е спрял или да е изключен от GitHub след период без дейност в хранилището.'
        apply(BEAT, plan(BEAT, stale, text, ex))
        return 0
    apply(FAIL, plan(FAIL, data.get('rows', []), body_fail(data.get('rows', [])), ex))
    apply(WARN, plan(WARN, data.get('warnings', []), body_warn(data.get('warnings', [])), ex))
    return 0


if __name__ == '__main__':
    sys.exit(main())
