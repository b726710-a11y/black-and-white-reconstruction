"""No installation or display required for the recorder boundary tests."""
from pathlib import Path
import os
import socket
import tempfile
import unittest
from unittest.mock import patch
from contextlib import nullcontext

from tools import observe_wine as recorder


class Lab(unittest.TestCase):
    def test_lab_has_no_host_audio_even_with_an_output_sink(self):
        class Intercept(Exception):
            pass

        def capture(command,log):
            args=list(map(str,command))
            self.assertIn("--clearenv",args)
            self.assertIn("--dev",args)
            for key in ("PULSE_SERVER","PULSE_SINK","PULSE_SOURCE","/tmp/sound","/dev/snd",str(pulse)):
                self.assertNotIn(key,args)
            raise Intercept()

        with tempfile.TemporaryDirectory() as work, socket.socket(socket.AF_UNIX) as server:
            root=Path(work)
            pulse=root/"pulse/native"
            pulse.parent.mkdir()
            server.bind(str(pulse))
            with patch.dict(os.environ,XDG_RUNTIME_DIR=work,PULSE_SINK="speaker",PULSE_SOURCE="mic"), \
                    patch.object(recorder.start,"mounted",return_value=nullcontext(root/"view")), \
                    patch.object(recorder.start,"display",return_value=nullcontext(("77",root/"auth",None))), \
                    patch.object(recorder.start,"child",side_effect=capture):
                for profile in ("ci","bw120"):
                    directory=recorder.storage(root,profile,None)
                    with self.assertRaises(Intercept):
                        recorder.record(directory,profile,False,1)
                    normal=recorder.start.sandbox(profile,root/"view",directory,"77",root/"auth",pulse)
                    self.assertIn("PULSE_SERVER",normal)

    def test_isolated_wine_debug_settings(self):
        path = recorder.start.HERE / "wine.sh"
        data = path.read_text()
        result = recorder.instrument(data)
        self.assertIn("ScriptLibraryR.LookIn", result)
        self.assertLess(result.index("SnoopInclude"),result.index("\nwine explorer "))
        self.assertNotIn("SnoopInclude",path.read_text())
        with self.assertRaises(ValueError):
            recorder.instrument(data+data)

    def test_lab_requires_own_slot_and_profile(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root).resolve()
            for profile in ("bw120", "ci"):
                folder = recorder.storage(home,profile,None)
                with self.assertRaises(ValueError):
                    recorder.storage(home,profile,folder.name)
                (folder/"prefix/.eden-1").touch()
                self.assertEqual(recorder.storage(home,profile,folder.name),folder)
                for bad in ("..", "../outside", "ci-fake", "bw120/../", "play"):
                    with self.assertRaises(ValueError):
                        recorder.storage(home,profile,bad)
                with self.assertRaises(ValueError):
                    recorder.storage(home, "ci" if profile == "bw120" else "bw120",folder.name)
                prefix = "CreatureIsle" if profile=="ci" else ""
                slot = folder/"upper"/prefix/"Profiles/Lab/Saved Games/20/Script_20.sav"
                slot.parent.mkdir(parents=True)
                slot.write_bytes(b"fixture")
                self.assertEqual(recorder.snapshot(folder,profile),b"fixture")
                slot.unlink()
                slot.symlink_to(folder/"prefix/.eden-1")
                with self.assertRaises(ValueError):
                    recorder.snapshot(folder,profile)
