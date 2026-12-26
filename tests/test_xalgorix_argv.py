"""Portabler Regressionstest für xalgorix_backend.run_argv (reine argv/env-Prüfung).

Kein Docker, kein Modell, kein Qt nötig — baut nur die Kommandozeile und prüft, dass die
sicherheitsrelevanten Weichen korrekt gesetzt sind:
  * Selbst-Update aus (XALGORIX_NO_AUTO_UPDATE=1),
  * LLM auf den lokalen ki-Router (XALGORIX_API_BASE=127.0.0.1:<port>/v1, Dummy-Key),
  * volle Methodik (XALGORIX_CHECKLIST=full) inkl. Verifier,
  * Blind-Vuln-Prüfung (OOB) standardmäßig AN (öffentlicher Interactsh),
  * privilegiert + Host-Netz, eindeutiger Containername, Datenmount, Ziel am Ende.

Lauf:  /usr/bin/python3 tests/test_xalgorix_argv.py
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from secsuite.backend import xalgorix_backend as xb  # noqa: E402
from secsuite.backend.docker_backend import XALGORIX_IMAGE  # noqa: E402


def _env(argv):
    """Alle `-e KEY=VAL` als dict (für bequeme Env-Prüfungen)."""
    out = {}
    for i, a in enumerate(argv):
        if a == "-e" and i + 1 < len(argv):
            k, _, v = argv[i + 1].partition("=")
            out[k] = v
    return out


class RunArgvTest(unittest.TestCase):
    def setUp(self):
        self.out = tempfile.mkdtemp(prefix="xalgo-test-")

    def _argv(self, **kw):
        return xb.run_argv("https://ziel.example", self.out, "qwen4-pentest-a", **kw)

    def test_grundgeruest(self):
        argv = self._argv(name="secsuite-xalgorix-1")
        self.assertEqual(argv[:4], ["docker", "run", "--rm", "-i"])
        self.assertIn("--privileged", argv)
        self.assertIn("--name", argv)
        self.assertEqual(argv[argv.index("--network") + 1], "host")
        # Ziel steht am Ende, direkt hinter dem Image
        self.assertEqual(argv[-3:], [XALGORIX_IMAGE, "--target", "https://ziel.example"])

    def test_datenmount(self):
        argv = self._argv()
        want = f"{os.path.join(self.out, 'xalgorix')}:/data"
        self.assertIn(want, argv)
        self.assertTrue(os.path.isdir(os.path.join(self.out, "xalgorix")))

    def test_env_sicherheitsweichen(self):
        env = _env(self._argv())
        self.assertEqual(env.get("XALGORIX_NO_AUTO_UPDATE"), "1")
        self.assertEqual(env.get("XALGORIX_LLM"), "openai/qwen4-pentest-a")
        self.assertIn("127.0.0.1", env.get("XALGORIX_API_BASE", ""))
        self.assertTrue(env.get("XALGORIX_API_BASE", "").endswith("/v1"))
        self.assertTrue(env.get("XALGORIX_API_KEY"))        # nicht leer
        self.assertEqual(env.get("XALGORIX_CHECKLIST"), "full")
        self.assertEqual(env.get("XALGORIX_DATA_DIR"), "/data")

    def test_oob_standard_an(self):
        env = _env(self._argv())                 # Default: OOB an, öffentlicher Interactsh
        self.assertNotIn("XALGORIX_OOB_DISABLE", env)
        self.assertNotIn("XALGORIX_INTERACTSH_SERVER", env)

    def test_oob_aus(self):
        self.assertEqual(_env(self._argv(oob=False)).get("XALGORIX_OOB_DISABLE"), "1")

    def test_oob_eigener_server(self):
        env = _env(self._argv(interactsh_server="oob.example:8443"))
        self.assertEqual(env.get("XALGORIX_INTERACTSH_SERVER"), "oob.example:8443")
        self.assertNotIn("XALGORIX_OOB_DISABLE", env)

    def test_allow_local(self):
        self.assertNotIn("XALGORIX_ALLOW_LOCAL_TARGETS", _env(self._argv()))
        self.assertEqual(
            _env(self._argv(allow_local=True)).get("XALGORIX_ALLOW_LOCAL_TARGETS"), "true")

    def test_profil_leer_faellt_auf_default(self):
        argv = xb.run_argv("https://z.example", self.out, "")
        self.assertEqual(_env(argv).get("XALGORIX_LLM"), "openai/default")


if __name__ == "__main__":
    unittest.main(verbosity=2)
