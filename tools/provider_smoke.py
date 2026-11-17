"""provider_smoke.py — një thirrje e vetme për të vërtetuar se modaliteti i zgjedhur i furnizuesit punon.

Përdorimi:
  python3 tools/provider_smoke.py            # 1 thirrje reale (kosto ~$0.00002 me Nano)
  python3 tools/provider_smoke.py --dry      # vetëm konfigurimi, pa thirrje, pa shpenzim
  ARK_PROVIDER=nim ARK_BASE_URL=http://127.0.0.1:8000/v1 python3 tools/provider_smoke.py

Çelësi lexohet nga provider.celesi() (env ose thesar) dhe KURRË nuk printohet.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
import urllib.request

RRENJA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RRENJA))
from src import provider  # noqa: E402

PYETJA = 'Reply with exactly one word: OK'
MAX_TOKENS = 8


def nje_thirrje() -> dict:
    m = provider.model('matje')  # modeli i lirë, jo ai kryesor
    trupi = json.dumps({'model': m, 'temperature': 0.0, 'max_tokens': MAX_TOKENS,
                        'chat_template_kwargs': {'enable_thinking': False},
                        'messages': [{'role': 'user', 'content': PYETJA}]}).encode()
    req = urllib.request.Request(provider.baza() + '/chat/completions', data=trupi, headers=provider.kreu())
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=90) as r:
        d = json.loads(r.read().decode())
    dt = time.perf_counter() - t0
    msg = ((d.get('choices') or [{}])[0].get('message') or {})
    teksti = str(msg.get('content') or msg.get('reasoning_content') or msg.get('reasoning') or '').strip()
    u = d.get('usage') or {}
    hyr, dal = int(u.get('prompt_tokens') or 0), int(u.get('completion_tokens') or 0)
    cm_hyr, cm_dal = provider.cmim(m)
    return {'model': m, 'sekonda': round(dt, 3), 'hyr': hyr, 'dal': dal,
            'kosto_usd': round(hyr / 1e6 * cm_hyr + dal / 1e6 * cm_dal, 8),
            'pergjigjja': teksti[:80]}


def main() -> int:
    p = provider.pershkrim()
    print('provider :', p['provider'], '| bazë:', p['baza'] or '(pa bazë)', '| lokale:', p['lokale'])
    print('modelet  :', json.dumps(p['modelet'], ensure_ascii=False))
    print('çelësi   :', 'i pranishëm' if p['ka_celes'] else 'MUNGON')
    if '--dry' in sys.argv:
        print('--dry: pa thirrje, pa shpenzim.')
        return 0
    r = nje_thirrje()
    print('thirrja  :', json.dumps(r, ensure_ascii=False))
    ok = r['hyr'] > 0 and r['dal'] > 0
    print('verdikt  :', 'OK — furnizuesi përgjigjet' if ok else 'DYSHTIM — përgjigje pa token-a')
    return 0 if ok else 2


if __name__ == '__main__':
    raise SystemExit(main())
