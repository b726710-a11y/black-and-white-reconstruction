"""Synthetic, declarative map links. No images or installations."""
import unittest
from tools.check_bootstrap import directives, relative, trace


class Startup(unittest.TestCase):
    def test_setup_token_is_never_an_entry_point(self):
        files = {
            ("ci","scripts/creatureisles.cfg"): b"QUESTDIR .\\Scripts\\Test\\\nMAPFILE .\\Scripts\\Set.txt",
            ("ci","scripts/set.txt"): b'REM SET_STARTUP("ignored")\nLOAD_FEATURE_SCRIPT("scripts/level.txt")\nSET_STARTUP("Flag")',
            ("ci","scripts/level.txt"): b'LOAD_LANDSCAPE("data/landscape/test.lnd")\nON_EVENT()\nRUN_SCRIPT()',
            ("ci","data/landscape/test.lnd"): b"own",
            ("ci","scripts/test/challenge.chl"): b"test",
        }
        def read(p, name):
            return files[p,name]
        for ids in ([], [1], [1,2]):
            row = trace("ci", read, b"test", b"own", lambda name: ids)
            self.assertEqual(row["exact_script_name_matches"], len(ids))
            self.assertEqual(row["recognized_directives"]["level"], {"event":1, "external":1})
            self.assertFalse(row["script_started"])
        for chl, land in [(b"other",b"own"), (b"test",b"other")]:
            with self.assertRaises(ValueError):
                trace("ci", read, chl, land, lambda _: [])

    def test_no_traversal_or_ambiguous_defaults(self):
        for path in ("..\\save.txt", "/etc", "X:\\script", "././script", "scripts//in"):
            with self.assertRaises(ValueError):
                relative(path)
        for text in (b'MAPFILE a\nmapfile b', b'SET_STARTUP("a")\nSET_STARTUP("b")',
                     b'LOAD_LANDSCAPE(other)', b"x\x00"):
            with self.assertRaises(ValueError):
                directives(text)
