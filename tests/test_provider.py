"""Provider-swappable (G-NEB-3): one place for the vendor — network-free tests.

What is pinned here:
  - the default mode is «Nemotron via Nebius Token Factory» (nothing changes for judges);
  - swapping happens with env vars only (ARK_PROVIDER / ARK_BASE_URL / ARK_API_KEY / ARK_*_MODEL);
  - fail-closed: a provider that needs a key without one stops before any call;
  - a local provider needs no key and sends no Authorization header;
  - the key never appears in the safe description (pershkrim), and the vendor URL lives in ONE file.
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

RRENJA = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RRENJA))

from src import provider  # noqa: E402

PASTRO = {k: v for k, v in os.environ.items()
          if k not in ('ARK_PROVIDER', 'ARK_BASE_URL', 'ARK_API_KEY', 'NEBIUS_API_KEY', 'ARK_LLM')}


class TestParazgjedhja(unittest.TestCase):
    def test_parazgjedhja_eshte_nemotron_ne_token_factory(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True):
            self.assertEqual(provider.emri(), 'nebius')
            self.assertEqual(provider.baza(), 'https://api.tokenfactory.nebius.com/v1')
            self.assertIn('nemotron', provider.model('llm').lower())
            self.assertEqual(provider.model('embed'), 'Qwen/Qwen3-Embedding-8B')
            self.assertFalse(provider.eshte_lokale())

    def test_cmimi_perputhet_me_modelin(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True):
            self.assertEqual(provider.cmim(provider.model('llm')), (0.30, 0.90))
            self.assertEqual(provider.cmim('model-i-panjohur'), provider.CMIM_I_PARAZGJEDHUR)


class TestNderrimi(unittest.TestCase):
    def test_nim_pa_base_ndalon(self):
        with mock.patch.dict(os.environ, {**PASTRO, 'ARK_PROVIDER': 'nim'}, clear=True):
            with self.assertRaises(SystemExit):
                provider.baza()

    def test_nim_me_base_lokale_pa_celes(self):
        mjedis = {**PASTRO, 'ARK_PROVIDER': 'nim', 'ARK_BASE_URL': 'http://127.0.0.1:8000/v1'}
        with mock.patch.dict(os.environ, mjedis, clear=True), tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, {'HOME': d}, clear=False):
                self.assertTrue(provider.eshte_lokale())
                self.assertEqual(provider.celesi(), '')
                self.assertNotIn('Authorization', provider.kreu())
                self.assertEqual(provider.kreu()['Content-Type'], 'application/json')

    def test_kostoja_zero_per_furnizues_lokal(self):
        mjedis = {**PASTRO, 'ARK_PROVIDER': 'nim', 'ARK_BASE_URL': 'http://127.0.0.1:8000/v1'}
        with mock.patch.dict(os.environ, mjedis, clear=True):
            self.assertEqual(provider.cmim(), (0.0, 0.0))
            self.assertEqual(provider.cmim_embed(), 0.0)

    def test_base_url_mbivendos_nebius(self):
        with mock.patch.dict(os.environ, {**PASTRO, 'ARK_BASE_URL': 'https://proxy.internal/v1/'}, clear=True):
            self.assertEqual(provider.baza(), 'https://proxy.internal/v1')  # slash i tepruar hiqet
            self.assertEqual(provider.emri(), 'nebius')

    def test_modeli_i_rolit_mbivendoset(self):
        with mock.patch.dict(os.environ, {**PASTRO, 'ARK_LLM': 'nvidia/Nemotron-3_5-Lightning'}, clear=True):
            self.assertEqual(provider.model('llm'), 'nvidia/Nemotron-3_5-Lightning')

    def test_furnizues_i_panjohur_ndalon(self):
        with mock.patch.dict(os.environ, {**PASTRO, 'ARK_PROVIDER': 'skynet'}, clear=True):
            with self.assertRaises(SystemExit):
                provider.emri()

    def test_openai_pa_modeli_ndalon(self):
        mjedis = {**PASTRO, 'ARK_PROVIDER': 'openai', 'ARK_BASE_URL': 'https://api.example.com/v1',
                  'ARK_API_KEY': 'test-key-123'}
        with mock.patch.dict(os.environ, mjedis, clear=True):
            with self.assertRaises(SystemExit):  # s'ka model parazgjedhur për rolin kryesor
                provider.model('llm')


class TestSekreti(unittest.TestCase):
    def test_celesi_sdel_ne_pershkrim(self):
        i_kuq = 'test-key-DO-NOT-PRINT-987'
        with mock.patch.dict(os.environ, {**PASTRO, 'ARK_API_KEY': i_kuq}, clear=True):
            p = provider.pershkrim()
            rresht = provider.pershkrim_rresht()
            self.assertTrue(p['ka_celes'])
            self.assertNotIn(i_kuq, str(p))
            self.assertNotIn(i_kuq, rresht)

    def test_celesi_nga_env_kalon_te_tjeret(self):
        mjedis = {**PASTRO, 'ARK_API_KEY': 'nga-ark', 'NEBIUS_API_KEY': 'nga-nebius'}
        with mock.patch.dict(os.environ, mjedis, clear=True):
            self.assertEqual(provider.celesi(), 'nga-ark')
            h = provider.kreu()
            self.assertTrue(h.get('Authorization', '').endswith('nga-ark'))

    def test_nebius_pa_celes_ndalon(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True), tempfile.TemporaryDirectory() as d:
            with mock.patch.dict(os.environ, {'HOME': d}, clear=False):
                with self.assertRaises(SystemExit):
                    provider.celesi()

    def test_celesi_nga_thesari_i_enkriptuar(self):
        """Sekretet e kesaj makine jane `.age` (D-277): provider lexon permes deres se vetme, pa e shtypur."""
        with mock.patch.dict(os.environ, PASTRO, clear=True), tempfile.TemporaryDirectory() as d:
            shtepi = pathlib.Path(d)
            dosja = shtepi / '.securevault/secrets'
            dosja.mkdir(parents=True)
            (dosja / 'nebius-api.key.age').write_text('i enkriptuar', encoding='utf-8')
            skriptet = shtepi / 'scripts'
            skriptet.mkdir()
            (skriptet / 'sekret_age.sh').write_text('#!/bin/sh\necho celsi-nga-age\n', encoding='utf-8')
            with mock.patch.dict(os.environ, {'HOME': d}, clear=False):
                self.assertEqual(provider.celesi(), 'celsi-nga-age')
                self.assertTrue(provider.pershkrim()['ka_celes'])

    def test_age_pa_dere_ndalon(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True), tempfile.TemporaryDirectory() as d:
            dosja = pathlib.Path(d) / '.securevault/secrets'
            dosja.mkdir(parents=True)
            (dosja / 'nebius-api.key.age').write_text('i enkriptuar', encoding='utf-8')
            with mock.patch.dict(os.environ, {'HOME': d}, clear=False):
                with self.assertRaises(SystemExit):  # pa sekret_age.sh -> fail-closed, jo thirrje anonime
                    provider.celesi()

    def test_celesi_nga_thesari(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True), tempfile.TemporaryDirectory() as d:
            k = pathlib.Path(d) / '.securevault/secrets'
            k.mkdir(parents=True)
            (k / 'nebius-api.key').write_text('nga-thesari\n', encoding='utf-8')
            with mock.patch.dict(os.environ, {'HOME': d}, clear=False):
                self.assertEqual(provider.celesi(), 'nga-thesari')


class TestNjeVend(unittest.TestCase):
    def test_tokefactory_jeton_vetem_te_provider(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True):
            gjetje = []
            for p in (RRENJA / 'src').glob('*.py'):
                if p.name == 'provider.py':
                    continue
                if 'api.tokenfactory.nebius.com' in p.read_text(encoding='utf-8'):
                    gjetje.append(p.name)
            self.assertEqual(gjetje, [], 'URL-ja e furnizuesit duhet te jete vetem te src/provider.py')

    def test_te_gjitha_modulet_marrin_bazen_nga_provider(self):
        with mock.patch.dict(os.environ, PASTRO, clear=True):
            from src import embeddings, gate, hyde, matje, rerank, know, ft_lora
            b = provider.baza()
            self.assertEqual(embeddings.BASE, b)
            self.assertEqual(gate.BASE, b)
            self.assertEqual(hyde.BASE, b)
            self.assertEqual(matje.BASE, b)
            self.assertEqual(rerank.BASE, b)
            self.assertEqual(know.BASE, b)
            self.assertEqual(ft_lora.URL, b)

    def test_nderrimi_shikohet_nga_te_gjitha_modulet(self):
        """ARK_BASE_URL ndryshon çdo modul njëherësh — pa redaktuar kod (proces i ri, si në prodhim)."""
        mjedis = {**PASTRO, 'ARK_BASE_URL': 'http://127.0.0.1:9999/v1'}
        kodi = ('import sys; sys.path.insert(0, %r);'
                'from src import know, embeddings, gate, hyde, rerank, matje, ft_lora, provider;'
                'print(know.BASE, embeddings.BASE, gate.BASE, hyde.BASE, rerank.BASE, matje.BASE, '
                'ft_lora.URL, provider.emri())') % str(RRENJA)
        r = subprocess.run([sys.executable, '-c', kodi], capture_output=True, text=True, env=mjedis, cwd=str(RRENJA))
        self.assertEqual(r.returncode, 0, r.stderr)
        dalja = r.stdout.split()
        self.assertEqual(set(dalja[:-1]), {'http://127.0.0.1:9999/v1'})
        self.assertEqual(dalja[-1], 'nebius')


class TestKokaNeRrjet(unittest.TestCase):
    """Regresion i matur 17.11: emri i kokës me hapësirë ('Auth orization') hidhej pa zë nga urllib."""

    def test_autorizimi_arrin_ne_server(self):
        import http.server
        import threading
        import urllib.request

        pritur = {}

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                pritur.update({k.lower(): v for k, v in self.headers.items()})
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"ok":true}')

            def log_message(self, *a):  # pa zhurmë në test
                return

        srv = http.server.HTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with mock.patch.dict(os.environ, {**PASTRO, 'ARK_API_KEY': 'celsi-test-1'}, clear=True):
                req = urllib.request.Request('http://127.0.0.1:%d/v1/chat/completions' % srv.server_port,
                                             data=b'{}', headers=provider.kreu())
                urllib.request.urlopen(req, timeout=5).read()
        finally:
            srv.shutdown()
        self.assertEqual(pritur.get('authorization'), 'Bearer celsi-test-1')


if __name__ == '__main__':
    unittest.main()
