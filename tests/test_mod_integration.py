"""Private adapter behavior on original synthetic data only."""
import contextlib
import errno
import io
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from mods import model, terrain, package, compiler
from mods.test_core import grid_bytes
from play import media, start, install_editor


class MapIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = grid_bytes()
        self.grid = terrain.parse(self.data)
        self.p = model.starter("delta", self.grid)

    def test_isolated_view(self):
        view = media.Files()
        view.add("game/Data/Landscape/"+terrain.LANDS[self.p.land], None, self.data, len(self.data))
        with self.assertRaises(ValueError):
            view.add_scenario("ci", self.p)
        items = dict(view.items)
        view.add_scenario("bw120",self.p)
        name = "/game/Scripts/Playgrounds/"+package.filename(self.p)
        self.assertEqual(set(view.items)-set(items), {name})
        self.assertEqual(view.read(name,99999,0,0),compiler.render(self.p,self.grid))
        self.assertEqual(view.open(name,os.O_RDONLY),0)
        with self.assertRaises(OSError):
            view.open(name,os.O_WRONLY)
        with self.assertRaises(ValueError):
            view.add_scenario("bw120",self.p)
        self.p.items[0].x = 0
        with self.assertRaises(ValueError):
            view.add_scenario("bw120",self.p)
        self.assertEqual(len(view.items),2)

    def test_optional_terrain_uses_base_game(self):
        view = media.Files()
        project = model.starter("ci-bays",self.grid)
        name = "game/"+terrain.landscape_path(project.land)
        view.add(name,None,self.data,len(self.data))
        with self.assertRaises(ValueError):
            view.add_scenario("ci",project)
        view.add_scenario("bw120",project)
        slot = "/game/Scripts/Playgrounds/"+package.filename(project)
        self.assertEqual(set(view.items),{"/"+name,slot})
        self.assertEqual(view.read(slot,99999,0,0),compiler.render(project,self.grid))

    def test_profiles(self):
        with patch.object(start,"STATE",self.root):
            campaign = start.session_dir("bw120")
            custom = start.session_dir("bw120",True)
            self.assertEqual(campaign,self.root/"bw120")
            self.assertEqual(custom,self.root/"skirmish/bw120")
            (self.root/"skirmish").symlink_to(campaign)
            with self.assertRaises(ValueError):
                start.session_dir("bw120",True)

    def test_disconnect_cleanup(self):
        folder = Mock()
        folder.is_mount.side_effect = [OSError(errno.ENOTCONN,"disconnected"), False]
        with patch.object(start.subprocess,"run",return_value=subprocess.CompletedProcess([],1)) as cleanup:
            start.unmount(folder,None)
            self.assertEqual(cleanup.call_args.args[0][-1],folder)
            folder.is_mount.side_effect = [True,True]
            with self.assertRaises(subprocess.CalledProcessError):
                start.unmount(folder,None)

    def test_entry_checks_edition_before_launch(self):
        src = self.root/"a.zip"
        package.write(src, package.bundle(self.p,self.grid))
        with patch.object(start,"STATE",self.root), patch.object(start,"play") as run:
            with patch("sys.argv",["start","ci","--scenario",str(src)]), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(start.main(),2)
            run.assert_not_called()
            with patch("sys.argv",["start","bw120","--scenario",str(src)]):
                self.assertEqual(start.main(),0)
            self.assertEqual(run.call_args.args[1],self.root/"skirmish/bw120")
            self.assertEqual(run.call_args.args[3],self.p)
            self.assertFalse((self.root/"bw120").exists())

    def test_private_shortcut(self):
        desktop, menu = install_editor.install(self.root)
        self.assertEqual(desktop.read_bytes(),menu.read_bytes())
        self.assertTrue(os.access(desktop,os.X_OK))
        self.assertIn('mods/launch.py"',desktop.read_text())
        menu.write_text("owner")
        with self.assertRaises(ValueError):
            install_editor.install(self.root)
        self.assertEqual(menu.read_text(),"owner")

    def test_desktop_reports_fault_even_when_wine_returns_zero(self):
        def finish(profile,directory,log,project):
            log.write(b"Wine ready ci\nwine: Unhandled page fault on read access\nWine exit 0\n")
        with patch.object(start,"STATE",self.root), patch.object(start,"play",side_effect=finish), \
                patch("sys.argv",["start","ci","--desktop"]), patch.object(start.subprocess,"run") as show, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(start.main(),1)
            show.assert_called_once()
            self.assertIn("eroare internă",show.call_args.args[0][-1])
        start.check_wine_output(io.BytesIO(b"err:ole: RPC not available\nWine ready bw120\nWine exit 0\n"))
