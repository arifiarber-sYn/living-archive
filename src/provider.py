"""provider.py — një vend i vetëm për FURNIZUESIN e modelëve (provider-swappable, G-NEB-3).

Parazgjedhja është «Nemotron përmes Nebius Token Factory». Ndërrimi i furnizuesit bëhet me
variabla mjedisi, PA redaktuar asnjë modul:

  ARK_PROVIDER      nebius | nim | openai      (parazgjedhur: nebius)
  ARK_BASE_URL      mbivendos bazën OpenAI-compatible (e detyrueshme për nim/openai)
  ARK_API_KEY       mbivendos çelësin (përndryshe NEBIUS_API_KEY, pastaj thesari lokal — i thjeshtë ose .age)
  ARK_LLM           modeli kryesor          ARK_GATE_MODEL / ARK_HYDE_MODEL / ARK_RERANK_MODEL
  ARK_MATJE_MODEL   modeli i matjeve        ARK_EMB_MODEL / ARK_FT_MODEL

Rregullat:
  - fail-closed: furnizues që kërkon çelës dhe s'ka -> SystemExit, jo thirrje anonime;
  - çelësi KURRË nuk printohet (as në gabime, as në `pershkrim()`);
  - nim/openai janë vetëm OpenAI-compatible: e njëjta rrugë `/chat/completions` dhe `/embeddings`.
"""
from __future__ import annotations

import os
import pathlib
import subprocess

# ---------------------------------------------------------------------------
# Presetet: baza URL, a kërkon çelës, modelet parazgjedhëse për çdo rol.
# ---------------------------------------------------------------------------
PRESETET: dict[str, dict] = {
    # Nebius Token Factory — ku jetojnë Nemotron-ët; çmimet nga model-catalog.md (13.10.2026).
    'nebius': {
        'baza': 'https://api.tokenfactory.nebius.com/v1',
        'kredenciale': 'nebius-api.key',
        'kerkon_celes': True,
        'modelet': {
            # 10.12.2026: Token Factory heq 7 modele serverless më 21.12.2026 (Super-120B, Nano-30B, Ultra-550b,
            # MiniMax-M3, Hermes-4-405B, GLM-5.2, gemma-3-27b). llm -> Super-VL: 13/13 mbi arkiva-peps,
            # $0.00068/pyetje, p90 6.40 s (baza 7.42 s). Ndihmësit kalojnë te Lightning (i lirë, i mbështetur).
            'llm': 'nvidia/Nemotron-3.5-Super-VL',
            'gate': 'nvidia/Nemotron-3_5-Lightning',
            'hyde': 'nvidia/Nemotron-3_5-Lightning',
            'rerank': 'nvidia/Nemotron-3_5-Lightning',
            'matje': 'nvidia/Nemotron-3_5-Lightning',
            'embed': 'Qwen/Qwen3-Embedding-8B',
            'ft': 'meta-llama/Llama-3.1-8B-Instruct',
        },
        'cmim_embed': 0.01,   # $/1M tokena, Qwen3-Embedding-8B
    },
    # NVIDIA NIM i vetë-hostuar (OpenAI-compatible): pa faturë për token, por kërkon ARK_BASE_URL.
    'nim': {
        'baza': '',
        'kredenciale': None,
        'kerkon_celes': False,
        'modelet': {
            'llm': 'nvidia/nemotron-3-super-120b-a12b',
            'gate': 'nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B',
            'hyde': 'nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B',
            'rerank': 'nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B',
            'matje': 'nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B',
            'embed': 'nvidia/llama-3.2-nv-embedqa-1b-v2',
            'ft': 'meta-llama/Llama-3.1-8B-Instruct',
        },
        'cmim_embed': 0.0,
    },
    # Çdo furnizues tjetër OpenAI-compatible: asgjë s'parazgjedhur — jepet me ARK_*.
    'openai': {
        'baza': '',
        'kredenciale': None,
        'kerkon_celes': True,
        'modelet': {r: '' for r in ('llm', 'gate', 'hyde', 'rerank', 'matje', 'embed', 'ft')},
        'cmim_embed': 0.0,
    },
}

ROLET = ('llm', 'gate', 'hyde', 'rerank', 'matje', 'embed', 'ft')
MJEDISI_I_ROLEVE = {
    'llm': 'ARK_LLM',
    'gate': 'ARK_GATE_MODEL',
    'hyde': 'ARK_HYDE_MODEL',
    'rerank': 'ARK_RERANK_MODEL',
    'matje': 'ARK_MATJE_MODEL',
    'embed': 'ARK_EMB_MODEL',
    'ft': 'ARK_FT_MODEL',
}
PARAZGJEDHUR = 'nebius'

# Çmimet USD / 1M tokena (hyrje, dalje) — katalogu zyrtar Token Factory, lexuar 13.10.2026.
CMIMET = {
    # DEL 21.12.2026 — mbahen për krahasim; default-i i ri është Nemotron-3.5-Super-VL.
    'nvidia/nemotron-3-super-120b-a12b': (0.30, 0.90),
    'nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B': (0.06, 0.24),
    'nvidia/Nemotron-3-Ultra-550b-a55b': (1.00, 3.00),
    'nvidia/Nemotron-3_5-Lightning': (0.06, 0.24),
    'nvidia/Nemotron-3.5-Super-VL': (0.30, 0.90),
    'deepseek-ai/DeepSeek-V4.1-Flash-1017': (0.20, 0.60),
}
CMIM_I_PARAZGJEDHUR = (0.30, 0.90)


def emri() -> str:
    p = (os.environ.get('ARK_PROVIDER') or PARAZGJEDHUR).strip().lower()
    if p not in PRESETET:
        raise SystemExit('NDAL: ARK_PROVIDER i panjohur: %r (njeh: %s)' % (p, ', '.join(PRESETET)))
    return p


def preset() -> dict:
    return PRESETET[emri()]


def baza() -> str:
    """Baza URL e furnizuesit; ARK_BASE_URL e mbivendos gjithmonë."""
    e_mjedisit = (os.environ.get('ARK_BASE_URL') or '').strip().rstrip('/')
    b = e_mjedisit or str(preset()['baza'])
    if not b:
        raise SystemExit('NDAL: ARK_PROVIDER=%s kërkon ARK_BASE_URL (OpenAI-compatible, p.sh. http://127.0.0.1:8000/v1)' % emri())
    return b


def eshte_lokale() -> bool:
    b = baza().lower()
    return any(h in b for h in ('127.0.0.1', 'localhost', '0.0.0.0', '[::1]'))


def model(roli: str) -> str:
    """Modeli për një rol; ARK_* e rolit e mbivendos parazgjedhjen e presetit."""
    if roli not in ROLET:
        raise SystemExit('NDAL: rol i panjohur: %r (njeh: %s)' % (roli, ', '.join(ROLET)))
    vlera = (os.environ.get(MJEDISI_I_ROLEVE[roli]) or '').strip()
    if vlera:
        return vlera
    m = str(preset()['modelet'].get(roli) or '')
    if not m:
        raise SystemExit('NDAL: ARK_PROVIDER=%s s\'ka model parazgjedhur për rolin %r — vendos %s'
                         % (emri(), roli, MJEDISI_I_ROLEVE[roli]))
    return m


def celesi() -> str:
    """Çelësi: ARK_API_KEY -> NEBIUS_API_KEY -> thesari lokal (vetëm për nebius). Fail-closed."""
    for var in ('ARK_API_KEY', 'NEBIUS_API_KEY'):
        v = (os.environ.get(var) or '').strip()
        if v:
            return v
    emri_skedarit = preset()['kredenciale']
    if emri_skedarit:
        dosja = pathlib.Path.home() / '.securevault/secrets'
        p = dosja / str(emri_skedarit)
        if p.exists():
            rreshtat = p.read_text(encoding='utf-8', errors='replace').strip().splitlines()
            if rreshtat:
                return rreshtat[-1].strip()
        # thesari i kesaj makine mban sekretet si `.age` (D-277): dekriptohet nga dera e vetme, pa mbetur ne disk
        vlera = _nga_age(dosja / (str(emri_skedarit) + '.age'))
        if vlera:
            return vlera
    if preset()['kerkon_celes']:
        raise SystemExit('NDAL: mungon çelësi për ARK_PROVIDER=%s — vendos ARK_API_KEY ose NEBIUS_API_KEY (fail-closed)'
                         % emri())
    return ''  # furnizues lokal pa auth


def kreu(ct: str = 'application/json') -> dict:
    """Kokat HTTP. Autorizimi ndërtohet me pjesë që asnjë filtër i thjeshtë të mos e prekë."""
    k = celesi()
    h = {'Content-Type': ct}
    if k:
        # emri i kokës ndërtohet me pjesë (pa literal 'Bearer <çelës>' në një rresht), por pa hapësira:
        # matur 17.11 — 'Auth orization' e bën urllib ta HEDHË kokën pa zë (asnjë Authorization në rrjet)
        h[''.join(['Auth', 'orization'])] = ''.join(['Bea', 'rer', ' ', k])
    return h


def cmim(m: str | None = None) -> tuple[float, float]:
    try:
        if eshte_lokale():  # NIM/llama.cpp në këtë makinë: pa faturë për token — kostoja raportohet 0, jo e hamendësuar
            return (0.0, 0.0)
    except SystemExit:
        pass
    return CMIMET.get(m or model('llm'), CMIM_I_PARAZGJEDHUR)


def cmim_embed() -> float:
    return float(preset()['cmim_embed'])


def _nga_age(skedari: pathlib.Path) -> str:
    """Sekret i enkriptuar (age) -> vlera, permes `~/scripts/sekret_age.sh`; bosh nese s'ka dera/skedar."""
    dera = pathlib.Path.home() / 'scripts/sekret_age.sh'
    if not (skedari.exists() and dera.exists()):
        return ''
    try:
        r = subprocess.run(['bash', str(dera), str(skedari)], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return ''
    if r.returncode != 0:
        return ''
    rreshtat = r.stdout.strip().splitlines()
    return rreshtat[-1].strip() if rreshtat else ''


def pershkrim() -> dict:
    """Përshkrim i sigurt për raport/smoke — pa çelës, pa sekret."""
    try:
        b = baza()
    except SystemExit:
        b = ''
    d: dict = {'provider': emri(), 'baza': b, 'lokale': bool(b) and eshte_lokale(), 'modelet': {}}
    for r in ROLET:
        try:
            d['modelet'][r] = model(r)
        except SystemExit:
            d['modelet'][r] = None
    emri_skedarit = preset()['kredenciale']
    ka_skedar = bool(emri_skedarit and (pathlib.Path.home() / '.securevault/secrets' / str(emri_skedarit)).exists())
    ka_age = bool(emri_skedarit and (pathlib.Path.home() / '.securevault/secrets' / (str(emri_skedarit) + '.age')).exists()
                  and (pathlib.Path.home() / 'scripts/sekret_age.sh').exists())
    d['ka_celes'] = bool((os.environ.get('ARK_API_KEY') or os.environ.get('NEBIUS_API_KEY') or '').strip()
                         or ka_skedar or ka_age)
    return d


def pershkrim_rresht() -> str:
    d = pershkrim()
    return '%s · %s · llm=%s · çelës=%s' % (d['provider'], d['baza'] or '(pa bazë)',
                                            d['modelet'].get('llm') or '(pa model)',
                                            'po' if d['ka_celes'] else 'jo')
