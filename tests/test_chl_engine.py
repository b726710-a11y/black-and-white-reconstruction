"""A hand-encoded arithmetic fixture, independent of the Java authoring tools."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import zipfile

from tools.chl_budgets import PROFILES, arithmetic, endless, fixture
from tools import chl_static

ROOT = Path(__file__).resolve().parents[1]


def words(*items):
    return struct.pack(f"<{len(items)}I", *items)


def sample(version, *, start_id=1):
    mode = version - 7
    payload = b"LHVM" + words(version, 0, 5)
    for value in (8.5, 2.0):
        payload += words(2, mode, 2) + struct.pack("<fI", value, 1)
    payload += words(9, mode, 2, 0, 2) + words(3, mode, 2, 0, 3) + words(0, 0, 0, 0, 4)
    payload += words(1, start_id, 1) + b"Share\0test.asm\0" + words(1, 0, 0, 0, 0, 1, 0)
    if version == 8:
        payload += words(0) + bytes(4096) + words(1, 2, 0) + b"Null variable\0"
    return payload


def chain(version, recursive=False):
    """Three empty scripts with sparse IDs, independent of the authoring compiler."""
    mode = version - 7
    instructions = []
    table = b""
    for name, identifier, target in ((b"Main", 5, 47), (b"Middle", 47, 21),
                                     (b"Last", 21, 5 if recursive else 0)):
        start = len(instructions)
        handler = start + 4 + bool(target)
        table += name + b"\0chain.txt\0" + words(1, 0, 0, start, 0, identifier)
        instructions += [words(22, mode, 1, handler, 1), words(25, mode+1, 1, 0, 2)]
        if target:
            instructions.append(words(24, mode, 1, target, 3))
        instructions += [words(25, mode, 1, 0, 4), words(20, mode+1, 1, handler+1, 4),
                         words(27, mode, 1, 0, 4), words(0, 0, 0, 0, 5)]
    data = b"LHVM" + words(version, 0, len(instructions)) + b"".join(instructions)
    data += words(1, 5, 3) + table + words(0)
    if version == 8:
        data += words(0) + bytes(4096) + words(1, 2, 0) + b"Null variable\0"
    return data


def compare_wine(native, windows):
    """Optional check with two prebuilt binaries and a dedicated Wine prefix."""
    import os
    from check_engine import invoke  # run with tests and tools on PYTHONPATH
    from tools.property_probe import queries

    if not os.environ.get("WINEPREFIX"):
        raise ValueError("Set a temporary WINEPREFIX first")
    targets = ([Path(native).resolve()], ["wine", Path(windows).resolve()])
    for v, profile in PROFILES:
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)

            def compare(raw, action, *args, error=False):
                linux, wine = [invoke(folder, target, raw, action, profile, *args, failure=error)
                               for target in targets]
                if (wine.replace(b"\r\n", b"\n") if error else wine) != linux:
                    raise ValueError(f"{profile} {action} {args} failed for {hashlib.sha256(raw).hexdigest()}")
                return linux

            compare(fixture(v, scripts=64), "run")
            compare(fixture(v, scripts=65), "run", error=True)
            compare(fixture(v, starts=()), "run", error=True)
            compare(arithmetic(v, 8192), "run")
            compare(arithmetic(v, 8193), "run", error=True)
            compare(endless(v), "run", error=True)
            compare(chain(v, recursive=True), "run", error=True)
            compare(sample(v)[:2], "audit", error=True)
            for raw in (sample(v), chain(v)):
                (folder / "native.chs").write_bytes(compare(raw, "pause", "3"))
                compare(raw, "resume", "native.chs")
            files = folder/"probe țintă 雪"
            files.mkdir()
            state = files/"reluare ă.chs"
            state.write_bytes((folder/"native.chs").read_bytes())
            compare(chain(v), "resume", state.relative_to(folder))
            points = files/"repere 点.tsv"
            points.write_bytes(b"3\t1.25\r\n")
            compare(queries(profile, [3, 0]), "marker-x", points.relative_to(folder))
            compare(queries(profile, [3, 7]), "marker-x", points.relative_to(folder), error=True)
            saved = files/"ieșire.sav"
            prefix = sample(v) if v == 7 else sample(v)[:-len(b"Null variable\0")-12]
            table = words(0) if v == 7 else words(1, 2, 0)+b"reserved\0"
            saved.write_bytes(prefix + words(0,0,0) + table + words(0,13,0,1,1,5))
            compare(sample(v), "inspect-save", saved.relative_to(folder))
        print(profile, "16 native Linux / Wine comparisons passed")


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class EngineTest(unittest.TestCase):
    def test_comparisons_keep_boolean_tag_and_refuse_nonfinite_operands(self):
        from sdk.markers import autorun
        for version,profile in PROFILES:
            p=version-7
            for op,truth in zip(range(14,20),(True,False,True,True,False,False)):
                for right in (0x80000000,0x7f800000):
                    code=words(2,p,2,0,1, 2,p,2,right,1, op,p,2,0,1, 5,p,0,400,1, 0,0,0,0,1)
                    result=subprocess.run([self.binary,"begin",profile,"auto"],timeout=3,
                                          input=autorun(version,code),capture_output=True)
                    self.assertEqual(result.returncode,3)
                    model=json.loads(result.stdout)
                    if right==0x80000000:
                        self.assertEqual(model["stack"],[[6,int(truth)]])
                        self.assertEqual(model["stop"]["reason"],"unbound_sys")
                    else:
                        self.assertEqual(model["stack"],[[2,0],[2,right]])
                        self.assertEqual(model["stop"]["reason"],"numeric_operand")

    def test_isolated_wake_respects_saved_timer_and_rejects_unproven_contexts(self):
        from tools.influence_probe import program
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"Stare de probă.sav"
            for profile, version in (("bw120", 7), ("ci", 8)):
                source, size = program(profile)
                pc = size - 67  # sleep triplet, six ten-op queries and four-op tail
                prefix = source if version == 7 else source[:-17]
                globals_ = words(0) if version == 7 else words(1, 2, 0) + b"slot\0"
                def check(timer=72, flags=bytes([0, 0, 255, 255]), start=pc, handler=size-2,
                          code=source, expected=3):
                    save = code[:len(prefix)] + words(0, 0, 0) + globals_ + words(1, 0)
                    save += words(1, start, 0, 0, 0, 1, timer, 1, 1)
                    save += flags + words(0, 10, 10, 1, handler, 71, 0, 1, 1, 474)
                    path.write_bytes(save)
                    result = subprocess.run([self.binary, "probe-wake", profile, "1", path],
                                            input=code, capture_output=True, timeout=6)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    self.assertEqual(path.read_bytes(), save)
                    return json.loads(result.stdout)
                for elapsed in (0, 69, 70, 179):
                    state = check(elapsed+2)
                    self.assertEqual(state["wake_updates"], 180-elapsed)
                    self.assertEqual(state["instructions"], 4*(180-elapsed)+8)
                    self.assertEqual(state["stop"]["reason"], "unbound_sys")
                    self.assertEqual(state["stop"]["pc"], pc+11)
                    self.assertFalse(state["world_loaded"] or state["scheduler_advanced"])
                for bad in (dict(timer=1), dict(timer=182), dict(flags=bytes(4)),
                            dict(start=pc+1), dict(handler=size-1)):
                    state = check(**bad)
                    self.assertEqual(state["wake_updates"], 0)
                    self.assertEqual(state["instructions"], 0)
                    self.assertEqual(state["stop"]["pc"], bad.get("start", pc))
                for off, value in ((pc, 0x7fc00000), (pc, 0x7f7fffff), (pc+2, pc-1)):
                    code = bytearray(source)
                    struct.pack_into("<I", code, 16+20*off+12, value)
                    self.assertEqual(check(code=code)["wake_updates"], 0)

    def test_saved_task_reads_snapshot_local_and_signed_zero_not_entry_defaults(self):
        from tools.check_recovery import fixture as saved_fixture
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"Stare salvată.sav"
            for version,profile in PROFILES:
                program,snapshot = saved_fixture(version)
                path.write_bytes(snapshot)
                def restored(program=program):
                    proc = subprocess.run([self.binary,"probe-task",profile,"3",path],input=program,
                                          timeout=4,capture_output=True)
                    self.assertEqual(proc.returncode,3,proc.stderr)
                    return json.loads(proc.stdout)
                state = restored()
                self.assertEqual((state["task"],state["saved_pc"],state["snapshot_ticks"]),(3,3,19))
                self.assertEqual((state["steps"],state["stack"]),(2,[[3,0x40800000]]))
                self.assertEqual(state["stop"]["reason"],"unbound_sys")
                self.assertFalse(state["world_loaded"] or state["scheduler_advanced"])
                self.assertEqual(snapshot,path.read_bytes())
                # The saved global is -0.0, unlike either edition's initializer.
                variants=[]
                for source in (program,snapshot):
                    body=bytearray(source)
                    struct.pack_into("<I",body,18+3*20+12,1 if version==7 else 0x3f800000)
                    variants.append(bytes(body))
                path.write_bytes(variants[1])
                self.assertEqual(restored(variants[0])["stack"],[[3,0x80000000]])
                self.cli(program,"probe-task",profile,"3",path,error=True)
                self.cli(variants[0],"probe-task",profile,"4",path,error=True)
                from tools.check_tasks import verify
                source = Path(work)/"script.chl"
                source.write_bytes(program)
                path.write_bytes(saved_fixture(version,suspended=True)[1])
                summary = verify(self.binary,profile,source,path)
                self.assertEqual(summary["outcomes"],{"unbound_sys":1,"waiting_for_task":1})
                self.assertEqual(summary["nonempty_paths"],1)

    def test_scoped_level_black_box_on_both_profiles(self):
        from tools.check_level import check
        with tempfile.TemporaryDirectory() as work:
            for _,profile in PROFILES:
                report=check(self.binary,Path(work),profile)
                self.assertEqual(report["profile"],profile)
                self.assertGreaterEqual(report["probes"],44)

    def test_world_state_camera_and_dispatch(self):
        from tools.check_world import check
        with tempfile.TemporaryDirectory() as work:
            for _,profile in PROFILES:
                report=check(self.binary,profile,Path(work))
                self.assertEqual(report["profile"],profile)
                self.assertGreaterEqual(report["probes"],142 if profile=="bw120" else 53)

    def test_cooperative_wait_resume_and_reference_boundaries(self):
        from tools.check_schedule import check
        with tempfile.TemporaryDirectory() as work:
            self.assertGreaterEqual(check(self.binary,Path(work))["probes"],33)

    def test_ci_fallback_identity_before_and_after_assignment(self):
        from tools.check_level import level_bytes
        from tools.check_world import editor, landscape
        from tools.request_probe import program, bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            paths=[Path(work)/name for name in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            policy="--session=0000,dialogue,empty-player,no-import"
            def execute(data,stop=None,flags=policy+",waits"):
                result=run(self.binary,"ci",data,"probe-scene","auto",*paths,flags,status=3 if stop else 0)
                if stop:
                    self.assertEqual(result["stop"]["reason"],stop)
                return result
            for alternate in (False,True):
                for assign in (False,True):
                    raw,n=program("ci",alternate,assign)
                    result=execute(raw)
                    self.assertEqual(result["object_globals"],[[1,1]])
                    self.assertEqual(result["valid_reads"],[0,0]+[1,int(assign)]*5)
                    self.assertEqual(result["fallback_lookups"],[int(assign)]*5)
                    self.assertEqual(result["instructions"],n+7)
                    self.assertEqual(result["markers_created"],0)
                    execute(raw,"unsupported_object",policy)
            execute(program("ci",ticks=6)[0],"fallback_age_unverified")
            late=program("ci",assign=True,late=True)[0]
            self.assertEqual(execute(late)["fallback_lookups"],[1]*5)
            settings=program("ci",assign=True,late=True,setting=True)[0]
            state=execute(settings)
            self.assertTrue(state["discarded_key20"])
            self.assertEqual(state["key20_reads"],[bits(1.)]*5)
            self.assertEqual(state["instructions"],120)
            execute(settings.replace(words(30,0,0,1,41),words(30,0,0,2,41)),"duplicate_sequence")
            execute(settings.replace(words(2,1,2,bits(1.),44),words(2,1,2,bits(.5),44)),"fallback_value")
            read=settings.replace(words(3,1,1,0,43),words(3,1,2,0,43))
            blocked=execute(read,"fallback_initial_required")
            self.assertNotIn("discarded_key20",blocked)
            self.assertNotIn("written_key20",blocked)
            execute(raw.replace(words(2,1,2,bits(1.),35),words(2,1,2,bits(2.),35)),"fallback_assignment")
            execute(raw.replace(words(2,1,2,bits(645.),27),words(2,1,2,bits(644.),27)),"fallback_coordinates")
            execute(raw.replace(words(2,1,1,12),words(2,1,1,13),1),"unsupported_object")
            from tools import help_probe
            for reverse in (False,True):
                help_raw,_=help_probe.program("ci",reverse)
                response=execute(help_raw)
                values=[v^int(reverse) for v in (0,1,0)]
                self.assertEqual(response["help_commands"],values)
                self.assertEqual(response["help_reads"],[v for v in values for _ in range(2)])
                self.assertEqual(response["instructions"],30)
            execute(help_raw.replace(words(2,1,6,1,3),words(2,1,2,1,3)),"help_boolean")
            execute(help_raw.replace(words(5,1,0,246,4),words(5,1,0,193,4)),"help_initial_required")

    def test_queued_typed_calls_and_suspended_parents(self):
        from tools.check_join import check
        with tempfile.TemporaryDirectory() as work:
            for profile in ("bw120","ci"):
                with self.subTest(profile=profile):
                    self.assertEqual(check(self.binary,Path(work),profile)["probes"],13)

    def test_ci_placement105_saved_ids_survive_stack_release(self):
        from tools.check_placement105 import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],41)

    def test_ci_transfer_motion_distinguishes_initial_and_paired_cells(self):
        from tools.check_placement105 import record
        from tools.check_level import level_bytes
        from tools.check_world import landscape,world
        from tools.check_stage import replace_word
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,terrain,save=(root/name for name in ("local.txt","ground.lnd","probe.sav"))
            level.write_bytes(level_bytes("ci"))
            terrain.write_bytes(landscape())
            initial=(100,150)
            item=record(initial,42)
            item=replace_word(replace_word(item,13,0x40000000),31,0xa3c)
            def read(data,options="--layout=105-motion",error=False):
                image=world("ci")+data
                save.write_bytes(image)
                out=self.cli(b"100\t150\n","inspect-placements","ci",level,terrain,save,options,error=error)
                self.assertEqual(save.read_bytes(),image)
                return out if error else json.loads(out)
            self.assertEqual(read(item)["paired_cell"],list(initial))
            moved=replace_word(replace_word(item,17,200),35,200)
            result=read(moved)
            self.assertFalse(result["world_loaded"])
            self.assertFalse(result["executed"])
            self.assertEqual(result["saved_id"],42)
            self.assertEqual(result["initial_cell"],list(initial))
            self.assertEqual(result["paired_cell"],[200,150])
            self.assertIn("placement_missing",read(moved,"--layout=105-switch",True))
            for bad,cause in ((moved[:-1],"transfer_record"),(moved*2,"transfer_identity"),
                              (replace_word(moved,17,100),"transfer_copies"),
                              (replace_word(moved,47,0),"transfer_identity"),
                              (replace_word(moved,31,0xa38),"transfer_missing"),
                              (replace_word(moved,700,17),"transfer_missing"),
                              (replace_word(replace_word(moved,17,2**30),35,2**30),"transfer_cell")):
                self.assertIn(cause,read(bad,error=True))

    def test_bw_resident_resume_binds_stationary_records_before_script_reads(self):
        from tools.resident_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.world_probe import run
        raw,count=program("bw120",wait=62)
        def script(pc=121,handles=(1,2,3),steps=162):
            names=b"".join(b"\4"+words(i)+name+b"\0" for name,i in zip((b"a",b"b",b"c"),handles))
            task=words(0,1,pc,0,0,3,1,43,1,1)+bytes([0,0,255,0])
            return (raw+words(0,0,0,4)+b"\2"+words(0)+b"Null variable\0"+names+words(1)+task+
                    words(0,1,3,1,count-3,42,0,1,1,steps))
        def record(i,*,elapsed=40,scale=None,age=None,identifier=None):
            row=bytearray(307)
            ref=102+2*i
            x,z=int((540.25+15*i)*6553.6),int(650.75*6553.6)
            if age is None:
                age=8 if i==2 else 18
            if scale is None:
                scale=(.9,1.,.7)[i]
            row[20]=64
            row[33:35]=bytes([1,7])
            for pos,value in ((-21,ref),(-17,6),(0,x),(4,z),(14,(2198,2194,2195)[i]),
                              (18,x),(22,z),(30,identifier if identifier is not None else 90+i),
                              (34,bits(1.)),(38,bits(scale)),(99,4),(103,elapsed),
                              (113,(2-1500*age)&0xffffffff),(122,ref+1),(126,261),
                              (183,0xfffffffe),(238,1)):
                struct.pack_into("<I",row,pos+21,value)
            return bytes(row)
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            paths=[root/name for name in ("level.txt","pose.edt","ground.lnd","sat.sav","stare.sav")]
            def execute(last=record(2),payload=script(),*,reject=False,profile="bw120",extra=b""):
                data=world("bw120")+record(1)+record(0)+last+extra
                blobs=[level_bytes("bw120"),editor("bw120"),landscape(),data,payload]
                for path,blob in zip(paths,blobs):
                    path.write_bytes(blob)
                if reject:
                    result=self.cli(raw,"resume-residents",profile,*paths,error=True)
                else:
                    result=run(self.binary,profile,raw,"resume-residents",*paths)
                self.assertEqual([path.read_bytes() for path in paths],blobs)
                return result
            state=execute()
            self.assertEqual([v[:3] for v in state["resident_bindings"]],[[1,90,49],[2,91,53],[3,92,52]])
            self.assertEqual(state["resident_reads"],[[3,16,bits(8.)],[3,8,bits(.7)],
                                                    [1,8,bits(.9)],[2,8,bits(1.)]])
            self.assertEqual((state["instructions"],state["script_updates"],state["handler_steps"]),(62,22,22))
            self.assertFalse(state["clock_advanced"])
            info=json.loads(self.cli(b"","inspect-residents","bw120",paths[0],paths[3]))
            self.assertEqual(sorted(info["resident_records"]),[v[1:] for v in state["resident_bindings"]])
            self.assertFalse(info["executed"] or info["world_loaded"])
            moved=bytearray(record(2))
            struct.pack_into("<I",moved,21+183,385)
            self.assertIn("resident_action",execute(moved,reject=True))
            info=json.loads(self.cli(b"","inspect-residents","bw120",paths[0],paths[3]))
            self.assertEqual(dict(info["resident_actions"])[92],385)
            struct.pack_into("<I",moved,21+183,386)
            self.assertIn("resident_layout",execute(moved,reject=True))
            for cause,changed in (("resident_extent",record(2)[:-1]),("resident_rows",b""),
                                  ("resident_id",record(2,identifier=90)),("resident_elapsed",record(2,elapsed=41)),
                                  ("resident_scale",record(2,scale=float("nan"))),
                                  ("resident_values",record(2,scale=1.)),("resident_birth",record(2,age=6))):
                self.assertIn(cause,execute(changed,reject=True))
            self.assertIn("resident_pc",execute(payload=script(pc=120),reject=True))
            self.assertIn("resident_slot",execute(payload=script(handles=(1,3,2)),reject=True))
            self.assertIn("resident_steps",execute(payload=script(steps=161),reject=True))
            execute(reject=True,profile="ci")
            execute(reject=True,extra=record(2))

    def test_ci_draw_resume_validates_the_slot_and_restarts_at_the_pending_turn(self):
        from tools.random_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import world
        from tools.world_probe import run
        raw,count=program(((0,65534),),turns=3)
        names=words(2,2,0)+b"Null variable\0"+words(2,0)+b"sample\0"
        self.assertTrue(raw.endswith(names))
        def script(value=14969.,pc=11,flags=bytes([0,0,255,0])):
            task=words(1,pc,0,0,1,1,3,1,1)+flags
            return (raw.removesuffix(names)+words(0,0,0)+words(2,2,0)+b"Null variable\0"+
                    words(2,bits(value))+b"sample\0"+words(1,0)+task+
                    words(0,1,5,1,count-2,2,0,1,1,12))
        def record(state=977797169,total=2,session=2):
            buf=bytearray(199)
            for delta,value in ((-68,91),(-60,0xffffffff),(0,state),(8,total),(12,session),
                                (28,45),(47,93),(127,94)):
                struct.pack_into("<I",buf,68+delta,value)
            return bytes(buf)
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            paths=[root/name for name in ("level.txt","lume.sav","stare reluată.sav","ceas.tsv")]
            def execute(data=record(),payload=script(),clock=b"1\t0\n2\t0\n",
                        status=2,profile="ci",source=raw):
                original=[level_bytes("ci"),world("ci")+data,payload,clock]
                for path,blob in zip(paths,original):
                    path.write_bytes(blob)
                if status==2:
                    result=self.cli(source,"resume-draws",profile,*paths,error=True)
                else:
                    result=run(self.binary,profile,source,"resume-draws",*paths,status=status)
                self.assertEqual([path.read_bytes() for path in paths],original)
                return result
            resumed=execute(status=0)
            self.assertEqual(resumed["random_draws"][0],[1,0,65534,30719])
            self.assertEqual((resumed["script_updates"],resumed["handler_steps"],
                              resumed["instructions"]),(2,2,22))
            self.assertFalse(resumed["clock_advanced"])
            partial=execute(clock=b"1\t0\n",status=3)
            self.assertEqual(partial["stop"]["reason"],"random_turn_unverified")
            self.assertEqual(partial["random_state"],1032206969)
            self.assertEqual(partial["random_draws"],resumed["random_draws"][:1])
            for data in (record()[:-1],record()*2):
                self.assertIn("draw_record",execute(data))
            self.assertIn("draw_ticks",execute(record(total=3)))
            self.assertIn("draw_session",execute(record(session=1)))
            self.assertIn("draw_pair",execute(record(state=0)))
            self.assertIn("draw_pair",execute(payload=script(14968.)))
            self.assertIn("draw_cursor",execute(payload=script(pc=10)))
            execute(payload=script(flags=bytes(4)))
            execute(profile="bw120")
            execute(source=program(((2,7),),turns=3)[0])
            execute(clock=b"1\t4097\n")

    def test_ci_draw_clock_replays_across_processes_and_rejects_missing_turns(self):
        from tools.random_probe import program,scene
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            clock=root/"stare inițială.tsv"
            def execute(plan,turns=1,requests=((0,65534),),stop=None):
                raw=program(requests,turns)[0]
                args=()
                if plan is not None:
                    clock.write_bytes(plan)
                    args=("--draw-state",clock)
                state=scene(self.binary,raw,level,camera,terrain,*args,status=3 if stop else 0)
                if plan is not None:
                    self.assertEqual(clock.read_bytes(),plan)
                if stop:
                    self.assertEqual(state["stop"]["reason"],stop)
                return state
            execute(None,stop="random_state_required")
            full=execute(b"2\t42\n3\t0\n",2)
            self.assertEqual(full["random_draws"],[[2,0,65534,14969],[3,0,65534,30719]])
            self.assertEqual(full["random_state"],1032206969)
            first=execute(b"2\t42\n")
            again=execute(f'2\t{first["random_state"]}\n'.encode())
            self.assertEqual(full["random_state"],again["random_state"])
            same=execute(b"2\t42\n",1,((7,7),(0,65534)))
            self.assertEqual(same["random_draws"],[[2,7,7,7],[2,0,65534,30719]])
            self.assertEqual(execute(b"2\t42\n3\t5\n",2)["random_state"],2292266302)
            self.assertEqual(execute(b"2\t34\n")["random_draws"][0][-1],4655)
            self.assertEqual(execute(b"2\t0\n")["random_state"],653787137)
            self.assertEqual(execute(b"2\t4294967295\n")["random_state"],32505856)
            for plan in (b"2\t42\n",b"2\t42\n4\t3\n"):
                partial=execute(plan,2,stop="random_turn_unverified")
                self.assertEqual(partial["random_draws"],first["random_draws"])
                self.assertEqual(partial["random_state"],first["random_state"])
            for bounds in [(-1,4),(1.5,2),(4,3),(0,65535),(0,float("inf"))]:
                state=execute(b"2\t42\n",1,[bounds],"random_interval")
                self.assertEqual((state["random_state"],state["random_draws"]),(42,[]))
            for malformed in (b"",b"0\t1\n",b"02\t1\n",b"2\t-1\n",b"2\t4294967296\n",
                              b"2\t1",b"2\t1\n2\t0\n",b"2\t1\n3\t4097\n",b"2\t1\nx"):
                clock.write_bytes(malformed)
                p=subprocess.run([self.binary,"probe-scene","ci","auto",level,camera,terrain,
                                  "--draw-state",clock,"--session=0000,dialogue"],input=program()[0],
                                 capture_output=True,timeout=4)
                self.assertEqual((p.returncode,p.stdout),(2,b""))
                self.assertIn(b"draw clock",p.stderr.lower())
                self.assertEqual(clock.read_bytes(),malformed)

    def test_ci_abode_identity_and_unheld_tail(self):
        from tools.abode_identity_probe import program,run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            paths=[Path(work)/name for name in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            for hold in (False,True):
                for shift in (False,True):
                    raw,_=program([(704.25,686.50),(1390.25,770.50)],shift,hold)
                    state=run(self.binary,"ci",raw,"probe-scene","auto",*paths,
                              "--session=0000,dialogue,empty-player,no-import,waits,trace")
                    ids=[st[2][-1][1] for call,st in zip(state["sys_attempts"],state["sys_stacks"])
                         if call[4]==23]
                    self.assertEqual(ids,[1,2,1,2,1,2,1,2] if hold else [1,2,3,3,4,5,5,6])
                    self.assertEqual(state["instructions"],104 if hold else 106)
                    self.assertEqual(state["sys_references"],[[1,2,0,1],[2,2,0,2]] if hold else [])

    def test_ci_child_wait_depends_on_predicate_and_other_runnable_task(self):
        from tools.child_wait_probe import program,scene
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            paths=[Path(work)/name for name in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            for length,request,condition,wake,instructions in (
                    (1,False,False,4,87),(1,True,False,4,98),(5,False,False,5,147),
                    (1,True,True,5,104),(2,True,True,5,118),
                    (3,True,True,6,136),(5,True,True,6,164)):
                for slots in (0,2):
                    raw,_=program(local_slots=slots,siblings=length,request=request,conditional=condition)
                    result=scene(self.binary,raw,*paths)
                    self.assertEqual(result["instructions"],instructions)
                    self.assertEqual(result["wait_updates"],[wake-3])
                    self.assertEqual([t for t,task in result["x_dispatch"] if task==2],[2,wake])
                    self.assertEqual(result["queued_tasks"],0)

    def test_bw120_six_marker_workers_yield_to_siblings_and_release_in_order(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,steps,retries in ((244,133,0),(245,228,0),(246,202,0),
                                       (247,250,2),(248,291,5)):
                raw,_=program("bw120",**CASES[case])
                state=execute(*args,raw)
                self.assertEqual(state["instructions"],steps)
                self.assertEqual(state.get("marker_waits",0),retries)
                self.assertFalse(state.get("queued_tasks"))
                expected=[1]*12 if case==246 else [1,2,3,4,5,6]+([] if case==244 else [4,5,6,1,2,3])
                self.assertEqual([old for _,_,old,new in state["sys_references"] if not new],expected)
                self.assertEqual(state["markers_created"],6)
            raw,_=program("bw120",turns=1,workers=2,siblings=3,guard=2,late=4)
            self.assertEqual(execute(*args,raw,status=3)["stop"]["reason"],"worker_wait_budget")

    def test_bw120_parent_polls_during_its_child_countdown(self):
        from tools.bw_worker_probe import program,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,retries in ((282,6),(283,11),(284,18)):
                raw=program("bw120",**CASES[case])[0]
                state=replay_clicks(*args,raw,[(i,0) for i in range(1,25)])
                self.assertEqual(state["marker_waits"],retries)
                self.assertEqual(state["wait_updates"],[17] if case==282 else [17,5])
                self.assertFalse(state.get("queued_tasks"))
                if case==284:
                    self.assertEqual(len(state["click_queries"]),32)
            # The same parent cannot borrow time from an unstarted countdown.
            raw=program("bw120",**dict(CASES[282],pause=()))[0]
            state=replay_clicks(*args,raw,[(1,0)],status=3)
            self.assertEqual(state["marker_waits"],5)
            self.assertEqual(state["stop"]["reason"],"worker_wait_budget")

    def test_bw120_placement_counter_restarts_after_reaching_threshold(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,expected in ((285,[8,13]),(286,[7,10,13,16,19])):
                raw=program("bw120",**CASES[case])[0]
                state=execute(*args,raw)
                # Worker 3 also reads all six parameters once on exit.
                reads=[call[0] for call,row in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                       if call[2]==3 and call[-1]==23 and row[1][-1]==[4,3]]
                self.assertEqual(reads[:-1],expected)
                self.assertGreater(reads[-1],expected[-1])
            for opcode in (16,7):
                source=bytearray(raw)
                pin=source.index(words(opcode,0,2,0))
                struct.pack_into("<I",source,pin-20+12,0x7fc00000)
                self.assertEqual(execute(*args,source,status=3)["stop"]["reason"],"numeric_operand")

    def test_bw120_placed_argument_survives_yield_and_releases_at_end_of_update(self):
        from tools.bw_worker_probe import program,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,waits in ((287,[3]),(288,[17,4]),(289,[17,4]),(291,[2]),(292,[17,4])):
                params=CASES[case]
                raw=program("bw120",**params)[0]
                state=replay_clicks(*args,raw,[(i,0) for i in range(1,26)])
                self.assertEqual(state["async_starts"][-1],8)
                self.assertEqual(state["wait_updates"],waits)
                self.assertFalse(state.get("queued_tasks"))
                arg=dict(state["object_globals"])[params["handoff"]]
                calls=[(call[0],call[-1],row[1]) for call,row in
                       zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[2]==8]
                tick=calls[0][0]
                self.assertEqual(calls,[(tick,445,[[6,int(params["handoff"]==i)]]) for i in (9,10)]
                                 +[(tick,23,[[4,arg]])])
                refs=[(turn,old,new) for _,turn,old,new in state["sys_references"]]
                self.assertIn((tick-1,0,arg),refs)
                self.assertIn((tick,arg,0),refs)
            state=replay_clicks(*args,program("bw120",**CASES[290])[0],[(1,0)])
            self.assertEqual(state["wait_updates"],[3])
            self.assertNotIn(8,state["async_starts"])
            raw=program("bw120",**CASES[287])[0]
            call=raw.index(words(24,1,1,8))
            for patch,reason in ((words(2,1,2,1),"start_placed_required"),
                                 (words(2,0,2,0),"start_placed_required")):
                altered=raw[:call-20]+patch+raw[call-4:]
                stopped=replay_clicks(*args,altered,[(1,0)],status=3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertNotIn(8,stopped["async_starts"])
                self.assertEqual(len(stopped["stack"]),1)
            bind=raw.rindex(words(3,1,2,11))
            altered=raw[:bind]+words(3,1,2,12)+raw[bind+16:]
            stopped=replay_clicks(*args,altered,[(1,0)],status=3)
            self.assertEqual(stopped["stop"]["reason"],"start_parameter_slot")
            self.assertEqual(stopped["stack"],[[4,7]])

    def test_bw120_click_clear_is_consumed_once_then_resamples_next_update(self):
        from tools.bw_worker_probe import program,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case in (304,305,306):
                params=CASES[case]
                data=program("bw120",**params)[0]
                empty=replay_clicks(*args,data,[(i,0) for i in range(1,33)])
                self.assertEqual(len(empty["click_clears"]),params["late"])
                self.assertTrue(all(not old for _,_,old in empty["click_clears"]))
            data=program("bw120",**CASES[304])[0]
            picked=replay_clicks(*args,data,[(5,7),(6,7),(7,8)])
            self.assertEqual([q[-1] for q in picked["click_queries"]],[7,0,0,7,0,0,8,0,0])
            self.assertEqual([q[-1] for q in picked["click_clears"]],[7,7,8])
            calls=zip(picked["sys_attempts"],picked["sys_stacks"],strict=True)
            self.assertEqual([stack[2] for call,stack in calls if call[-1]==16],
                             [[[6,v]] for v in (1,0,0,1,0,0,0,0,0)])
            partial=replay_clicks(*args,data,[(5,7)],status=3)
            self.assertEqual(partial["stop"]["reason"],"click_input_required")
            self.assertEqual(partial["dispatch_update"],6)
            # Calling before the first query or reusing the same query twice
            # must fail without consuming the caller's stack.
            clear=words(5,0,0,156)
            at=data.index(clear)
            read=data.index(words(5,0,0,16))
            for pos,why,n in ((read-20,"click_query_required",0),
                              (read,"click_clear_stack",0),(at+20,"click_query_required",1)):
                patched=data[:pos]+clear+data[pos+16:]
                state=replay_clicks(*args,patched,[(5,7)],status=3)
                self.assertEqual(state["stop"]["reason"],why)
                self.assertEqual(len(state.get("click_clears",[])),n)
                self.assertEqual(state["stack"],state["sys_stacks"][-1][1])

    def test_bw120_effect_definition_and_field_must_reference_the_same_object(self):
        from tools.bw_worker_probe import compare_objects,CASES,bits
        # The second object is defined beside its field. The first is
        # defined beside the effect and then referenced again later.
        params=CASES[302]
        state={"object_globals":[[9,7],[10,9],[11,8]],
               "placed_objects":[[7,5,111,222,0,0],[9,5,333,444,0,0]],
               "attached_fields":[[8,7,0],[10,9,0]],"field_releases":[8,10],
               "effect_commands":[[1,8,10,7,bits(.1),11]]}
        def row(tag,x,z,flag=0):
            return words(tag)+bytes(13)+words(x,z,0)+bytes([0,flag])
        def obj(x,z,key):
            return row(84,x,z)[:-2]+b"\x03"+bytes(5)+words(x,z,0,key)+bytes(12)
        first=row(110,111,222)+b"\x01"+words(75)+obj(111,222,81)
        second=row(73,333,444)+words(76)+obj(333,444,82)
        field=row(73,111,222,2)+words(75,2)
        world=first+second+field
        compare_objects(world,state,params)
        for broken in (first[1:]+second+field, first+second+field+field, first+second,
                       first+second+field[:-8]+words(76,2), first+second+field[:-9]+bytes(1)+field[-8:]):
            with self.assertRaises(ValueError):
                compare_objects(broken,state,params)

    def test_bw120_sound_commands_retain_call_order_and_position(self):
        from tools.bw_worker_probe import program,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case in range(298,304):
                params=CASES[case]
                raw=program("bw120",**params)[0]
                state=replay_clicks(*args,raw,[(i,0) for i in range(1,32)])
                calls=[(call,before,after) for call,(_,before,after) in
                       zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[2]==8]
                cue_tick,task=calls[0][0][:2]
                xyz=[x for _,x in calls[2][2]]
                self.assertEqual(len(xyz),3)
                self.assertEqual(state.get("sound_commands",[]),
                    [[cue_tick,task,k,5,*xyz,1] for k in params.get("cues",())])
                self.assertTrue(all(not after for call,_,after in calls if call[-1]==43))
                if not params.get("effect"):
                    self.assertNotIn("effect_commands",state)
                    continue
                target=dict(state["object_globals"])[params["handoff"]]
                self.assertEqual(calls[-1][0][-1],53)
                [[typ,result]]=calls[-1][2]
                self.assertEqual(typ,4)
                self.assertGreater(result,target)
                param=struct.unpack("<I",struct.pack("<f",params["effect"]))[0]
                self.assertEqual(state["effect_commands"],[[cue_tick,task,10,target,param,result]])
                refs=[(tick,old,new) for _,tick,old,new in state["sys_references"]]
                self.assertIn((cue_tick,0,result),refs)
                released=[(old,new) for tick,old,new in refs if tick==cue_tick and old]
                self.assertEqual(released[-2:],[(target,0),(result,0)])
            raw=program("bw120",**CASES[299])[0]
            sound=raw.index(words(5,0,0,43))
            effect=raw.index(words(5,0,0,53))
            for at,repl,reason in (
                (sound-100,words(2,0,1,47),"sound_cue"),
                (sound-80,words(2,0,1,4),"sound_cue"),
                (sound-20,words(2,0,6,0),"sound_flag"),
                (effect-60,words(2,0,1,11),"effect_kind"),
                (effect-40,words(2,1,2,1),"effect_target"),
                (effect-20,words(2,0,2,0x7fc00000),"effect_parameter"),
            ):
                altered=raw[:at]+repl+raw[at+16:]
                stopped=replay_clicks(*args,altered,[(1,0)],status=3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("effect_commands",stopped)
                self.assertEqual(len(stopped.get("sound_commands",[])),0 if at<sound else 3)

    def test_bw120_marker_siblings_can_wait_for_a_live_countdown(self):
        from tools.bw_worker_probe import program,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,waits in ((293,[18,4]),(294,[18,3]),(295,[20,2]),
                               (296,[19,2]),(297,[20,2])):
                params=CASES[case]
                raw=program("bw120",**params)[0]
                result=replay_clicks(*args,raw,[(i,0) for i in range(1,32)])
                self.assertEqual(result["wait_updates"],waits)
                self.assertEqual(result["marker_waits"],params["late"]+2)
                self.assertFalse(result.get("queued_tasks"))
            # The final signal can follow the last query in this update.
            from tools.bw_worker_probe import WAKE
            raw=program("bw120",**WAKE[503])[0]
            state=replay_clicks(*args,raw,[(i,0) for i in range(1,32)])
            self.assertEqual(state["instructions"],2606)
            self.assertEqual(state["wait_updates"],[20,4])
            self.assertEqual(len(state["click_queries"]),75)
            self.assertFalse(state.get("queued_tasks"))
            # The presence of a child alone cannot extend an expired wait.
            raw=program("bw120",**dict(CASES[295],pause=(2.,)))[0]
            state=replay_clicks(*args,raw,[(i,0) for i in range(1,33)],status=3)
            self.assertEqual(state["stop"]["reason"],"loop_jump")

    def test_bw120_six_marker_workers_validate_once_and_keep_separate_headings(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            angles={1:[1073886446,1073886292],3:[1084596709,1084596683],6:[1084596741,1073886344]}
            for case,steps in ((253,320),(254,503),(255,409),(256,479),(257,511),(258,511),(259,448)):
                params=CASES[case]
                source,_=program("bw120",**params)
                state=execute(*args,source)
                self.assertEqual(state["instructions"],steps)
                rounds=1+params.get("late",0)
                self.assertEqual(state["loop_updates"],2*rounds)
                self.assertEqual(state["valid_reads"],
                                 [int(bool(params.get("preset")))]*2+[1,1]*(rounds-1))
                self.assertEqual(len(state["placed_objects"]),2)
                self.assertEqual(state.get("field_releases",[]),[8,10] if params.get("attach") else [])
                if params.get("focus"):
                    self.assertEqual(len(state["placed_focus"]),2*rounds)
                    self.assertEqual([x[1] for x in state["placed_yaw"]],
                                     angles[params["focus"]])
                else:
                    self.assertNotIn("placed_yaw",state)
            # A global reference cannot replace a worker parameter, and a
            # marker cannot receive the subtype-5 heading.
            bad=bytearray(program("bw120",**CASES[257])[0])
            call=bad.index(words(5,0,0,34))
            struct.pack_into("<I",bad,call-2*20+12,1)
            self.assertEqual(execute(*args,bad,status=3)["stop"]["reason"],"worker_focus_marker")
            bad=bytearray(program("bw120",**CASES[257])[0])
            struct.pack_into("<I",bad,call-3*20+12,1)
            self.assertEqual(execute(*args,bad,status=3)["stop"]["reason"],"worker_focus_target")

    def test_bw120_six_marker_workers_release_at_end_of_turn_and_use_their_own_timers(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,steps,turn,waits,handles in (
                    (260,514,23,[17],[]),(261,343,7,[2],[]),
                    (262,562,28,[17,5],[]),(263,566,31,[17,5],[8,9]),
                    (264,424,26,[17],[]),(265,377,9,[2],[]),
                    (266,568,31,[17,5],[8,10]),(267,359,7,[2],[8,9]),(268,391,7,[2],[8,10])):
                raw,_=program("bw120",**CASES[case])
                state=execute(*args,raw)
                self.assertEqual((state["instructions"],state["dispatch_update"]),(steps,turn))
                self.assertEqual(state["wait_updates"],waits)
                self.assertEqual(state.get("field_releases",[]),handles)
                self.assertFalse(state.get("queued_tasks"))
            source=bytearray(program("bw120",**CASES[260])[0])
            first=source.index(words(21,0,2,0))
            struct.pack_into("<f",source,first-20+12,1.)
            self.assertEqual(execute(*args,source,status=3)["stop"]["reason"],"worker_wait_duration")

    def test_bw120_six_marker_workers_click_input_is_explicit_and_scoped_by_tick(self):
        from tools.bw_worker_probe import program,execute,replay_clicks,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,steps,count in ((269,550,9),(270,331,0),(271,642,12),(272,425,2),
                                     (273,572,12),(274,578,6)):
                source=program("bw120",**CASES[case])[0]
                result=replay_clicks(*args,source,[(i,0) for i in range(1,13)])
                self.assertEqual(len(result["click_queries"]),count)
                self.assertEqual(result["instructions"],steps)
            source=program("bw120",**CASES[269])[0]
            self.assertEqual(execute(*args,source,status=3)["stop"]["reason"],"click_input_required")
            partial=replay_clicks(*args,source,[(5,0)],status=3)
            self.assertEqual(partial["stop"]["reason"],"click_input_required")
            self.assertEqual(partial["dispatch_update"],6)
            for invalid in (1,9,4096):
                result=replay_clicks(*args,source,[(5,invalid)],status=3)
                self.assertEqual(result["stop"]["reason"],"click_unknown_selection")
            state=replay_clicks(*args,source,[(5,7),(6,8),(7,0)])
            replies=[row[2] for call,row in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                     if call[-1]==16]
            self.assertEqual(replies,[[[6,v]] for v in (1,0,1,0,1,0,0,0,0)])
            self.assertEqual(state["instructions"],556)
            path=root/"input.tsv"
            for bad in (b"",b"0\t0\n",b"5\t0",b"6\t7\n5\t8\n",b"5\t7\n5\t8\n",
                        b"5\t4097\n",b"1\t0\n"*2049):
                path.write_bytes(bad)
                error=self.cli(source,"probe-scene","bw120","auto",level,camera,terrain,
                               "--clicks",path,"--session=0000,dialogue,waits",error=True)
                self.assertIn("click",error)

    def test_bw120_six_marker_workers_compare_empty_slots_and_placed_handles(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case in (275,276,277):
                params=CASES[case]
                source=program("bw120",**params)[0]
                state=execute(*args,source)
                signals=[row[1][0][1] for call,row in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                         if call[2]==7 and call[-1]==445]
                expected=[int(a==b) for a,b in params["identities"]]
                self.assertEqual(signals,[0]+expected*params["late"]+[1])
            # A nonzero scalar or a marker is not a comparable placed object.
            raw=program("bw120",**CASES[275])[0]
            first=raw.rindex(words(2,0,2,0),0,raw.rindex(words(2,1,2,9)))
            for replacement in (words(2,0,2,0x3f800000),words(2,1,2,1)):
                altered=raw[:first]+replacement+raw[first+16:]
                self.assertEqual(execute(*args,altered,status=3)["stop"]["reason"],"worker_identity_operand")

    def test_bw120_poll_either_signal_then_clear_and_query_slots(self):
        from tools.bw_worker_probe import program,execute,CASES
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,rounds in ((278,0),(279,1),(280,3),(281,3)):
                source=program("bw120",**CASES[case])[0]
                state=execute(*args,source)
                replies=[row[2][0][1] for call,row in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                         if call[2]==7 and call[-1]==256]
                self.assertEqual(replies,[1,0]*rounds,case)
            raw=program("bw120",**CASES[279])[0]
            pin=raw.rindex(words(13,0,1,0))
            for offset,reason in ((-2,"dual_guard_shape"),(4,"dual_guard_clear")):
                source=bytearray(raw)
                struct.pack_into("<f",source,pin+offset*20+12,2.)
                self.assertEqual(execute(*args,source,status=3)["stop"]["reason"],reason)

    def test_bw120_attached_fields_keep_positions_and_assignment_order(self):
        from tools.bw_influence_probe import program,execute,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            points=[(540.25,4.,600.5),(561.5,2.,635.125),(582.,1.,625.)]
            for release in (False,True):
                raw,_=program("bw120",points,release=release)
                state=execute(*args,raw)
                self.assertEqual(state["attached_fields"],[[3,2,bits(1.)],[5,4,bits(1.)]])
                self.assertEqual(state["field_releases"],[3,5] if release else [])
                self.assertEqual(state["position_bindings"][0], [1,*map(bits,points[0]),bits(50.),0])
                self.assertEqual(state["sys_references"][-1][2:],[3,5])
                self.assertEqual(state["position_words"][-3:],state["position_words"][6:9])
                self.assertEqual(state["valid_reads"],[1]*5)
                self.assertFalse(state["world_loaded"])
            for opts,reason in ((dict(radius=60.),"zone_radius"),(dict(strength=2.),"attached_radius")):
                raw,_=program("bw120",points,**opts)
                self.assertEqual(execute(*args,raw,status=3)["stop"]["reason"],reason)

    def test_bw120_placed_objects_keep_independent_offsets_types_and_interaction_bits(self):
        from tools.bw_placed_probe import program,execute,bits,check_world
        import struct
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            points=[(540.25,18.,650.75),(550.25,2.,650.75)]
            def sample(flag):
                return struct.pack("<IIIBBIIIII",84712,22134,0,3,flag,722,84712,22134,45,33)
            row=[1,5,84712,22134,45]
            baseline=check_world(sample(134),[row+[0]])
            check_world(sample(150),[row+[16]],baseline)
            with self.assertRaises(ValueError):
                check_world(sample(151),[row+[16]],baseline)
            for kind,flags,types in ((5,[16,32],[8,5]),(6,[0,0],[0,9999])):
                settings=((1,0,1),(2,1,0)) if kind==5 else ()
                raw,_=program("bw120",points,subtype=kind,settings=settings)
                state=execute(*args,raw)
                self.assertEqual([o[-1] for o in state["placed_objects"]],flags)
                self.assertEqual(state["placed_commands"],[[168,1,0],[169,1,1],[168,2,1],[169,2,0]]
                                 if kind==5 else [])
                self.assertNotIn("mobile_settings",state)
                self.assertEqual([v[-1][0][1] for call,v in zip(state["sys_attempts"],state["sys_stacks"])
                                  if call[-1] in (220,221)],types*4)
                self.assertEqual(state["valid_reads"],[1]*4)
                if kind==6:
                    self.assertEqual(state["position_words"][1::3],[bits(18.),bits(2.)]*2)
                self.assertFalse(state["world_loaded"])
            for kwargs,reason in ((dict(subtype=6,settings=((1,0,0),)),"placed_setting"),
                                  (dict(subtype=7),"unsupported_object")):
                raw,_=program("bw120",points,**kwargs)
                self.assertEqual(execute(*args,raw,status=3)["stop"]["reason"],reason)

    def test_bw120_overlapping_polls_keep_callee_creation_time(self):
        from tools.bw_belief_probe import poll_program,execute
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            data=level_bytes("bw120").replace(b'"FREE"',b'"PLAYER_ONE"',1).replace(b'"FREE"',b'"NEUTRAL"')
            level.write_bytes(data+b'SET_TOWN_BELIEF(7, "PLAYER_ONE", 9.0)\nSET_TOWN_BELIEF(0, "NEUTRAL", 0.25)\n')
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for idx,begin,overlap,lead,stop,wake,steps in (
                    (1,5,2,0,5,[8,93,99,107],928),(1,5,1,1,5,[8,92,98,107],924),
                    (0,1,1,2,5,[5,88,94,103],919),(1,4,3,0,22,[8,93,116,207],1478)):
                raw,_=poll_program("bw120",level,index=idx,begin=begin,stop_after=stop,overlap=overlap,lead=lead)
                state=execute(*args,raw)
                self.assertEqual(state["instructions"],steps)
                self.assertEqual(state["wait_updates"],[99,85-lead]+([100] if stop>10 else []))
                self.assertEqual([r[0] for r in state["presentation_commands"]],wake)
                self.assertFalse(state.get("queued_tasks"))

    def test_bw120_town_belief_follows_town_handles_and_nested_polling_time(self):
        from tools.bw_belief_probe import program,poll_program,execute,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            args=(self.binary,level,camera,terrain)
            data=level_bytes("bw120").replace(b'"FREE"',b'"PLAYER_ONE"',1).replace(b'"FREE"',b'"NEUTRAL"')
            extra=b'SET_TOWN_BELIEF(7, "PLAYER_ONE", 9.0)\nSET_TOWN_BELIEF(0, "NEUTRAL", 0.25)\n'
            level.write_bytes(data+extra)
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            raw,_=program("bw120",level,change=((2,1,1.5),(1,1,1.25)))
            state=execute(*args,raw)
            self.assertEqual(state["town_beliefs"][:4],[
                [2,7,0,247,bits(.5)],[2,7,1,247,bits(9.)],[2,0,0,247,bits(.25)],[2,0,1,247,0]])
            self.assertEqual(state["town_beliefs"][4:6],[[2,0,1,325,bits(.375)],[2,7,1,325,bits(10.)]])
            self.assertEqual(state["town_beliefs"][-1],[3,0,1,247,bits(.5625)])
            for idx,start,stop,signals,steps in (
                    (0,1,5,[7,104],573),(1,5,5,[11,108],576),(0,2,105,[108,206],1291)):
                raw,_=poll_program("bw120",level,index=idx,begin=start,stop_after=stop)
                state=execute(*args,raw)
                self.assertEqual(state["instructions"],steps)
                self.assertEqual(state["wait_updates"],[100]*(2 if stop>100 else 1))
                self.assertEqual(state["presentation_commands"],[[signals[0],445,1],[signals[1],445,0]])
                self.assertEqual(state["town_beliefs"][-1],[signals[1],0 if idx else 7,1,247,0])
                self.assertEqual(sum(r[3]==325 for r in state["town_beliefs"]),int(idx==0))
                self.assertFalse(state["world_loaded"])
            for opts,reason in ((dict(players=(2,)),"belief_player"),
                                (dict(change=((1,1,-1.),)),"belief_factor"),
                                (dict(change=((2,1,3.),)),"belief_factor"),
                                ({},"belief_initial_required")):
                if not opts:
                    level.write_bytes(data)
                raw,_=program("bw120",level,**opts)
                self.assertEqual(execute(*args,raw,status=3)["stop"]["reason"],reason)

    def test_bw120_timed_callees_use_local_deadlines_and_reactivate_callers_in_order(self):
        from tools.bw_wait_probe import execute
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for i,(expected,turns) in enumerate(((341,[6,86]),(381,[6,6,6,91,92,93]),
                    (386,[3,3,3,3,4,88,89,90]),(392,[6,6,6,6,7,91,92,93]))):
                _,report=execute(self.binary,level,camera,terrain,i)
                self.assertEqual(report["instructions"],expected)
                self.assertEqual(report["calls"],2 if i else 0)
                self.assertEqual(report["wait_updates"],[85 if i else 80])
                self.assertEqual([r[0] for r in report["presentation_commands"]],turns)
                self.assertFalse(report.get("queued_tasks"))
            _,report=execute(self.binary,level,camera,terrain,3,seconds=35,status=3)
            self.assertEqual(report["stop"]["reason"],"wait_duration")
            self.assertNotIn("wait_updates",report)

    def test_bw120_positive_guard_restarts_only_the_waiting_task_clock(self):
        from tools.bw_wait_probe import program
        from tools.camera_flight_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def probe(raw,status=0):
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,waits,trace",status=status)
            for turns in (1,5):
                raw,_=program("bw120",turns,nested=True,guarded=True)
                result=probe(raw)
                shift=turns-5
                self.assertEqual(result["wait_updates"],[85,35,31])
                self.assertEqual([row[0] for row in result["presentation_commands"]],
                                 [t+shift for t in (6,6,6,91,159,194,198,229,230,231)])
                self.assertEqual(result["instructions"],807+2*shift)
                self.assertFalse(result["clock_advanced"])
                self.assertFalse(result.get("queued_tasks"))
            changed=raw.replace(words(2,0,2,bits(3.5)),words(2,0,2,bits(3.25)),1)
            rejected=probe(changed,3)
            self.assertEqual(rejected["stop"]["reason"],"wait_duration")
            self.assertEqual(rejected["wait_updates"],[85])
            first,_=program("bw120",5,nested=True,seconds=3.5)
            self.assertEqual(probe(first,3)["stop"]["reason"],"wait_duration")
            repeated,_=program("bw120",5,nested=True,guarded=True,repeated=True)
            strict=probe(repeated,3)
            self.assertEqual(strict["stop"]["reason"],"wait_context")
            self.assertEqual(strict["wait_updates"],[85,35,31]+[35]*29)
            self.assertEqual(strict["instructions"],4915)

    def test_bw120_camera_flight_requires_clock_and_retains_initial_pose(self):
        from tools.camera_flight_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        raw,_=program("bw120",2,3,compact=True)
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,clock=(root/name for name in ("level.txt","pose.edt","ground.lnd","timp.tsv"))
            pose=root/"start.bin"
            pose.write_bytes(words(*[bits(float(i)) for i in range(6)]))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(data,status):
                extra=()
                if data:
                    clock.write_bytes(data)
                    extra=("--camera-time",clock,pose)
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           *extra,"--session=0000,dialogue,trace",status=status)
            self.assertEqual(execute(None,3)["stop"]["reason"],"camera_initial_required")
            for gaps in (b"1\t10\n3\t2000\n",b"1\t0\n2\t1000\n3\t1999\n"):
                incomplete=execute(gaps,3)
                self.assertEqual(incomplete["stop"]["reason"],"camera_clock_required")
                self.assertFalse(incomplete["camera_motion_finished"])
            state=execute(b"1\t0\n2\t1000\n3\t2000\n",0)
            self.assertEqual(state["camera_commands"][0],[1,bits(540.),bits(20.),bits(650.)])
            self.assertEqual(state["camera_moves"][0][:3],[2,3,2000])
            reads=state["camera_reads"]
            self.assertEqual(reads[:6],reads[6:12])
            self.assertEqual(reads[12:18],list(map(bits,(540.,20.,650.,552.,15.,653.))))
            self.assertEqual(reads[18],bits(540.+28.*.6875))
            self.assertEqual(reads[-6:],list(map(bits,(568.,15.,674.,565.,10.,665.))))
            self.assertEqual(state["camera_motion_finished"],1)
            self.assertFalse(state["clock_advanced"])
            precise=execute(f"seconds-bits\n1\t0\n2\t{bits(1.00045)}\n3\t{bits(2.)}\n".encode(),0)
            self.assertNotEqual(precise["camera_reads"][18],reads[18])
            self.assertEqual(precise["camera_reads"][-6:],reads[-6:])
            self.assertFalse(precise["clock_advanced"])
            for bad in (b"1\t10\n1\t1000\n",b"1\t10\n2\t0\n",b"1 0\n",b"2\t24001\n",
                        b"seconds-bits\n",b"seconds-bits\n1\t2147483648\n",
                        b"seconds-bits\n1\t2143289344\n",b"seconds-bits\n1\t2139095040\n"):
                clock.write_bytes(bad)
                error=self.cli(raw,"probe-scene","bw120","auto",level,camera,terrain,
                               "--camera-time",clock,pose,"--session=0000,dialogue",error=True)
                self.assertIn("camera",error)

    def test_bw120_camera_retarget_preserves_velocity_and_requires_both_clocks(self):
        from sdk.markers import autorun
        from tools.camera_flight_probe import program,bits,scalar
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run

        def commands(seconds,target):
            route=((0.,0.,0.),(3.,3.,3.),*target)
            raw,count=program("bw120",seconds,3,route=route)
            return [row[:4] for row in struct.iter_unpack("<5I",raw[16:16+20*count])]

        def control(seconds=10,*,incomplete=False):
            base=commands(24,((24.,0.,0.),(3.,3.,-21.)))
            following=commands(seconds,((40.,0.,0.),(3.,3.,3.)))
            # Insert the second pair and its immediate reads after the first timed sample.
            at=[i for i,op in enumerate(base) if op[:2]==(25,1)][2]
            start=following.index((5,0,0,3))-7
            stop=following.index((5,0,0,4))
            second=following[start:stop if incomplete else stop+9]
            base[at:at]=second
            for pc in (0,len(base)-3):
                op,mode,kind,target=base[pc]
                base[pc]=(op,mode,kind,target+len(second))
            return autorun(7,b"".join(words(*op,i+1) for i,op in enumerate(base)))

        first=f"seconds-bits\n1\t{bits(12.)}\n"
        second=f"retarget\n1\t{bits(5.)}\n2\t{bits(10.)}\n"
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,clock,pose=(root/name for name in ("level.txt","pose.edt","ground.lnd","t.tsv","pose"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            pose.write_bytes(words(*range(6)))
            args=("probe-scene","auto",level,camera,terrain,"--camera-time",clock,pose,"--session=0000,dialogue,trace")
            def execute(text,raw,status=3):
                clock.write_text(text)
                return run(self.binary,"bw120",raw,*args,status=status)
            state=execute(first+second,control(),0)
            self.assertEqual([m[:3] for m in state["camera_moves"]],
                             [[2,3,24000],[2,4,24000],[3,3,10000],[3,4,10000]])
            self.assertEqual(state["camera_clock_samples"],3)
            self.assertTrue(state["camera_motion_finished"])
            values=list(map(scalar,state["camera_reads"]))
            self.assertEqual(values[12:18],values[18:24])
            # At 12 s the position and focus speeds are +1.5 and -1.5.
            # At 5 s they contribute opposite displacements of 0.9375.
            self.assertAlmostEqual(values[24],33.59375,delta=.0005)
            self.assertAlmostEqual(values[29],-3.09375,delta=.0005)
            self.assertEqual(values[30:], [40.,0.,0.,3.,3.,3.])
            for data,raw,reason in (
                (first,control(),"camera_move_order"),
                (first+second,control(9),"camera_move_duration"),
                (first+second,control(incomplete=True),"camera_move_order"),
                (f"seconds-bits\n1\t{bits(24.)}\n"+second,control(),"camera_clock_required"),
                (first+second.replace(str(bits(10.)),str(bits(9.))),control(),"camera_clock_required")):
                stopped=execute(data,raw)
                self.assertEqual(stopped["stop"]["reason"],reason)
                if reason!="camera_clock_required":
                    self.assertEqual(len(stopped["camera_moves"]),2)
            for text in (first+"retarget\n",first+second+second,first+second.replace(str(bits(10.)),str(bits(11.))),
                         first+second.replace(str(bits(10.)),str(bits(4.))),"1\t12000\n"+second):
                clock.write_text(text)
                error=self.cli(control(),args[0],"bw120",*args[1:],error=True)
                self.assertIn("camera",error)

    def test_bw120_resident_motion_uses_fixed_steps_and_preserves_failed_arguments(self):
        from tools.resident_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(*motion,samples=26,status=0,rates=()):
                raw,_=program("bw120",motion=motion,samples=samples,rates=rates)
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            order=(1,3.,4.,17.5,0.)
            side=(2,2.5,-1.75,0.,0.)
            early=execute(order,side,samples=1)
            self.assertEqual(early["resident_arrivals"],[])
            self.assertEqual(early["resident_motion"][:2],[[4,1,3540582+775,4264755+1038,0],
                                                           [4,2,3638886+1208,4264755-841,0]])
            state=execute(order,side)
            self.assertEqual(state["resident_arrivals"],[[16,2,3655270,4253286],[28,1,3560243,4290969]])
            self.assertEqual(state["resident_motion"][-1],[28,1,3560243,4290969,bits(17.5)])
            self.assertEqual(len(state["resident_motion"]),38)
            self.assertFalse(state["clock_advanced"])
            scaled=execute(order,side,samples=1,rates=(.15,.275))
            self.assertEqual(scaled["resident_rates"][:6],[[3,1,21,1311],[3,1,22,983],
                                                          [3,1,21,983],[3,2,21,1475],
                                                          [3,2,22,1802],[3,2,21,1802]])
            self.assertEqual(scaled["resident_motion"][1],[4,2,3638886+1471,4264755-1023,0])
            self.assertEqual(scaled["resident_rates"][-2:],[[4,1,21,983],[4,2,21,1802]])
            for value in (0.,.35):
                result=execute(order,rates=(value,),status=3)
                self.assertEqual(result["stop"]["reason"],"resident_rate")
                self.assertEqual(result["stack"],[[1,11],[4,1],[2,bits(value)]])
                self.assertEqual(result["resident_rates"],[[3,1,21,1311]])
            for dx,speed,cause in [(4.,1.,"resident_speed"),(0.,0.,"resident_path_unverified"),
                                   (60.,0.,"resident_path_unverified"),(-900.,0.,"resident_destination")]:
                result=execute((1,dx,0.,0.,speed),status=3)
                self.assertEqual(result["stop"]["reason"],cause)
                self.assertEqual(result["stack"],[[4,1],[3,bits(540.25+dx)],[3,0],
                                                  [3,bits(650.75)],[2,bits(speed)]])
                self.assertNotIn("resident_motion",result)
            repeated=execute(order,order,status=3)
            self.assertEqual(repeated["stop"]["reason"],"resident_repeat")
            self.assertEqual(repeated["resident_motion"],[])

    def test_bw120_arrived_speaker_restarts_and_changes_walk_only_after_the_order(self):
        from tools.bw_departure_probe import case
        from tools.resident_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(i,status=0,**changes):
                opts=case(i)
                order=list(opts["departure"])
                for name,value in changes.items():
                    order[("wait","destination","rate").index(name)]=value
                opts["departure"]=order
                raw,_=program("bw120",**opts)
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            a,b=execute(553),execute(554)
            self.assertEqual(a["resident_arrivals"],[[28,3,3756851,4290969],[64,3,3796172,4264755]])
            self.assertEqual(b["resident_motion"],a["resident_motion"])
            self.assertEqual(a["resident_routes"],[[40,3,385,0,0,24]])
            self.assertEqual(b["resident_routes"],[[40,3,385,3796172,4264755,24]])
            self.assertEqual(b["resident_rates"][-6:],[[40,3,21,1310],[40,3,22,1966],[40,3,21,1966],
                                                      [40,3,21,1966],[41,3,21,1966],[75,3,21,1966]])
            heights=[out[1][1] for call,(_,_,out) in zip(b["sys_attempts"],b["sys_stacks"])
                     if call[0]==40 and call[-1]==23]
            self.assertEqual(heights,[bits(17.5),bits(17.5),0])
            self.assertEqual(execute(555)["resident_routes"],[[40,3,427,0,0,35]])
            self.assertEqual(execute(556)["resident_routes"],[[40,3,379,4051763,4264755,35]])
            for control in (dict(wait=2),dict(rate=.25)):
                error=execute(553,3,**control)
                self.assertEqual(error["stop"]["reason"],"resident_rate_timing")
                self.assertEqual(error["stack"],[[1,11],[4,3],[2,bits(control.get("rate",.3))]])
                self.assertNotIn("resident_routes",error)
            error=execute(553,3,destination=(740.,0.,650.75))
            self.assertEqual(error["stop"]["reason"],"resident_path_unverified")
            self.assertEqual(error["resident_arrivals"],a["resident_arrivals"][:1])
            self.assertNotIn("resident_routes",error)

    def test_bw120_redirect_keeps_the_goal_and_resets_the_motion(self):
        from tools.bw_departure_probe import case
        from tools.bw_redirect_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(status=0,**changes):
                opts=case(556)
                args=dict(rate=.6,position=(580.25,0.,650.75),target=opts["departure"][1])
                raw,_=program("bw120",**(args|changes),**opts)
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            for rate,stride,duration in ((.3,1966,127),(.6,3932,63)):
                state=execute(rate=rate)
                self.assertEqual(state["resident_arrivals"],[[28,3,3756851,4290969],[72+duration,3,4051763,4264755]])
                self.assertEqual(state["resident_routes"],[[72,3,385,4051763,4264755,duration]])
                reads=[v[-1] for v in state["resident_rates"] if v[0]==72]
                self.assertEqual(reads,[1966,1966]+[stride]*5)
            for changes,stop in ((dict(rate=.5),"resident_rate"),(dict(action=379),"resident_redirect_action"),
                    (dict(position=(580.25,11.,650.75)),"resident_reposition_height"),
                    (dict(target=(619.,0.,650.75)),"resident_redirect_target"),
                    (dict(speed=1.),"resident_speed")):
                state=execute(3,**changes)
                self.assertEqual(state["stop"]["reason"],stop)
                self.assertEqual(state["resident_routes"],[[40,3,379,4051763,4264755,32]])
                self.assertEqual(state["resident_arrivals"],[[28,3,3756851,4290969]])

    def test_bw120_fade_completion_uses_stepwise_float_rounding(self):
        from tools.fade_probe import execute,program,bits,DETAIL
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case,steps in enumerate((702,590,450)):
                raw,report=execute(self.binary,level,camera,terrain,case)
                self.assertEqual(report["instructions"],steps)
                self.assertFalse(report["clock_advanced"])
            def partial(raw,reason):
                result=run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue",status=3)
                self.assertEqual(result["stop"]["reason"],reason)
                return result
            missing=program("bw120",transition=(1,12,2))[0]
            self.assertNotIn("detail_modes",partial(missing,"detail_mode_target"))
            invalid=program("bw120",detail=DETAIL,transition=(1,11,2))[0]
            result=partial(invalid,"fade_duration")
            self.assertEqual(result["stack"],[[2,bits(11.)]])
            self.assertEqual(result["fade_commands"],[[3,241,0]])
            self.assertEqual(result["fade_alpha_word"],bits(255.))

    def test_bw120_detail_commands_require_live_residents_and_typed_flags(self):
        from tools.resident_detail_probe import execute
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            for case in range(4):
                raw,report=execute(self.binary,level,camera,terrain,case)
                self.assertFalse(report["world_loaded"])
                self.assertEqual(len(report["resident_reads"]),8)
            raw,_=execute(self.binary,level,camera,terrain,0)
            for old,new,reason in (
                (words(2,0,6,1,81),words(2,0,1,1,81),"detail_operands"),
                (words(2,1,2,3,82),words(2,0,4,0,82),"detail_resident_required"),
                (words(5,0,0,290,83),words(5,0,0,349,83),"detail_mode_unverified"),
                (words(5,0,0,290,83),words(5,0,0,348,83),"unbound_sys")):
                self.assertEqual(raw.count(old),1)
                result=run(self.binary,"bw120",raw.replace(old,new),"probe-scene","auto",
                           level,camera,terrain,"--session=0000,dialogue",status=3)
                self.assertEqual(result["stop"]["reason"],reason)
                self.assertNotIn("detail_commands",result)
                self.assertEqual(len(result["stack"]),2)

    def test_ci_presentation_requires_camera_scope_and_paired_transitions(self):
        from tools.ci_presentation_probe import program,run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            raw=program(394)[0]
            state=execute(raw)
            self.assertEqual(state["presentation_commands"],[[2,29,1],[14,29,0],[16,29,1],[24,29,0]])
            self.assertEqual(state["speed_events"],["begin","end"])
            self.assertEqual(state["widescreen"],0)
            raw=program(393)[0]
            flag=raw.index(words(2,1,6,1))
            off=raw.index(words(2,1,6,0))
            for at,new,reason in (
                (flag,words(2,1,1,1),"presentation_boolean"),
                (flag,words(2,1,6,0),"widescreen_not_active"),
                (off,words(2,1,6,1),"widescreen_owner"),
                (off,words(5,1,0,123),"widescreen_still_active"),
                (off,words(5,1,0,28),"speed_still_owned")):
                stopped=execute(raw[:at]+new+raw[at+16:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])

    def test_ci_visibility_is_ordered_and_rejects_unmeasured_switches(self):
        from tools.ci_visibility_probe import program,run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            for number,final in ((395,1),(396,0)):
                state=execute(program(number)[0])
                self.assertEqual(state["influence_visible"],final)
                self.assertEqual(state["presentation_commands"],
                                 [[2,29,1],[2,319,31+final],[2,319,32-final],[2,29,0]])
                self.assertEqual([row[1::2] for row in state["detail_commands"]],
                                 [[slot,flag] for flag in (1,0) for slot in (3,1,2)])
                self.assertEqual(state["resident_detail"],[[1,0],[2,0],[3,0]])
            raw=program(395)[0]
            key=raw.index(words(2,1,1,32))
            for at,new,reason in (
                (key,words(2,1,1,33),"unsupported_presentation_switch"),
                (key,words(2,1,6,1),"influence_operand"),
                (key+40,words(2,1,1,1),"detail_operands"),
                (key+80,words(5,1,0,290),"unbound_sys")):
                stopped=execute(raw[:at]+new+raw[at+16:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("detail_commands",stopped)
                if at==key:
                    self.assertNotIn("influence_visible",stopped)
                else:
                    self.assertEqual(stopped["influence_visible"],0)

    def test_ci_animation_commits_per_resident_and_rejects_bad_requests(self):
        from tools.ci_animation_probe import program,run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            base=execute(program(397)[0])
            self.assertNotIn("resident_clips",base)
            raw=program(398)[0]
            state=execute(raw)
            self.assertEqual(state["clip_commands"],[[2,1,371],[2,3,403]])
            self.assertEqual(state["resident_clips"],[[1,371,-2],[3,403,-2]])
            self.assertEqual(state["position_words"],base["position_words"])
            self.assertEqual(execute(program(400)[0])["resident_clips"],[[1,371,-1],[3,403,-1]])
            key=raw.index(words(2,1,1,371))
            for at,new,reason in (
                (key,words(2,1,1,403),"unsupported_resident_clip"),
                (key,words(2,1,6,1),"animation_operands"),
                (key+20,words(2,1,2,0),"unsupported_animation_loop")):
                stopped=execute(raw[:at]+new+raw[at+16:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("resident_clips",stopped)

    def test_ci_transition_wait_reversal_and_missing_clock(self):
        from tools.ci_transition_probe import program
        from tools.world_probe import run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,clock=(root/name for name in ("local.txt","pose.edt","ground.lnd","clock.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(number,times,status=0):
                args=[]
                if times is not None:
                    clock.write_bytes(b"0\t1000\n"+b"".join(f"{i}\t{v}\n".encode() for i,v in times))
                    args=["--ci-transition",clock]
                return run(self.binary,"ci",program(number)[0],"probe-scene","auto",level,camera,terrain,
                           *args,"--session=0000,dialogue,trace",status=status)
            done=execute(405,[(3,100),(4,1099),(5,1100)])
            self.assertEqual(done["widescreen_queries"],[[3,0],[4,0],[5,1],[5,0]])
            for times in (None,[(3,100),(5,1100)]):
                pending=execute(405,times,3)
                self.assertEqual(pending["stop"]["reason"],"widescreen_clock_required")
                self.assertEqual(pending["widescreen_queries"],[[3,0]])
                self.assertEqual(pending["stack"],[])
            times=[(i,40*(i-2)) for i in range(2,38)]
            times[-1]=(37,1440)
            reversal=execute(401,times)
            self.assertEqual([row[1] for row in reversal["widescreen_queries"]],[0]*35+[1])
            for malformed in (b"",b"0\t100\n",b"1\t0\n2\t0\n",b"0\t1\n1\t2\n1\t3\n",
                              b"0\t1\n1\t8\n2\t7\n",b"0\t2\n2\t-1\n"):
                clock.write_bytes(malformed)
                self.assertIn("widescreen",self.cli(program(405)[0],"probe-scene","ci","auto",
                              level,camera,terrain,"--ci-transition",clock,"--session=0000,dialogue,trace",error=True))

    def test_bw120_presentation_order_and_tracing(self):
        from tools.presentation_probe import program,run
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(raw,flags=",trace",status=0):
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue"+flags,status=status)
            for case in range(2):
                data=program(case)[0]
                state=execute(data)
                self.assertEqual(state["presentation_commands"],[[2,445,case],[2,32,1],[3,32,0]])
                self.assertEqual(state["alignment_music_enabled"],case)
                self.assertEqual(state["widescreen"],0)
                self.assertEqual(state["instructions"],24)
                calls=state.pop("sys_attempts")
                stacks=state.pop("sys_stacks")
                self.assertEqual(state.pop("sys_references"),[])
                self.assertEqual(len(calls),len(stacks))
                self.assertEqual(stacks[0],["returned",[[6,case]],[]])
                self.assertEqual([x[-1] for x in calls[1:3]],[120,30] if case else [30,120])
                self.assertEqual(state,execute(data,""))
                with_music=execute(program(case,True)[0])
                self.assertEqual(with_music["presentation_commands"],
                                 [[2,445,case],[2,32,1],[2,44,53+case],[3,32,0],[3,45,0]])
                self.assertEqual(with_music["music_request"],0)
                self.assertEqual(with_music["instructions"],27)
                missing=program(case,True)[0].replace(words(2,0,1,53+case,12),words(2,0,1,55,12))
                stop=execute(missing,status=3)
                self.assertEqual(stop["stop"]["reason"],"music_track_unverified")
                self.assertNotIn("music_request",stop)
            for old,new,stop in [(words(2,0,6,1,3),words(2,0,1,1,3),"presentation_boolean"),
                                 (words(5,0,0,445,4),words(5,0,0,32,4),"widescreen_control_required"),
                                 (words(2,0,6,0,13),words(2,0,6,1,13),"widescreen_owner")]:
                self.assertIn(old,data)
                self.assertEqual(execute(data.replace(old,new,1),status=3)["stop"]["reason"],stop)

    def test_ci_placed_from_marker_reuses_filtered_ground_and_preserves_local_ownership(self):
        from tools.ci_placed_probe import program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            # At (777.5, 740) two vertices of heights 2 and 4 contribute.
            # Remove the first before weighting the second by 1/4.
            land=landscape()
            land[4]=0
            land[4+33*4]=1
            base=1072
            struct.pack_into("<ffII",land,base+2316,640,640,4,4)
            for u in range(16):
                for v in range(16):
                    land[base+8*(u*17+v)+4]=4 if u==13 else 2
            terrain.write_bytes(land)
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            raw=program(316)[0]
            markers=execute(raw)
            literals=execute(program(318)[0])
            self.assertEqual(markers["placement_positions"],literals["placement_positions"][2:4][::-1])
            self.assertEqual(markers["placement_positions"][1],[bits(777.5),bits(.67),bits(740.)])
            self.assertEqual(markers["placement_changes"],[[0,3],[0,4],[4,0],[3,0]])
            self.assertEqual(markers["valid_reads"],[1]*8)
            pushes=[v for batch in stack_events(markers).values() for op,v,*tag in batch
                    if op=="PUSH" and tag==[1]]
            self.assertEqual(pushes,[8,7]*8)
            for old,new,reason in (
                (words(2,1,7,bits(3.)),words(2,1,7,bits(4.)),"local_target"),
                (words(2,2,7,bits(1.)),words(2,2,7,bits(4.)),"placement_source_marker"),
                (words(2,2,7,bits(1.)),words(2,2,7,bits(2.)),"placement_duplicate"),
                (words(2,1,1,7),words(2,1,1,6),"reference_index"),
            ):
                self.assertIn(old,raw)
                state=execute(raw.replace(old,new,1),3)
                self.assertEqual(state["stop"]["reason"],reason)
                self.assertLessEqual(len(state.get("placement_cells",[])),1)

    def test_ci_marker_offsets_are_saved_relative_to_the_filtered_surface(self):
        from tools.relative_probe import bits,check_offsets,program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        def single(v):
            return struct.unpack("<f",struct.pack("<f",v))[0]
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            def execute(number,block,altitude):
                land=landscape()
                land[4]=0
                land[4+33*block]=1
                base=1072
                for u in range(16):
                    for v in range(16):
                        land[base+8*(u*17+v)+4]=altitude(u,v)
                struct.pack_into("<ffII",land,base+2316,block*160,block*160,block,block)
                terrain.write_bytes(land)
                return run(self.binary,"ci",program(number)[0],"probe-scene","auto",
                           level,camera,terrain,"--session=0000,dialogue,empty-player,no-import,waits,trace,markers")
            coast=execute(314,3,lambda u,v: 3 if v==13 else 4)
            self.assertEqual([r[3] for r in coast["marker_offsets"][:2]],
                             [bits(18.5-single(3*single(.67))),bits(20.5-single(.67))])
            high=execute(310,4,lambda u,v: 150)
            surface=single(150*single(.67))
            rows=[row for call,row in zip(high["sys_attempts"],high["sys_stacks"],strict=True)
                  if call[-1]==130]
            requested=rows[0][2][-2][1]
            y=struct.unpack("<f",words(requested))[0]
            self.assertEqual(high["marker_offsets"][3][-1],bits(y-surface))
            observed=high["position_words"][-8]
            self.assertNotEqual(observed,requested)
            self.assertEqual(observed,bits(surface+single(y-surface)))
            a,b=(words(124)+bytes(13)+words(*row[1:]) for row in high["marker_offsets"][:2])
            self.assertEqual(check_offsets(high,a+b),2)
            for broken in (a+b+a,a+b[:-1],a+b[1:]):
                with self.assertRaises(ValueError):
                    check_offsets(high,broken)

    def test_ci_relative_marker_keeps_tag_and_handle_and_rejects_bad_vectors(self):
        from tools.relative_probe import CASES,ARRAYS,ANGLES,FULL_TURN,program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number in CASES:
                state=execute(program(number)[0])
                if number in (310,311):
                    self.assertEqual(state["instructions"],91)
                    self.assertEqual(state["object_globals"],[[1,1],[2,2]])
                    self.assertEqual({k:len(v) for k,v in stack_events(state).items()},{2:77,3:15})
                    released=(3,4,5) if number==310 else (4,5,3)
                    self.assertEqual([row[1:] for row in state["sys_references"][-3:]],
                                     [[3,key,0] for key in released])
                    continue
                self.assertEqual(state["instructions"],96)
                self.assertEqual(state["object_globals"],[[1,1],[2,2],[3,4],[4,5]])
                self.assertEqual({k:len(v) for k,v in stack_events(state).items()},{2:92,3:13})
                self.assertEqual(state["sys_references"][-1][1:],[3,3,0])
                if number==307:
                    values=[row[2][-3:] for call,row in
                            zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[-1]==130]
                    self.assertEqual(len(values),3)
                    self.assertEqual(values[0][1],[3,bits(20.)])
                    self.assertEqual(values[0][2],[3,bits(685.)])
            for case,(_,_,radius) in ARRAYS.items():
                raw=program(case)[0]
                state=execute(raw)
                self.assertEqual(state["instructions"],319 if case==476 else 320)
                self.assertEqual(state["object_globals"],[[1,1],[2,2]])
                self.assertEqual({k:len(v) for k,v in stack_events(state).items()},{2:378,3:70})
                refs=list(range(3,17))
                angles=FULL_TURN if case==476 else ANGLES
                args=[[[2,bits(radius if i<8 else float(2*i+1))],[2,bits(angle)]]
                      for i,angle in enumerate(angles)]
                if case==475:
                    refs.reverse()
                    args.reverse()
                self.assertEqual([old for _,_,old,new in state["sys_references"] if not new],refs)
                self.assertEqual([row[1][-2:] for call,row in
                                  zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[-1]==130],args)
            raw=program(474)[0]
            slot=raw.index(words(2,1,7,bits(5.)))
            source=raw.index(words(2,2,7,bits(19.)))
            for at,value in ((slot-20,14.),(slot-20,-1.),(slot-20,1.5),(source,5.),(source,6.),(source,2.)):
                altered=bytearray(raw)
                struct.pack_into("<I",altered,at+12,bits(value))
                self.assertEqual(execute(altered,3)["stop"]["reason"],"reference_index")
            array=program(311)[0]
            slot=array.index(words(2,1,7,bits(5.)))
            for value in (3.,.5):
                bad=array[:slot-20]+words(2,1,2,bits(value))+array[slot-4:]
                self.assertEqual(execute(bad,3)["stop"]["reason"],"reference_index")
            raw=program(307)[0]
            service=raw.index(words(5,1,0,130))
            for offset,op,reason in (
                (1,words(2,1,2,bits(181.)),"relative_parameters"),
                (2,words(2,1,2,bits(-1.)),"relative_parameters"),
                (4,words(2,2,7,bits(1.)),"relative_direction"),
                (12,words(2,1,2,bits(1.)),"reference_index"),
            ):
                pos=service-offset*20
                stopped=execute(raw[:pos]+op+raw[pos+16:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                if reason.startswith("relative"):
                    self.assertEqual(len(stopped["stack"]),12)
                    self.assertEqual(stopped["sys_stacks"][-1][1],stopped["stack"])

    def test_ci_signed_feature_bearing_preserves_the_global_reference(self):
        from tools.ci_feature_offset_probe import program,record
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=3):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace,markers",status=status)
            for number in (597,598):
                raw,count=program(number)
                state=execute(raw,0)
                self.assertEqual(state["instructions"],count+1)
                self.assertTrue(state["completed"])
                self.assertEqual(sum(map(len,stack_events(state).values())),61 if number==597 else 68)
                before=state["sys_stacks"][4][1]
                self.assertEqual(before[:6],[[2,0],[7,bits(2.)],[2,bits(-90.)],[2,bits(.8)],[1,3],[1,95]])
                self.assertEqual(state["sys_stacks"][3][2],before)
                self.assertEqual(state["sys_stacks"][4][2],before[:2]+[[4,3]])
                self.assertEqual(state["feature_angles"],[[3,bits(-1.5707963267948966)]])
                changed=int(number==598)
                height=bits(-3.) if changed else 0
                self.assertEqual(state["oriented_feature"],[3,bits(.8),height,height,changed,changed])
                self.assertEqual(state["sys_stacks"][-1][2],[[2,height]])
                cell=state["feature_cells"][0]
                self.assertEqual(cell[0],3)
                # Controlled record on flat ground. Check both flag words,
                # the repeated position, the offset and the two transforms.
                point=words(*cell[1:])
                blob=words(31,116,0,0)+bytes(1)+words(0x40000000+(changed<<27))
                blob+=point+words(height)+bytes([3,changed<<6])+bytes(4)+point
                blob+=words(0,51,bits(1.),bits(.8),state["feature_angles"][0][1],0,0)
                blob+=bytes([8])+words(bits(1.),0,0)
                def read(data):
                    return record(data,cell,state["feature_angles"][0],state["oriented_feature"])
                self.assertEqual(read(blob),(31,51))
                for offset in (-1,8,13,18,38,42):
                    bad=bytearray(blob)
                    bad[21+offset]^=64 if offset==13 else 1
                    with self.assertRaises(ValueError):
                        read(bad)
                with self.assertRaises(ValueError):
                    read(blob*2)
            sign=raw.index(words(7,1,2,0))
            for delta,field,value in (
                    (-1,3,bits(89.)),(0,2,1),(1,3,bits(.7)),(2,3,8),(3,3,59),
                    (4,3,bits(1.)),(5,3,24),(6,3,24),(7,1,1),(8,3,25),
                    (9,3,bits(1.)),(11,3,2),(14,3,bits(4.)),(15,0,6),(16,3,18),
                    (17,3,0),(18,3,bits(1.)),(19,3,418),(20,3,1),(22,3,291)):
                with self.subTest(delta=delta):
                    at=sign+delta*20+field*4
                    failed=execute(raw[:at]+words(value)+raw[at+4:])
                    self.assertEqual((failed["stop"]["reason"],failed["stop"]["op"]),("reference_context",7))
                    self.assertEqual(failed["stack"][:2],[[2,0],[7,bits(2.)]])
                    self.assertEqual(failed["sys_attempts"][-1][-1],24)
                    self.assertEqual(failed["stack"][2],[2,bits(89. if delta==-1 else 90.)])

    def test_ci_scaled_placements_yield_between_objects_and_check_both_coordinates(self):
        from tools.ci_scale_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.placement_probe import coordinate_file
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("level.txt","pose.edt","ground.lnd","post.sav"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,count,operations,flags in ((477,13,670,240),(478,13,586,128),
                                                  (479,14,672,128),(480,14,672,240)):
                state=execute(program(number)[0])
                self.assertEqual(state["loop_updates"],14)
                self.assertEqual([a[0] for a in state["sys_attempts"] if a[-1]==245],list(range(2,16)))
                frames=stack_events(state,release_after_yield=True)
                self.assertEqual(sum(map(len,frames.values())),operations)
                self.assertEqual(len(frames[16]),count+14)
                rows=state["scaled_attempts"]
                self.assertEqual(len(rows),14)
                self.assertEqual([r[0] for r in rows if r[0]],list(range(17,17+count)))
                self.assertEqual({r[-1] for r in rows if r[0]},{flags})
                if count==13:
                    self.assertEqual(rows[4],[0,*rows[3][1:3],0])
            raw=program(477)[0]
            where=raw.index(words(5,1,0,245))
            for offset,value in ((-12,bits(18.)),(-9,bits(10.)),(-8,bits(2.)),(-6,60),
                                 (-4,bits(6.)),(8,1)):
                altered=bytearray(raw)
                struct.pack_into("<I",altered,where+20*offset+12,value)
                stopped=execute(altered,3)
                self.assertEqual(stopped["stop"]["reason"],"handler_context")
                self.assertNotIn("scaled_attempts",stopped)
            def row(x,id,flags):
                data=bytearray(80)
                for off,v in ((-17,254),(0,x),(4,65536),(14,0x783),(18,x),(22,65536),
                              (30,id),(34,bits(1.)),(38,bits(1.)),(50,1),(59,id+1)):
                    struct.pack_into("<I",data,off+17,v)
                data[29:31]=bytes([1,flags])
                return data
            def inspect(data,keys=((65536,65536),),error=True):
                original=world("ci")+data
                save.write_bytes(original)
                result=self.cli(coordinate_file(keys),"inspect-placements","ci",level,terrain,save,
                                "--layout=254",error=error)
                self.assertEqual(save.read_bytes(),original)
                return result
            one=row(65536,17,240)
            two=row(131072,18,128)
            cells=((131072,65536),(65536,65536))
            self.assertEqual(json.loads(inspect(one+two,cells,False))["scaled_rows"],
                             [[18,131072,65536,128],[17,65536,65536,240]])
            for data,reason in ((one[:-1],"scaled_layout"),(two,"scaled_record"),(one+one,"scaled_identity"),
                                (row(65536,17,129),"scaled_variant")):
                self.assertIn(reason,inspect(data))
            for offset in (18,22,34,38,42,50):
                bad=one.copy()
                bad[17+offset]^=1
                self.assertIn("scaled_",inspect(bad))
            self.assertIn("scaled_record",inspect(one+row(131072,17,128),cells))
            self.assertIn("placement_count",inspect(one,[(i,65536) for i in range(1,16)]))

    def test_ci_marker_shift_and_array_survive_turn(self):
        from tools.marker_shift_probe import program,refresh,scene,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,stop=None):
                result=scene(self.binary,raw,level,camera,terrain,status=3 if stop else 0)
                if stop:
                    self.assertEqual(result["stop"]["reason"],stop)
                return result
            for mode,y in enumerate((23.25,25.75)):
                moved=execute(program(mode)[0])
                self.assertEqual(moved["position_words"][-2],bits(y))
                self.assertEqual(moved["object_globals"],[[1,1],[2,2],[3,3]])
                self.assertEqual(moved["instructions"],71)
            first=execute(program(0,array=True)[0])
            raw=program(1,array=True)[0]
            self.assertEqual(first["position_words"],execute(raw)["position_words"])
            self.assertEqual(first["object_globals"],[[1,1]])
            self.assertEqual(first["markers_created"],6)
            xyz=first["position_words"]
            points=[xyz[i:i+3] for i in range(6,len(xyz),3)]
            self.assertEqual(len(points),10)
            self.assertEqual(points[:5],points[:4:-1])
            self.assertEqual(points[0],points[1])
            execute(raw.replace(b"LHVMA\0",b"break\0",1),"reference_index")
            for offset in (-0.,2.25,5.):
                execute(raw.replace(words(2,1,2,bits(2.),17),words(2,1,2,bits(offset),17)),"reference_index")
            current=execute(refresh()[0])
            self.assertEqual(current["fallback_lookups"],[1]*6)
            self.assertEqual(current["object_globals"],[[1,1]])

    def test_ci_island_initial_direction_uses_control_only_and_quantizes_each_octant(self):
        from tools.check_level import level_bytes
        from tools.check_world import world
        from tools.property_probe import bits
        import math
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,save=root/"level.txt",root/"initial.sav"
            level.write_bytes(level_bytes("ci"))
            row=bytearray(312)
            def put(offset,value):
                struct.pack_into("<I",row,offset+21,value)
            for offset,value in ((-21,55),(-17,6),(-4,0x40000000),(12,1),(14,2316),
                                 (30,99),(104,1100),(124,0x48201),(147,56),(151,261),(208,457),(212,4)):
                put(offset,value)
            for offset in (0,4,18,22,172,176,92):
                put(offset,65536)
            put(88,165536)
            def project(x,z,error=False):
                data=world("ci")+row
                save.write_bytes(data)
                out=self.cli(b"","project-focus","ci",level,save,str(bits(x)),str(bits(z)),error=error)
                self.assertEqual(save.read_bytes(),data)
                return out if error else json.loads(out)
            step=struct.unpack("<f",words(bits(math.pi/1024)))[0]
            for x,z,unit in ((15,10,0),(15,15,256),(10,15,512),(5,15,768),(5,10,1024),
                             (5,5,1280),(10,5,1536),(15,5,1792),(17,11,45),(17,9,2003)):
                state=project(x,z)
                self.assertEqual(state["projected_headings"],[[99,bits(step*unit)]])
                self.assertTrue(state["requires_control"])
            self.assertIn("Coincident",project(10,10,True))
            self.assertIn("Invalid focus",project(-1,15,True))
            put(128,1)
            self.assertIn("Initial CI",project(15,10,True))
            put(128,0)
            put(88,65537)
            self.assertIn("Short CI",project(15,10,True))

    def test_ci_island_focus_requires_a_fresh_local_and_distinct_point(self):
        from tools.ci_focus_probe import program
        from tools.ci_resident_probe import bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number in (349,350,351,355,356,357,358,359,360):
                raw,_=program(number)
                state=execute(raw)
                active=number%3!=1
                self.assertEqual(len(state.get("island_focus",[])),4 if active else 0)
                self.assertTrue(stack_events(state))
                self.assertEqual(len(state["position_words"]),12 if number>=358 else 24)
            raw,_=program(350)
            start=raw.index(words(5,1,0,31))
            second=raw.index(words(5,1,0,31),start+20)
            alias=second-7*20+12
            duplicate=raw[:alias]+words(bits(1.))+raw[alias+4:]
            stopped=execute(duplicate,3)
            self.assertEqual(stopped["stop"]["reason"],"island_focus_context")
            self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
            data=bytearray(raw)
            for word,value in ((6,654.25),(2,750.5)):
                struct.pack_into("<I",data,start-20*word+12,bits(value))
            self.assertEqual(execute(bytes(data),3)["stop"]["reason"],"island_focus_coincident")

    def test_ci_day_profile_pauses_wraps_and_rejects_another_profile(self):
        from tools.ci_day_probe import CASES,program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("local.txt","pose.edt","ground.lnd","post.sav"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for n,(_,running) in CASES.items():
                state=execute(program(n)[0])
                self.assertEqual(len(state["day_reads"]),22)
                self.assertEqual(state["day_running"],int(running))
                self.assertEqual(state["day_reads"][:3],list(map(bits,[8.,12.,16.])))
                if running:
                    self.assertNotEqual(state["day_reads"][-2],state["day_reads"][-1])
                else:
                    self.assertEqual(len(set(state["day_reads"][-9:])),1)
            midnight=program(388)[0].replace(words(bits(23.98)),words(bits(23.999)))
            after=execute(midnight)
            self.assertGreater(after["day_reads"][-9],bits(23.))
            self.assertLess(after["day_reads"][-1],bits(1.))
            raw=program(385)[0]
            at=raw.index(words(5,1,0,106))-8
            stopped=execute(raw[:at]+words(bits(24.))+raw[at+4:],3)
            self.assertEqual(stopped["stop"]["reason"],"day_hour")
            self.assertEqual(stopped["stack"],[[2,bits(24.)]])
            def inspect(profile,params,hour=12.,error=False,repeat=1):
                level.write_bytes(level_bytes(profile))
                row=struct.pack("<7f3I",1.,1.,hour,1700.,*params,0.,18,0,1)
                data=world(profile)+row*repeat
                save.write_bytes(data)
                answer=self.cli(b"","inspect-day",profile,level,save,error=error)
                self.assertEqual(save.read_bytes(),data)
                return answer
            for profile,own,other in (("ci",(.105,.211),(.07,.083)),("bw120",(.07,.083),(.105,.211))):
                info=json.loads(inspect(profile,own))
                self.assertEqual(info["day_reading"],bits(12.))
                self.assertFalse(info["day_running"] or info["world_loaded"] or info["executed"])
                self.assertIn("Missing day",inspect(profile,other,error=True))
                self.assertIn("day_duplicate",inspect(profile,own,error=True,repeat=2))
                self.assertIn("day_hour",inspect(profile,own,hour=24.,error=True))

    def test_ci_opening_uses_observed_activity_once_and_preserves_a_rejected_draw(self):
        from tools.ci_opening_probe import CASES,advance,program,result
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            session="--session=0000,dialogue,empty-player,no-import,waits,trace"
            args=("probe-scene","ci","auto",level,camera,terrain,"--ci-opening",model,session)
            model.write_bytes(b"0\t99\n1\t2\n2\t3\n3\t8\n")
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,args[0],*args[2:],status=status)
            for n,(assigned,placed,intervals) in CASES.items():
                state=execute(program(n)[0])
                group=int(assigned)+2*int(placed)
                count=[0,2,3,8][group]
                self.assertEqual([state["opening_activity"],state["opening_advances"]],[group,count])
                seed=99
                for _ in range(count):
                    seed=advance(seed)
                values=[]
                for low,high in intervals:
                    seed=advance(seed)
                    values.append([8,low,high,result(seed,low,high)])
                self.assertEqual(state["random_draws"],values)
                self.assertEqual(state["random_state"],seed)
                self.assertEqual(state["draw_rows_used"],1)
                self.assertEqual(len(stack_events(state,release_after_yield=True)[8]),18)
            raw=program(374)[0]
            at=raw.index(words(2,1,1,47))+12
            stopped=execute(raw[:at]+words(12)+raw[at+4:],3)
            self.assertEqual(stopped["stop"]["reason"],"random_workload_unverified")
            self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
            self.assertEqual(stopped["random_draws"],[])
            self.assertEqual(stopped["draw_rows_used"],0)
            for bad in (b"0\t3\n",b"0\t3\n1\t9\n1\t8\n3\t4\n",b"0\t3\n1\t9\n2\t8\n3\t4097\n",
                        b"0\t3\n1\t9\n2\t8\n3\t4\n4\t1\n"):
                model.write_bytes(bad)
                self.assertIn("CI workload",self.cli(raw,*args,error=True))

    def test_ci_feature_westings_local_references_and_attachment(self):
        from tools.ci_feature_probe import CASES,POINTS,program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,(order,target) in CASES.items():
                raw,_=program(number)
                state=execute(raw)
                self.assertEqual(sum(map(len,stack_events(state).values())),58 if target else 56)
                self.assertEqual(state.get("feature_music"),[2,85,target] if target else None)
                self.assertEqual(state["position_words"][:6],state["position_words"][6:])
                for i,index in enumerate(order):
                    if POINTS[index][0]>=0:
                        continue
                    x,z={0:(-945356,5476352),2:(-7372,2089779)}[index]
                    self.assertEqual(state["feature_cells"][i],[i+1,x%2**32,z])
                    self.assertEqual(state["position_words"][3*i:3*i+3],
                                     [bits(x*10/65536),0,bits(z*10/65536)])
            raw,_=program(369)
            create=raw.index(words(5,1,0,24))
            music=raw.index(words(5,1,0,43))
            for op,back,value,reason in (
                (create,7,bits(4097.),"feature_coordinates"),(create,2,bits(-1.),"feature_coordinates"),
                (create,4,bits(55.),"feature_height"),(music,2,86,"feature_music_target"),
            ):
                at=op-20*back+12
                stopped=execute(raw[:at]+words(value)+raw[at+4:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("feature_music",stopped)
                if op==create:
                    self.assertNotIn("feature_cells",stopped)
            at=create-8*20+12
            self.assertEqual(execute(raw[:at]+words(69)+raw[at+4:],3)["stop"]["reason"],"reference_index")
            from tools.ci_angle_probe import program as rotate
            for n in (389,390,391,392):
                state=execute(rotate(n)[0])
                self.assertEqual(sum(map(len,stack_events(state).values())),{389:68,390:80,391:80,392:74}[n])
                self.assertNotIn("feature_music",state)
            raw=rotate(390)[0]
            state=execute(raw)
            self.assertEqual(state["feature_angles"],[[1,bits(2.181661605834961)],[2,bits(.6719517707824707)]])
            self.assertEqual(stack_events(state)[3][2],("PUSH",bits(124.99999237060547),2))
            at=raw.index(words(5,1,2,19))-8
            for value in (float("inf"),126.,-2.):
                stopped=execute(raw[:at]+words(bits(value))+raw[at+4:],3)
                self.assertEqual(stopped["stop"]["reason"],"feature_rotation_value")
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("feature_angles",stopped)

    def test_ci_dispatch_releases_local_arguments_only_after_their_owner_finishes(self):
        from tools.ci_dispatch_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,steps,turn in ((444,75,3),(445,93,5),(446,95,6),(447,102,7)):
                raw=program(number)[0]
                state=execute(raw)
                self.assertEqual(state["instructions"],steps)
                self.assertEqual(state["async_starts"],[2,3])
                self.assertEqual(state["queued_tasks"],0)
                self.assertEqual(state["calls"],0)
                self.assertNotIn("blocked_calls",state)
                self.assertEqual(max(stack_events(state)),turn)
                releases=[(tick,old) for _,tick,old,new in state["sys_references"] if old and not new]
                self.assertEqual(releases[-3:],[(turn,i) for i in (3,1,2)])
                self.assertEqual(releases[:3],[(turn-int(number!=444),i)
                                             for i in ((3,2,1) if number==447 else (3,1,2))])
            call=raw.index(words(24,2,1,3))
            bind=raw.index(words(3,2,2,2),call)
            for at,value,reason in ((call-8,bits(4.),"start_arguments"),
                                    (bind+12,3,"start_parameter_slot"),
                                    (call+52,bits(2.),"branch_wait")):
                replaced=raw[:at]+words(value)+raw[at+4:]
                stopped=execute(replaced,3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                if reason.startswith("start_"):
                    self.assertEqual(stopped["async_starts"],[2])
                    self.assertEqual(len(stopped["stack"]),3)

    def test_ci_dispatch_property_survives_nested_handler_and_belongs_to_child(self):
        from tools.ci_dispatch_value_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain=(Path(work)/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,count,tick,final in ((483,110,5,1.),(484,102,5,1.),(485,110,5,0.),
                                            (486,117,6,1.),(487,117,6,0.)):
                state=execute(program(number)[0])
                self.assertEqual(state["instructions"],count)
                self.assertEqual(state["queued_tasks"],0)
                values=stack_events(state)[tick]
                self.assertEqual(values[:3],[("POP",3),("POP",32),("PUSH",bits(1.),2)])
                if number==484:
                    self.assertNotIn("placement105_property32",state)
                else:
                    self.assertEqual(state["placement105_property32"],[[3,bits(final)]])
                    self.assertEqual(values[3:9],[("POP",bits(final)),("POP",3),("POP",32),
                                                  ("POP",3),("POP",32),("PUSH",bits(final),2)])
            raw=program(483)[0]
            head=raw.index(words(2,1,1,32))
            for offset,replace,cause in (
                (0,words(2,1,1,8),"transfer_property_target"),
                (1,words(2,2,7,bits(3.)),"transfer_property_target"),
                (5,words(3,1,2,0),"companion_property_pair"),
                (6,words(2,1,2,bits(.5)),"transfer_property_value"),
                (7,words(5,1,2,20),"companion_property_pair"),
                (0,words(25,2,1,0),"transfer_block")):
                pos=head+20*offset
                stopped=execute(raw[:pos]+replace+raw[pos+16:],3)
                self.assertEqual(stopped["stop"]["reason"],cause)
                self.assertNotIn("placement105_property32",stopped)
                if cause=="transfer_property_value":
                    self.assertEqual(stopped["stack"],[[1,32],[4,3],[2,bits(.5)]])

    def test_ci_distance_quantizes_before_negligible_cutoff_and_ignores_height(self):
        from tools.ci_distance_probe import program
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain=(Path(work)/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            def values(n):
                state=execute(program(n)[0])
                self.assertEqual(state["instructions"],790 if n==494 else 342)
                return [after[0][1] for kind,before,after in state["sys_stacks"]]
            first=values(492)
            self.assertEqual(first[:5],[0]*5)
            self.assertEqual(first[5],bits(.5002442598342896))
            self.assertEqual(first[7],bits(1.000488519668579))
            self.assertEqual(first[10],first[11])
            self.assertEqual(first[10],bits(5.001221179962158))
            self.assertEqual(len(values(493)),24)
            self.assertEqual(values(494)[-6::2],[0,bits(.5),first[5]])
            raw=program(492)[0]
            pos=raw.index(words(2,1,2,bits(8.)))
            for invalid in (bits(4097.),0x7f800000,0x7fc00000):
                out=execute(raw[:pos+12]+words(invalid)+raw[pos+16:],3)
                self.assertEqual(out["stop"]["reason"],"distance_coordinate")
                self.assertEqual(out["stack"],out["sys_stacks"][-1][1])

    def test_ci_transfer_request_keeps_observed_position_and_near_guard(self):
        from tools.ci_transfer_position_probe import program
        from tools.ci_dispatch_value_probe import program as create
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain=(Path(work)/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,count,target in ((488,117,1),(489,124,2),(490,119,0),(491,112,0),
                                        (495,122,1),(496,117,0)):
                state=execute(program(number)[0])
                self.assertEqual(state["instructions"],count)
                self.assertEqual(state["queued_tasks"],0)
                if target:
                    self.assertFalse(state["transfer_motion_simulated"])
                    self.assertEqual(state["transfer_requests"][0][:2],[3,target])
                    self.assertEqual(state["transfer_requests"][0][-1],0)
                else:
                    self.assertNotIn("transfer_requests",state)
                reports=[(before,after) for call,(_,before,after) in
                         zip(state["sys_attempts"],state["sys_stacks"],strict=True) if call[-1]==22]
                self.assertEqual(len(reports),1)
                before,after=reports[0]
                self.assertEqual([x[1] for x in before[:3]],state["placement105_positions"][0])
                self.assertEqual(after,[[2,bits(106.47603607177734) if number in (489,490) else 0]])
            raw=program(495)[0]
            request=raw.index(words(5,1,0,30))
            for offset,value,cause in ((-1,words(2,1,2,bits(1.)),"transfer_request_arguments"),
                                       (-3,words(2,2,7,bits(4.)),"transfer_marker"),
                                       (0,words(5,1,0,29),"transfer_service")):
                pos=request+20*offset
                stopped=execute(raw[:pos]+value+raw[pos+16:],3)
                self.assertEqual(stopped["stop"]["reason"],cause)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("transfer_requests",stopped)
            far=execute(create(486,movement=True,wait_near=True)[0],3)
            self.assertEqual(far["stop"]["reason"],"transfer_wait_required")
            self.assertEqual(far["stack"],[[6,0],[2,bits(20.)]])
            at=raw.index(words(2,1,2,bits(20.)),request)
            changed=execute(raw[:at+12]+words(bits(5.))+raw[at+16:],3)
            self.assertEqual(changed["stop"]["reason"],"transfer_guard")

    def test_ci_transfer_pause_retries_both_handlers_before_signalling(self):
        from tools.ci_transfer_position_probe import program
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            paths=[Path(work)/name for name in ("local.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape()),strict=True):
                path.write_bytes(data)
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",*paths,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,count in ((497,365),(498,360),(499,405),(500,505),(501,512),(502,407)):
                state=execute(program(number)[0])
                self.assertEqual(state["instructions"],count)
                self.assertEqual(state["wait_updates"],[20])
                self.assertFalse(state.get("queued_tasks"))
                wake=26 if number in (501,502) else 25
                self.assertEqual([row[:2] for row in state["sys_attempts"][-2:]],[[wake,3],[wake+1,2]])
                if number in (500,501):
                    self.assertEqual([row[0] for row in state["sys_attempts"][-22:-2]],
                                     list(range(wake-19,wake+1)))
            raw=program(500)[0]
            literal=raw.index(words(2,1,2,bits(2.)))
            flag=raw.index(words(2,2,7,bits(1.)),literal)
            for offset,change,reason in (
                    (literal+12,bits(1.),"transfer_wait_duration"),
                    (literal+52,struct.unpack_from("<I",raw,literal+52)[0]-1,"wait_sequence"),
                    (flag+12,bits(3.),"transfer_handler"),
                    (flag+32,bits(1.),"transfer_handler"),
                    (flag+72,struct.unpack_from("<I",raw,flag+72)[0]+1,"transfer_handler"),
                    (flag+152,21,"transfer_handler")):
                state=execute(raw[:offset]+words(change)+raw[offset+4:],3)
                self.assertEqual(state["stop"]["reason"],reason)
                self.assertEqual(state["stack"],[[2,bits(2. if offset!=literal+12 else 1.)]])
            # A nonzero global would select the unverified cancellation path.
            slot=raw.rindex(b"ready\0")
            signalled=execute(raw[:slot-4]+words(bits(1.))+raw[slot:],3)
            self.assertEqual(signalled["stop"]["reason"],"transfer_handler_signal")

    def test_ci_saved_transfer_requires_matching_child_and_property(self):
        from tools.check_stage import example,replace_word
        from tools.property_probe import bits
        # Build a new numeric table, with a different distribution of children.
        base=replace_word(example(stage=0),4543,6)
        prefix=words(50,8,0xfd0f0700)+bytes(16)+words(7)+"Example".encode("utf-16-le")+bytes(28)
        table=bytearray(words(40))
        key=0
        for count in (4,4,3,3,3,*([2]*6),*([1]*29)):
            table+=words(0,0,0,0,count)
            for _ in range(count):
                if key==14:
                    position=len(prefix)+len(table)
                table+=words(0,0,key)
                key+=1
        self.assertEqual(len(table),1500)
        image=prefix+table+base[1587:]
        def check(data,error=False):
            return self.cli(data,"inspect-companion","ci","--transfer-value",error=error)
        for value in (0.,1.):
            data=replace_word(replace_word(image,position,bits(1-value)),len(image)-723,bits(value))
            out=json.loads(check(data))
            self.assertFalse(out["world_loaded"])
            self.assertFalse(out["executed"])
            self.assertEqual(out["property_bits"]["32"],bits(value))
            self.assertEqual(out["transfer_child14_bits"],bits(1-value))
            self.assertNotIn("transfer_child14_bits",json.loads(self.cli(data,"inspect-companion","ci","--placed")))
            self.assertIn("transfer_child14",check(replace_word(data,position,bits(value)),True))
            self.assertIn("transfer_property32",check(replace_word(data,len(data)-723,bits(.5)),True))

    def test_ci_spawn_from_marker_preserves_slot_scope_and_switch_target(self):
        from tools.ci_spawn_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,plan in ((438,[]),(439,[[3,0],[4,1]]),(440,[[3,1],[4,0]]),
                                (441,[[3,1],[4,1]]),(442,[[3,0],[4,1]]),(443,[[3,1],[4,0]])):
                raw=program(number)[0]
                state=execute(raw)
                self.assertEqual(state["spawn_settings"],plan)
                self.assertEqual([row[0] for row in state["spawn_cells"]],[3,4])
                self.assertNotEqual(state["spawn_cells"][0][1:],state["spawn_cells"][1][1:])
                self.assertTrue(stack_events(state))
                for call,(_,_,after) in zip(state["sys_attempts"],state["sys_stacks"],strict=True):
                    if call[-1] in (213,214):
                        self.assertEqual(after,[[1,3 if call[-1]==213 else 2**32-1664]])
                if plan:
                    flag=raw.index(words(5,1,0,291))
                    damaged=raw[:flag+12]+words(161)+raw[flag+16:]
                    self.assertEqual(execute(damaged,3)["stop"]["reason"],"spawn_setting")
                create=raw.index(words(2,1,1,41))
                wrong=raw[:create+32]+words(17)+raw[create+36:]
                stopped=execute(wrong,3)
                self.assertNotIn("spawn_cells",stopped)
                self.assertIn(stopped["stop"]["reason"],("reference_index","unsupported_object"))

    def test_ci_feature_saved_cells_require_consistent_pairs_and_unique_ids(self):
        from tools.check_level import level_bytes
        from tools.check_world import world
        with tempfile.TemporaryDirectory() as work:
            level,save=Path(work)/"level.txt",Path(work)/"post.sav"
            level.write_bytes(level_bytes("ci"))
            def inspect(row,error=True,spawned=False):
                data=world("ci")+row
                save.write_bytes(data)
                options=("--layout=117",) if spawned else ()
                result=self.cli(b"","inspect-feature-cells","ci",level,save,*options,error=error)
                self.assertEqual(save.read_bytes(),data)
                return result
            def record(ref,identity,x):
                row=bytearray(88)
                struct.pack_into("<II",row,0,ref,116)
                for offset,value in ((-4,0x40000000),(0,x),(4,137),(18,x),(22,137),(30,identity),
                                     (34,0x3f800000),(38,0x3f800000),(55,0x3f800000)):
                    struct.pack_into("<I",row,21+offset,value)
                row[33]=3
                row[75]=8
                return row
            a,b=record(1,11,101),record(2,7,2**32-101)
            result=json.loads(inspect(a+b,error=False))
            self.assertFalse(result["executed"] or result["world_loaded"])
            self.assertEqual(result["feature_cells"],[[7,2**32-101,137],[11,101,137]])
            for bad,reason in ((a[:-1],"feature_extent"),(a+a,"feature_id"),
                               (a+record(2,11,4),"feature_id"),(record(3,8,2**31),"feature_bounds")):
                self.assertIn(reason,inspect(bad))
            a[39]^=1
            self.assertIn("feature_pair",inspect(a))
            b[75]^=1
            self.assertIn("feature_layout",inspect(b))
            c=record(1,8,7)
            struct.pack_into("<I",c,34,0x81680)
            struct.pack_into("<f",c,63,1.25)
            self.assertEqual(json.loads(inspect(c,error=False))["feature_angles"],[[8,0x3fa00000]])
            for offset,value in ((34,0x81880),(63,0x7fc00000),(63,0x40400000)):
                self.assertIn("feature_angle",inspect(c[:offset]+words(value)+c[offset+4:]))
            d=record(9,17,321)+words(3)+bytes(24)
            struct.pack_into("<I",d,4,117)
            d[34]=0xc0
            struct.pack_into("<I",d,35,2025)
            both=d+record(2,7,123)
            saved=json.loads(inspect(both,False,True))
            self.assertEqual(saved["spawn_settings"],[[17,1]])
            self.assertEqual(saved["reference_bits"],[[17,0]])
            retained=d.copy()
            retained[34]=0x86
            row=json.loads(inspect(retained,False,True))
            self.assertEqual(row["reference_bits"],[[17,6]])
            self.assertEqual(row["spawn_settings"],[[17,0]])
            self.assertEqual(saved["feature_cells"],[[17,321,137]])
            self.assertEqual(json.loads(inspect(both,False))["feature_cells"],[[7,123,137]])
            self.assertIn("spawn_layout",inspect(d[:-1],spawned=True))
            self.assertIn("feature_id",inspect(d+d,spawned=True))
            for offset in (34,35,88,115):
                bad=d.copy()
                bad[offset]^=1
                self.assertIn("spawn_layout",inspect(bad,spawned=True))

    def test_ci_island_creation_checks_four_kinds_and_the_short_read_window(self):
        from tools.ci_resident_probe import CASES,program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,(kinds,_) in CASES.items():
                raw,_=program(number)
                state=execute(raw)
                self.assertEqual([r[:2] for r in state["island_origins"]],list(map(list,enumerate(kinds,1))))
                self.assertEqual(sum(map(len,stack_events(state).values())),156 if number==348 else 64)
                if number!=348:
                    self.assertEqual(state["position_words"][:12],state["position_words"][12:])
                    self.assertEqual(state["position_words"][1::3],[0]*8)
            raw,_=program(346)
            pos=raw.index(words(5,1,0,24))
            for words_before,value,reason in (
                (7,80,"island_creation"),(6,bits(-2.),"island_coordinates"),
                (4,bits(128.),"island_height"),(2,bits(5000.),"island_coordinates"),
            ):
                at=pos-20*words_before+12
                stopped=execute(raw[:at]+words(value)+raw[at+4:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("island_origins",stopped)
            # Insert another yield before the second read.
            second=raw.index(words(25,2,1,0),pos)
            data=bytearray(raw)
            data[second+20:second+36]=words(25,2,1,0)
            data[second+40:second+56]=words(2,2,7,bits(1.))
            data[second+60:second+76]=words(5,1,0,20)
            self.assertEqual(execute(bytes(data),3)["stop"]["reason"],"island_position_age")

    def test_ci_island_relocation_keeps_identity_and_relative_height(self):
        from tools.ci_relocate_probe import CASES,program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("local.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for n,(order,lifts,focused) in CASES.items():
                state=execute(program(n)[0])
                self.assertEqual(len(stack_events(state)[3]),15)
                self.assertEqual([r[1] for r in state["island_moves"]],list(order))
                self.assertEqual([r[4] for r in state["island_moves"]],list(map(bits,lifts or (0.,)*3)))
                self.assertEqual(state["position_words"][9:18],state["position_words"][18:])
                self.assertEqual([r[1] for r in state.get("island_focus",[])],list(order) if focused else [])
            raw=program(379)[0]
            start=raw.index(words(5,1,0,21))
            second=raw.index(words(5,1,0,21),start+20)
            write=raw.index(words(5,1,2,19))
            for op,back,value,reason in (
                (start,4,bits(1.),"island_move_height"),(start,2,bits(-1.),"island_move_coordinates"),
                (second,7,bits(1.),"island_move_context"),(write,1,bits(20.),"island_lift_value")):
                at=op-20*back+12
                stopped=execute(raw[:at]+words(value)+raw[at+4:],3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])

    def test_ci_island_saved_motion_rejects_bad_links_and_inconsistent_steps(self):
        from tools.check_level import level_bytes
        from tools.check_world import world
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,save=root/"level.txt",root/"post.sav"
            level.write_bytes(level_bytes("ci"))
            def inspect(row,error=True,action="inspect-residents"):
                data=world("ci")+row
                save.write_bytes(data)
                result=self.cli(b"",action,"ci",level,save,error=error)
                self.assertEqual(save.read_bytes(),data)
                return result
            for extra in (0,84):
                row=bytearray(312+extra)
                def put(offset,value):
                    struct.pack_into("<I",row,offset+21,value)
                for offset,value in ((-21,55),(-17,118 if extra else 6),(-4,0x40000000),
                                     (0,500),(4,100),(12,1),(14,2274),(18,524),(22,93),(30,99)):
                    put(offset,value)
                if extra:
                    put(64,56)
                    put(68,116)
                for offset,value in ((104,2**32-24),(112,7),(124,0x48201),(128,39),(147,57 if extra else 56),
                                     (151,261),(172,800),(176,10),(208,457),(212,4)):
                    put(offset+extra,value)
                state=json.loads(inspect(row,error=False))
                self.assertEqual(state["moving_residents"],[[99,78,800,10,524,93,500,100,-24,7,39]])
                animated=bytearray(row)
                for position,value in ((124,0xc88201),(172,0),(176,0),(200,403),(204,2**32-2),(212,200)):
                    struct.pack_into("<I",animated,21+extra+position,value)
                saved=json.loads(inspect(animated,False,"inspect-animations"))
                self.assertEqual(saved["animation_residents"],[[99,78,403,-2,39,524,93,500,100]])
                self.assertIn("island_form",inspect(animated))
                for position,value in ((172,200),(176,50),(200,371),(204,2**32-1),(204,0),(212,4)):
                    altered=bytearray(animated)
                    struct.pack_into("<I",altered,21+extra+position,value)
                    self.assertIn("island_",inspect(altered,action="inspect-animations"))
                from tools.property_probe import bits
                import math
                moved=bytearray(row)
                for position in (8,26,180+extra):
                    struct.pack_into("<I",moved,21+position,bits(11.25))
                struct.pack_into("<I",moved,21+42,bits(math.atan2(7,-24)))
                saved=json.loads(inspect(moved,error=False,action="inspect-relocated"))
                self.assertEqual(saved["resident_offsets"],[[99,bits(11.25)]])
                self.assertIn("island_form",inspect(moved))
                for position in (8,26,180+extra):
                    altered=moved[:21+position]+words(0)+moved[25+position:]
                    self.assertIn("island_offset",inspect(altered,action="inspect-relocated"))
                self.assertFalse(state["executed"] or state["world_loaded"])
                self.assertIn("island_extent",inspect(row[:-1]))
                self.assertIn("island_link",inspect(row+row))
                for offset,reason in ((104,"island_step"),(151,"island_link"),(208,"island_form")):
                    at=21+extra+offset
                    altered=row[:at]+words(5)+row[at+4:]
                    self.assertIn(reason,inspect(altered))
                put(14,2316)
                put(128+extra,0)
                self.assertIn("island_initial",inspect(row))
                for offset,value in ((18,500),(22,100),(172+extra,500),(176+extra,100)):
                    put(offset,value)
                put(42,0x3f800000)
                initial=json.loads(inspect(row,error=False))
                self.assertEqual(initial["resident_headings"],[[99,0x3f800000]])
                self.assertEqual(initial["moving_residents"][0][4:],[500,100,500,100,-24,7,0])
                put(42,0x7fc00000)
                self.assertIn("island_heading",inspect(row))
                put(42,0)
                put(104+extra,33)
                put(112+extra,0)
                put(88+extra,123)
                put(92+extra,456)
                initial=json.loads(inspect(row,False,"inspect-steering"))
                self.assertEqual(initial["resident_destinations"],[[99,123,456,None]])
                put(128+extra,1)
                put(18,499)
                self.assertIn("island_step",inspect(row))
                turn=json.loads(inspect(row,False,"inspect-steering"))
                self.assertEqual(turn["resident_destinations"],[[99,123,456,False]])
                put(112+extra,90)
                self.assertIn("island_velocity",inspect(row,True,"inspect-steering"))

    def test_ci_town_id_uses_active_references_and_isolates_writes(self):
        from tools.ci_town_id_probe import program,bits
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("locuri țară.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            raw,_=program(345,level)
            state=execute(raw)
            self.assertEqual(state["town_ids"],[7,7,0,0,None])
            self.assertEqual(state["town_desires"],[[0,6,None,bits(.5)],[7,6,None,bits(.25)]])
            events=stack_events(state)
            self.assertEqual([item[1] for batch in events.values() for item in batch if item[0]=="PUSH"],
                             [1,1,2,2,0])
            self.assertEqual(events[2][-4:],[("POP",i) for i in (1,1,2,2)])
            pc=raw.index(words(5,1,0,361))
            for value,reason in ((6.,"town_id_missing_assignment"),(1.5,"town_id_operand"),
                                 (-1.,"town_id_operand"),(65536.,"town_id_operand")):
                failure=execute(raw[:pc-8]+words(bits(value))+raw[pc-4:],3)
                self.assertEqual(failure["stop"]["reason"],reason)
                self.assertEqual(failure["town_ids"],[7])
                self.assertEqual(failure["stack"],failure["sys_stacks"][-1][1])
            # A scalar local destination may not index the next named slot.
            bad=raw[:pc-88]+words(bits(1.))+raw[pc-84:]
            self.assertEqual(execute(bad,3)["stop"]["reason"],"reference_index")

    def test_ci_move_after_refresh_uses_filtered_ground_and_preserves_handle(self):
        from tools.ci_move_probe import program,request,PERMUTED,BASE,CASES
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run,bits
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            land=landscape()
            land[4]=0
            land[4+33*4]=1
            struct.pack_into("<ffII",land,1072+2316,640,640,4,4)
            for u in range(16):
                for v in range(16):
                    land[1072+8*(u*17+v)+4]=4 if u==13 else 2
            terrain.write_bytes(land)
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number in CASES:
                state=execute(program(number)[0])
                self.assertEqual(state["assigned_moved"],number!=338)
                self.assertEqual(state["object_globals"],[[1,1]])
                self.assertEqual(state["position_words"],state["assigned_position"]*3)
                self.assertTrue(stack_events(state)[7])
                if number==337:
                    self.assertEqual(state["assigned_position"],[bits(777.5),bits(.67),bits(740.)])
                if number==338:
                    self.assertEqual(state["assigned_cell"],[4025548,4885709])
            for destination,rebind,reason in (
                ((200.,0.,111.),False,"assigned_move_context"),
                ((200.,54.,111.),True,"assigned_move_height"),
                ((4097.,0.,111.),True,"assigned_move_coordinates"),
                ((200.,0.,-1.),True,"assigned_move_coordinates"),
            ):
                raw,_=request("ci",assign=True,late=True,setting=True,stage=13,actions=PERMUTED,
                              properties=BASE,plain_key=True,release=True,hints=True,rebind=rebind,
                              move=destination)
                stopped=execute(raw,3)
                self.assertEqual(stopped["stop"]["reason"],reason)
                self.assertEqual(stopped["sys_stacks"][-1][1],stopped["stack"])
                self.assertNotIn("assigned_cell",stopped)

    def test_ci_move_closed_record_is_unique_and_has_consistent_coordinates(self):
        from tools.check_level import level_bytes
        from tools.check_world import landscape,world
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,terrain,save=(root/name for name in ("level.txt","ground.lnd","post.sav"))
            level.write_bytes(level_bytes("ci"))
            terrain.write_bytes(landscape())
            def inspect(row,profile="ci",error=True,command="inspect-assigned"):
                data=world("ci")+row
                save.write_bytes(data)
                result=self.cli(b"",command,profile,level,terrain,save,error=error)
                self.assertEqual(save.read_bytes(),data)
                return result
            row=bytearray(187)
            row[29:31]=bytes([1,2])
            for offset,value in ((-17,105),(-4,0x40000000),(0,65536),(14,0xa44),
                                 (18,65536),(30,99),(158,50)):
                struct.pack_into("<I",row,offset+17,value)
            info=json.loads(inspect(row,error=False))
            self.assertEqual(info["assigned_position"],[bits(10.),bits(8.04),0])
            self.assertEqual(info["saved_id"],99)
            self.assertFalse(info["world_loaded"] or info["executed"])
            self.assertIn("assigned_version",inspect(row,"bw120"))
            self.assertIn("assigned_record",inspect(row+row))
            self.assertIn("assigned_layout",inspect(row[:-1]))
            self.assertIn("assigned_record",inspect(b""))
            for offset in (17,25,35,47):
                altered=row.copy()
                altered[offset:offset+4]=words(0 if offset==47 else 33)
                self.assertIn("assigned_pair",inspect(altered))
            primary=row+bytearray(8)
            primary[171:]=words(1,6,42,50,0,0)
            child=row+bytearray(712-len(row))
            child[30]=6
            for at,value in ((0,131072),(14,0xa43),(18,131072),(30,100),(166,257),(683,131072)):
                struct.pack_into("<I",child,17+at,value)
            pair=primary+child
            for data in (pair,child+primary,row+child,child+row):
                result=json.loads(inspect(data,error=False,command="inspect-relative"))
                self.assertEqual((result["relative_slot"],result["relative_id"],result["saved_id"]),(1,100,99))
                self.assertEqual(result["relative_cell"],[131072,0])
                self.assertFalse(result["world_loaded"] or result["executed"])
            for at,value,key in ((171,0,"assigned_layout"),(171,2,"assigned_layout"),(179,0,"assigned_layout"),
                                 (195+47,99,"relative_record"),(195+183,1,"assigned_layout"),
                                 (195+700,65536,"relative_position")):
                damaged=pair.copy()
                struct.pack_into("<I",damaged,at,value)
                self.assertIn(key,inspect(damaged,command="inspect-relative"))
            for damaged in (primary,pair[:-1],pair+child,child):
                self.assertIn("stage=world",inspect(damaged,command="inspect-relative"))
            def relative_values(data,error=False):
                save.write_bytes(world("ci")+primary+data)
                return self.cli(b"","inspect-relative","ci",level,terrain,save,"--relative-values",error=error)
            self.assertIn("relative_layout",relative_values(child,True))
            entry=child+bytearray(36)
            for at,value in ((695,bits(1.)),(711,1),(715,bits(.75)),(719,bits(.4)),
                             (723,bits(.25)),(727,bits(1.))):
                struct.pack_into("<I",entry,17+at,value)
            self.assertEqual(json.loads(relative_values(entry))["relative_values"],
                             {"18":bits(.75),"19":bits(.25),"20":bits(.4)})
            def relative_action(data,error=False):
                original=world("ci")+primary+data
                save.write_bytes(original)
                result=self.cli(b"","inspect-relative","ci",level,terrain,save,"--relative-action",error=error)
                self.assertEqual(save.read_bytes(),original)
                return result
            action=entry+bytearray(67)
            struct.pack_into("<I",action,17+747,1)
            self.assertIsNone(json.loads(relative_action(action))["relative_action"])
            self.assertIn("relative_action_layout",relative_action(action[:17+770],True))
            action[17+755]=1
            self.assertIn("relative_action_empty",relative_action(action,True))
            for at,value in ((751,24),(755,189),(763,35),(767,124),(784,200000),
                             (788,310000),(792,bits(-2.5))):
                struct.pack_into("<I",action,17+at,value)
            action[17+783]=64
            action[17+797]=6
            for serial in (35,20):
                action[17+763]=serial
                self.assertEqual(json.loads(relative_action(action))["relative_action"],
                                 {"code":189,"target":[200000,310000,bits(-2.5)],"effect_verified":False})
            self.assertNotIn("relative_action",json.loads(relative_values(action)))
            self.assertIn("relative_action_marker",relative_action(action[:-1],True))
            for at,value,cause in ((747,0,"layout"),(751,23,"tag"),(755,190,"code"),(763,0,"marker"),
                                   (767,123,"marker"),(783,0,"marker"),(784,0xffffffff,"cell"),
                                   (792,bits(float("inf")),"height")):
                damaged=action.copy()
                struct.pack_into("<I",damaged,17+at,value)
                self.assertIn("relative_action_"+cause,relative_action(damaged,True))
            from tools.check_stage import example,replace_word
            prefix=words(50,1,0xfd0f0700)+bytes(16)+words(4)+"Test".encode("utf-16-le")+bytes(28)
            companion=prefix+replace_word(example(stage=0),4543,6)[87:]
            for offset,value in ((735,.75),(755,.25),(685,.4)):
                companion=replace_word(companion,len(companion)-offset,bits(value))
            companion=replace_word(companion,len(companion)-17,0)
            other=root/"al doilea fișier"
            other.write_bytes(companion)
            def compare(data,error=False):
                save.write_bytes(world("ci")+data+entry)
                return self.cli(b"","inspect-relative","ci",level,terrain,save,
                                "--relative-values",other,error=error)
            self.assertTrue(json.loads(compare(primary))["companion_values_match"])
            entry[17+127]=8
            self.assertEqual(json.loads(compare(primary))["relative_spell_immunity"],1)
            entry[17+127]=16
            self.assertIn("relative_immunity",compare(primary,True))
            entry[17+127]=0
            reopened=primary.copy()
            reopened[29]=0
            self.assertEqual(json.loads(compare(reopened))["assigned_state_byte"],0)
            other.write_bytes(replace_word(companion,len(companion)-755,bits(.51)))
            self.assertIn("relative_mismatch",compare(reopened,True))
            reopened[29]=2
            self.assertIn("assigned_record",compare(reopened,True))
            self.assertIn("relative_layout",relative_values(entry[:-1],True))
            for at in (715,719,723):
                damaged=entry.copy()
                struct.pack_into("<I",damaged,17+at,0x7f800000)
                self.assertIn("relative_scalar",relative_values(damaged,True))

    def test_ci_field_preserves_an_assigned_radius_and_the_reference_over_a_yield(self):
        from tools.ci_field_probe import program,CASES,check_record
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.property_probe import bits
        from tools.ci_prefix_probe import stack_events
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,(point,radius,delay) in CASES.items():
                raw=program(number)[0]
                result=execute(raw)
                self.assertEqual(result["position_bindings"],[[1,*map(bits,point),bits(radius),1]])
                self.assertEqual(list(stack_events(result)),[1+delay,2+delay])
                self.assertEqual(result["sys_stacks"][1:5],result["sys_stacks"][5:])
                self.assertEqual(result["sys_stacks"][2][2],[[1,14]])
                self.assertEqual(result["sys_stacks"][3][2],[[1,9999]])
                self.assertEqual(result["sys_stacks"][4][2][1],[3,bits(point[1])])
                (handle,x,z,height),=result["field_origins"]
                self.assertEqual(handle,1)
                record=words(31,73,0)+bytes(5)+words(0x40000000,x,z,height)+bytes((0,6))+words(0,2,bits(radius),1,0)
                check_record(record,result)
                for bad in (record+record,record[:-1],record[:-12]+words(bits(5.))+record[-8:]):
                    with self.assertRaises(ValueError):
                        check_record(bad,result)
            op=raw.index(words(5,1,0,58))
            for delta,value,key in ((1,0,"options"),(2,1,"options"),(3,bits(71.),"radius"),(5,bits(-1.),"position")):
                pos=op-20*delta+12
                stopped=execute(raw[:pos]+words(value)+raw[pos+4:],3)
                self.assertEqual(stopped["stop"]["reason"],"zone_"+key)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("field_origins",stopped)

    def test_ci_relative_creature_uses_a_separate_handle_and_a_measured_name(self):
        from tools.ci_relative_creature_probe import program,DELAYED
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.property_probe import bits
        from tools.ci_prefix_probe import stack_events
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            self.assertNotIn("relative_handle",execute(program(408)[0]))
            for number,name,turn in ((409,None,9),(410,None,10),(411,6996,9),(412,7008,10),
                                     (413,7008,9),(414,6996,10)):
                raw=program(number)[0]
                result=execute(raw)
                self.assertEqual(result["relative_model"],result["assigned_handle"])
                self.assertNotEqual(result["relative_model"],result["relative_handle"])
                self.assertEqual(result.get("relative_name"),name)
                self.assertEqual(result["calls"],int(number>=413))
                self.assertFalse(result.get("blocked_calls"))
                self.assertEqual([c[0] for c in result["sys_attempts"] if c[-1]==66],[turn])
                self.assertEqual(result["sys_stacks"][-1][2],[[3,v] for v in result["relative_position"]])
                self.assertEqual(result["sys_stacks"][-3][2],[[1,47]])
                self.assertEqual(result["sys_stacks"][-2][2],[[1,1]])
                self.assertIn(turn,stack_events(result))
            create=raw.index(words(5,1,0,66))
            for delta,value,key in ((1,0,"settings"),(2,2,"settings"),(4,bits(-1.),"position"),
                                    (9,bits(0.5),"settings"),(10,bits(2.),"source")):
                pos=create-delta*20+12
                stopped=execute(raw[:pos]+words(value)+raw[pos+4:],3)
                self.assertEqual(stopped["stop"]["reason"],"relative_creature_"+key)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("relative_handle",stopped)
            pos=raw.index(words(5,1,0,336))-8
            stopped=execute(raw[:pos]+words(9999)+raw[pos+4:],3)
            self.assertNotIn("relative_name",stopped)
            self.assertEqual(stopped["stop"]["reason"],"relative_creature_name_unverified")
            self.assertEqual(stopped["stack"],[[4,stopped["relative_handle"]],[1,9999]])
            self.assertIn(10,stack_events(stopped,pending_call=True))
            stopped["relative_handle"]=stopped["assigned_handle"]
            with self.assertRaises(ValueError):
                stack_events(stopped,pending_call=True)
            for number,(template,actions) in DELAYED.items():
                state=execute(program(template,delayed_settings=actions)[0])
                self.assertEqual(state["relative_leash_enabled"],int(number==431))
                self.assertEqual(state["relative_tattoo_one"],int(number==430))
                self.assertNotIn("placement105_tattoo_one",state)
                self.assertNotIn("placement105_leash",state)
                self.assertEqual(state["blocked_calls"],[])
                self.assertIn(11,stack_events(state))

    def test_ci_companion_sibling_calls_retain_task_order_and_caller_identity(self):
        from tools.ci_calls_probe import program,CASES,STAGGERED,SHARED
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            for number,(order,subtype,delay) in CASES.items():
                state=run(self.binary,"ci",program(number)[0],"probe-scene","auto",level,camera,terrain,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace")
                self.assertEqual(state["calls"],2)
                self.assertEqual(state["queued_tasks"],0)
                self.assertEqual(state["blocked_calls"],[])
                self.assertEqual(state["async_starts"],list(order))
                observed=[(call[0],call[1],call[2],args[0][1],results[0][1])
                          for call,(_,args,results) in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                          if call[-1]==214]
                expected=[]
                for parent in (False,True):
                    for i,script in enumerate(order):
                        handle,kind=(i+1,12) if script==2 else (3,subtype)
                        expected.append((3+delay+parent,(2 if parent else 4)+i,script if parent else 4,
                                         handle,kind))
                self.assertEqual(observed,expected)
            for number,(order,subtype,_) in STAGGERED.items():
                state=run(self.binary,"ci",program(number)[0],"probe-scene","auto",level,camera,terrain,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace")
                self.assertEqual(state["blocked_calls"],[])
                self.assertEqual(state["queued_tasks"],0)
                self.assertEqual(state["calls"],2)
                observations=[(call[0],call[1],args[0][1],results[0][1])
                              for call,(_,args,results) in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                              if call[-1]==214]
                later=1+order.index(2)
                self.assertEqual(observations,[(4,4,3,subtype),(5,2+order.index(3),3,subtype),
                                               (5,5,later,12),(6,2+order.index(2),later,12)])
            for number,(order,subtype,_) in SHARED.items():
                raw=program(number)[0]
                result=run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace")
                self.assertEqual(result["object_globals"],[[1,3]])
                self.assertEqual(result["calls"],2)
                self.assertEqual(result["blocked_calls"],[])
                self.assertFalse(result["queued_tasks"])
                self.assertEqual(dict(result["placement105_names"])[3],7008 if subtype==8 else 7022)
                self.assertEqual(result["async_starts"],list(order))
            raw=program(507)[0]
            offset=raw.index(words(2,1,7,0x3f800000))-8
            bad=raw[:offset]+words(0x3f800000)+raw[offset+4:]
            stopped=run(self.binary,"ci",bad,"probe-scene","auto",level,camera,terrain,
                        "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
            self.assertEqual(stopped["stop"]["reason"],"reference_index")

    def test_ci_settings_follow_the_bound_handle_after_yield(self):
        from tools.ci_settings_probe import program
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.ci_prefix_probe import stack_events
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,leash,tattoo in ((334,None,None),(420,0,None),(421,1,None),(422,None,1),
                                        (423,0,1),(424,0,1),(425,1,0)):
                data=execute(program(number)[0])
                ids=[3,2] if number in (424,425) else [1,3]
                for key,value in (("leash",leash),("tattoo_one",tattoo)):
                    entries=data.get("placement105_"+key,[])
                    self.assertEqual(entries,[] if value is None else [[i,value] for i in ids])
                self.assertIn(4,stack_events(data))
                self.assertEqual(data["blocked_calls"],[])
            for number,handle in ((426,3),(427,2)):
                raw=program(number)[0]
                bound=execute(raw)
                self.assertEqual(bound["placement105_tattoo_one"],[[handle,1]])
                self.assertEqual(bound["blocked_calls"],[])
                self.assertEqual(len([c for c in bound["sys_attempts"] if c[-1]==496]),1)
                offset=raw.index(words(2,1,7,bits(2.)))+12
                for bad in (1.,2.5,3.):
                    target=execute(raw[:offset]+words(bits(bad))+raw[offset+4:],3)
                    self.assertEqual(target["stop"]["reason"],"reference_index")
                    self.assertNotIn("placement105_tattoo_one",target)
            for number,turn in ((481,6),(482,5),(504,7),(505,8),(506,9)):
                delayed=execute(program(number)[0])
                self.assertEqual(delayed["placement105_leash"],[[3,0],[2,0]])
                self.assertEqual(delayed["placement105_tattoo_one"],[[3,1],[2,1]])
                events=[(call[0],call[-1],words_in[1][1]) for call,(_,words_in,_) in
                        zip(delayed["sys_attempts"],delayed["sys_stacks"],strict=True)
                        if call[-1] in (496,498)]
                self.assertEqual(events,[(4,498,3),(4,496,3),(turn,498,2),(turn,496,2)])
            from tools.ci_calls_probe import program as paired
            for actions in (((498,1),),((496,1,1),),((498,0),(496,0,1))):
                refused=execute(paired(333,settings=actions,first_delay=3)[0],3)
                self.assertEqual(refused["stop"]["reason"],"companion_setting_sequence")
                self.assertEqual(refused["stack"],refused["sys_stacks"][-1][1])
            too_late=execute(paired(333,settings=((498,0),(496,1,1)),first_delay=6)[0],3)
            self.assertEqual(too_late["stop"]["reason"],"companion_setting_age")
            self.assertEqual(too_late["stack"],[[6,0],[4,2]])
            self.assertEqual(too_late["placement105_leash"],[[3,0]])
            raw=program(423)[0]
            command=raw.index(words(5,1,0,496))
            for pos,value,key in ((command-8,2,"tattoo_index"),(command-52,1,"setting_arguments"),
                                  (command-28,bits(2.),"setting_arguments")):
                damaged=raw[:pos]+words(value)+raw[pos+4:]
                stopped=execute(damaged,3)
                self.assertEqual(stopped["stop"]["reason"],"companion_"+key)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertEqual(stopped["placement105_leash"],[[1,0]])
                self.assertNotIn("placement105_tattoo_one",stopped)

    def test_ci_relative_values_are_snapshotted_and_writes_are_paired(self):
        from tools.ci_relative_values_probe import program
        from tools.ci_relative_creature_probe import program as create
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for case,expected in ((448,[1049925287,0,1065353297]),(452,[1049925375,0,1065353270]),
                                  (454,[1049925375,0,1065353270]),(458,[1049925287,0,1065353297]),
                                  (459,[1049925287,0,1065353297]),(460,[1049925287,0,1065353297]),
                                  (449,[bits(1.),bits(.51),bits(.5)]),
                                  (450,[bits(.75),bits(.25),bits(.4)]),
                                  (451,[bits(1.),bits(.51),bits(.5)]),(457,[bits(1.),bits(.51),bits(.5)])):
                state=execute(program(case)[0])
                self.assertEqual(state["relative_values"],dict(zip(("18","19","20"),expected)))
                self.assertNotEqual(state["relative_handle"],state["assigned_handle"])
                self.assertNotIn("placement105_property8",state)
            changes=((20,.5),)
            for updates,actions,cause in (
                    (5,((19,.5),),"relative_property_value"),
                    (5,changes*2,"relative_property_repeat"),
                    (5,((20,float("inf")),),"relative_property_value"),
                    (5,((21,.5),),"unsupported_operation"),
                    (6,changes,"relative_property_age")):
                data=create(413,samples=updates,relative_changes=actions)[0]
                stopped=execute(data,3)
                self.assertEqual(stopped["stop"]["reason"],cause)
                if cause!="unsupported_operation":
                    self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
            data=create(413,samples=1,relative_changes=changes)[0]
            where=data.rindex(words(5,1,2,19))+12
            stopped=execute(data[:where]+words(18)+data[where+4:],3)
            self.assertEqual(stopped["stop"]["reason"],"companion_property_pair")
            self.assertNotIn("relative_values",stopped)
            for number,enabled in ((462,1),(463,0),(464,1),(465,1)):
                self.assertEqual(execute(program(number)[0])["relative_spell_immunity"],enabled)
            from tools.ci_relative_values_probe import CHANGES
            data=create(413,samples=5,relative_changes=CHANGES,switches=(2,),
                        delayed_settings=((498,0),(496,1,1)))[0]
            self.assertEqual(execute(data,3)["stop"]["reason"],"push_encoding")
            data=program(462)[0]
            where=data.index(words(5,1,0,524))-40+8
            stopped=execute(data[:where]+words(1)+data[where+4:],3)
            self.assertEqual(stopped["stop"]["reason"],"relative_immunity_arguments")
            self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
            for operations,settings,cause in (
                    ((1,),False,"context"),((1,1),True,"repeat"),((1,0,1),True,"repeat")):
                data=create(413,samples=5,relative_changes=CHANGES,switches=operations,
                            delayed_settings=((498,0),(496,1,1)) if settings else ())[0]
                stopped=execute(data,3)
                self.assertEqual(stopped["stop"]["reason"],"relative_immunity_"+cause)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])

    def test_ci_recipient_reads_are_local_guarded_and_read_only(self):
        from sdk.markers import words
        from tools.ci_action_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            files=[Path(work)/name for name in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(files,(level_bytes("ci"),editor("ci"),landscape()),strict=True):
                path.write_bytes(data)
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",*files,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace,markers",status=status)
            for case,keys in ((517,(1,)),(518,(35,32,1))):
                previous=execute(program(case)[0])
                state=execute(program(case,guard_keys=keys)[0])
                handle=state["relative_handle"]
                self.assertNotEqual(handle,state["assigned_handle"])
                self.assertTrue(state["completed"])
                for key in ("relative_values","relative_action","wait_updates","async_starts"):
                    self.assertEqual(state[key],previous[key])
                self.assertEqual([r[1:] for r in state["sys_references"]],
                                 [r[1:] for r in previous["sys_references"]])
                self.assertEqual(state["sys_references"][-1][1:],[14,handle,0])
                calls=[(a[1],a[-1],b) for a,b in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                       if a[0]==14]
                valid=["returned",[[4,handle]],[[6,1]]]
                expected=[(11,249,valid)]
                expected.extend((11,18,["returned",[[1,k],[4,handle]],[[2,bits(0. if k==35 else 1.)]]])
                                for k in keys)
                if case==518:
                    expected.append((12,249,valid))
                self.assertEqual(calls,expected)

            for keys,cause in (((1,1),"repeat"),((4,),"key"),((20,),"key")):
                state=execute(program(517,guard_keys=keys)[0],3)
                self.assertEqual(state["stop"]["reason"],"recipient_"+cause)
                self.assertEqual(state["stack"],[[1,keys[-1]],[4,state["relative_handle"]]])
            raw=program(517,guard_keys=(1,))[0]
            where=raw.rindex(words(5,1,0,18))
            target,=struct.unpack_from("<I",raw,where-3*20+12)
            for back,word,cause in ((0,19,"service"),(1,bits(2.),"operation"),
                                    (3,target-1,"validity"),(4,18,"validity")):
                bad=bytearray(raw)
                struct.pack_into("<I",bad,where-back*20+12,word)
                stopped=execute(bad,3)
                self.assertEqual(stopped["stop"]["reason"],"recipient_"+cause)
                if cause=="service":
                    self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                    self.assertEqual(stopped["stack"],[[1,1],[4,stopped["relative_handle"]]])
            def timed(case,delay):
                return program(case,guard_keys=(35,32,1),guard_delay=delay)[0]
            for case in (517,518):
                stopped=execute(timed(case,3.),3)
                parked=stopped["parked_recipient"]
                self.assertEqual(parked["handle"],stopped["relative_handle"])
                self.assertEqual((parked["task"],parked["update"],parked["seconds_bits"]),(11,14,bits(3.)))
                self.assertFalse(parked["wake_verified"])
                self.assertEqual(stopped["wait_updates"],[1])
                self.assertFalse(stopped["completed"])
                if case==517:
                    self.assertEqual(stopped["stop"]["reason"],"recipient_clock_required")
                    self.assertEqual(stopped["stop"]["pc"],parked["pc"])
                    self.assertEqual(stopped["stack"],[[2,bits(3.)]])
                    self.assertEqual(stopped["dispatch_update"],15)
                else:
                    self.assertEqual(stopped["stop"]["reason"],"follower_query_unverified")
                    self.assertEqual(stopped["sys_attempts"][-1][:3],[14,12,9])
                    self.assertEqual(stopped["sys_stacks"][-1],["stopped",[[4,stopped["assigned_handle"]]],[]])
                    self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
            self.assertEqual(execute(timed(518,2.),3)["stop"]["reason"],"recipient_timer")
            raw=bytearray(timed(518,3.))
            retry=raw.rindex(words(21,1,2,0))+32
            struct.pack_into("<I",raw,retry,struct.unpack_from("<I",raw,retry)[0]+1)
            self.assertEqual(execute(raw,3)["stop"]["reason"],"recipient_retry")

    def test_ci_action_request_records_a_marker_without_claiming_an_effect(self):
        from tools.ci_action_probe import program,PEERS,RECEIVERS
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace,markers",status=status)
            for case,x,z in ((466,4197581,4746445),(467,4197581,4746445),
                             (468,3943628,5100339),(469,3943628,5100339)):
                state=execute(program(case)[0])
                self.assertTrue(state["completed"])
                self.assertEqual(state["marker_offsets"],[[2,x,z,bits(23.)]])
                if case in (467,468):
                    self.assertEqual(state["relative_action"],
                                     {"code":189,"target":[x,z,bits(23.)],"effect_verified":False})
                    self.assertEqual([a[:2] for a in state["sys_attempts"] if a[-1]==72],[[11,2]])
                else:
                    self.assertNotIn("relative_action",state)
            raw,_=program(467)
            pos=raw.index(words(5,1,0,72))
            for back,field,value,cause in ((3,12,190,"variant"),(2,12,bits(1.),"target"),
                                          (4,12,bits(3.),"target"),(1,8,1,"arguments"),(7,12,0,"context")):
                damaged=bytearray(raw)
                struct.pack_into("<I",damaged,pos-back*20+field,value)
                stopped=execute(damaged,3)
                self.assertEqual(stopped["stop"]["reason"],"relative_action_"+cause)
                self.assertEqual(stopped["stack"],stopped["sys_stacks"][-1][1])
                self.assertNotIn("relative_action",stopped)
            for case,wake in ((470,19),(471,19),(472,18),(473,18),(510,17),(511,17),
                              (512,16),(513,14),(514,12),(515,13),(516,17),(517,12),(518,12)):
                raw,_=program(case)
                state=execute(raw)
                self.assertEqual(state["wait_updates"],[wake-11])
                peers=PEERS.get(case,())
                owner=2+len(peers)
                self.assertEqual([a[:2] for a in state["sys_attempts"] if a[-1]==20 and a[0]>=11],
                                 [[wake,owner],[wake+1,1]])
                self.assertEqual("relative_action" in state,case in (471,472,510) or case in PEERS)
                if case in (510,511) or case in PEERS:
                    self.assertEqual(state["calls"],2+sum(peers))
                    self.assertFalse(state.get("blocked_calls"))
                    task=owner+1+len(peers)
                    self.assertEqual([a[:2] for a in state["sys_attempts"] if a[-1] in (498,496)],
                                     [[10,task],[10,task]])
                if case in RECEIVERS:
                    reads=[args[0] for a,(_,args,_) in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                           if a[0]==wake+2 and a[-1]==249]
                    self.assertEqual(reads,[[4,state["relative_handle"]]]*RECEIVERS[case])
                pos=raw.index(words(21,1,2,0))
                altered=bytearray(raw)
                struct.pack_into("<I",altered,pos-8,bits(1.5))
                stopped=execute(altered,3)
                self.assertEqual(stopped["stop"]["reason"],"relative_wait_duration")
                self.assertEqual(stopped["stack"],[[2,bits(1.5)]])
                self.assertNotIn("wait_updates",stopped)
                altered=bytearray(raw)
                retry,=struct.unpack_from("<I",raw,pos+32)
                struct.pack_into("<I",altered,pos+32,retry+1)
                self.assertEqual(execute(altered,3)["stop"]["reason"],"wait_sequence")

            raw=program(516)[0]
            start=raw.index(words(24,2,1,4))
            replaced=execute(raw[:start-8]+words(bits(3.))+raw[start-4:],3)
            self.assertEqual(replaced["stop"]["reason"],"relative_start_argument")
            self.assertEqual(replaced["stack"],[[4,2]])
            binding=raw.rindex(words(3,2,2,1))
            invalid=execute(raw[:binding+4]+words(1)+raw[binding+8:],3)
            self.assertEqual(invalid["stop"]["reason"],"start_parameter_slot")
            self.assertEqual(invalid["stack"],[[4,invalid["relative_handle"]]])

    def test_ci_shared_alignment_is_paired_signed_and_scoped_to_subtype_16(self):
        from tools.ci_alignment_probe import source
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for variant,expected in (("observe",0),("negative",bits(-.7)),("positive",bits(.25))):
                data=execute(source(variant)[0])
                self.assertEqual(data["object_globals"],[[1,3]])
                self.assertEqual(data.get("placement105_property19",[]),[[3,expected]] if expected else [])
                self.assertNotIn("relative_handle",data)
                read=[("POP",3),("POP",19)]
                write=[("POP",expected),*read] if expected else []
                want=[*read,("PUSH",0,2),*write,*read,("PUSH",expected,2)]
                self.assertEqual(stack_events(data)[11][:len(want)],want)
            raw=source("negative")[0]
            start=len(b"LHVM"+words(8,1)+b"shared\0")+4
            def change(pc,value):
                at=start+20*pc+12
                return raw[:at]+words(value)+raw[at+4:]
            # Wrong property, interrupted pair, unobserved signed magnitude,
            # malformed NEG, substituted service or different settings.
            for pc,value,reason in ((71,18,"unsupported_operation"),(74,2,"duplicate_sequence"),
                                    (77,bits(.8),"alignment_pair"),(77,bits(.25),"alignment_pair"),
                                    (78,1,"alignment_pair"),(79,18,"alignment_pair"),
                                    (102,1,"unsupported_operation"),(105,0,"unsupported_operation")):
                with self.subTest(pc=pc,value=value):
                    result=execute(change(pc,value),3)
                    self.assertEqual(result["stop"]["reason"],reason)
                    self.assertNotIn("placement105_property19",result)

    def test_ci_unit_scale_after_alignment_stops_at_unverified_strength_draw(self):
        from tools.ci_alignment_probe import source
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for variant,pc in (("observe",86),("scale",90),("strength",92)):
                raw=source("negative",measure=variant)[0]
                stopped=execute(raw,3)
                pair=[[1,18],[4,3]]*(2 if variant=="strength" else 1)
                self.assertEqual(stopped["stop"]["reason"],"companion_strength_draw_unverified")
                self.assertEqual(stopped["sys_attempts"][-1],[11,3,3,pc,18])
                self.assertEqual(stopped["sys_stacks"][-1],["stopped",pair,[]])
                self.assertEqual(stopped["stack"],pair)
                self.assertNotIn("placement105_property18",stopped)
                projected=execute(source("negative",measure=variant,with_strength=False)[0])
                for data in (stopped,projected):
                    self.assertEqual(data["placement105_property19"],[[3,bits(-.7)]])
                    self.assertEqual(data.get("placement105_property8",[]),
                                     [] if variant=="observe" else [[3,bits(1.)]])
                tick=stack_events(projected)[11]
                self.assertEqual(tick[6:9],[("POP",3),("POP",8),("PUSH",bits(.25),2)])
                at=9 if variant=="observe" else 12
                self.assertEqual(tick[at:at+3],[("POP",3),("POP",8),
                                               ("PUSH",bits(.25 if variant=="observe" else 1.),2)])
            start=len(b"LHVM"+words(8,1)+b"shared\0")+4
            def change(pc,value):
                at=start+20*pc+12
                return raw[:at]+words(value)+raw[at+4:]
            # Move the unit setter before the alignment statement.
            def cut(pc):
                return start+20*pc
            earlier=raw[:cut(71)]+raw[cut(80):cut(88)]+raw[cut(71):cut(80)]+raw[cut(88):]
            for bad,reason in ((earlier,"companion_property_value"),(change(86,bits(.75)),"companion_property_value"),
                               (change(85,1),"companion_property_pair"),(change(87,18),"companion_property_pair")):
                data=execute(bad,3)
                self.assertEqual(data["stop"]["reason"],reason)
                self.assertNotIn("placement105_property8",data)
            self.assertEqual(execute(change(94,bits(.8)),3)["stop"]["reason"],"companion_property_pair")

    def test_ci_scale_control_cross_checks_measured_strength_without_using_a_default(self):
        from tools.ci_unit_scale_probe import saved_strength
        from tools.property_probe import bits
        cell=[65536,131072]
        def record(value):
            raw=bytearray(17+719)
            raw[:4]=words(105)
            for offset in (0,18,683):
                raw[17+offset:17+offset+8]=words(*cell)
            raw[17+166:17+170]=words(0xff01)
            raw[-4:]=words(value)
            return bytes(raw)
        def companion(value):
            return bytes(5211-17)+words(0,0,1)+bytes(20)+words(value)
        for value in (bits(.4),bits(.9)):
            self.assertEqual(saved_strength(record(value),cell,companion(value),5),value)
            for world,file in ((record(value),companion(0)),(record(value)*2,companion(value)),
                               (record(value)[:-1],companion(value)),(record(0x7fc00000),companion(0x7fc00000))):
                with self.assertRaises(ValueError):
                    saved_strength(world,cell,file,5)

    def test_ci_shared_alignment_checks_companion_layout_and_signed_value(self):
        from tools.check_stage import example,replace_word
        from tools.property_probe import bits
        tail=replace_word(example(stage=0),4543,6)[87:]
        name="Sample"
        prefix=words(50,16,0xfd0f0702)+bytes(16)+words(len(name))+name.encode("utf-16-le")+bytes(28)
        raw=prefix+tail
        raw=replace_word(replace_word(raw,len(raw)-17,2),len(raw)-685,bits(.25))
        def settings(data,error=False):
            return self.cli(data,"inspect-companion","ci","--placed-settings",error=error)
        for value in (0,bits(-.7),bits(.25)):
            changed=replace_word(raw,len(raw)-755,value)
            result=json.loads(settings(changed))
            self.assertEqual(result["property19_bits"],value)
            self.assertNotIn("relative_values",result)
        self.assertIn("companion_alignment",settings(replace_word(changed,len(raw)-755,bits(.7)),True))
        self.assertIn("companion_padding",settings(replace_word(changed,4,12),True))
        self.assertIn("companion_padding",settings(replace_word(changed,len(raw)-685,bits(1.)),True))
        self.assertIn("companion_padding",self.cli(changed,"inspect-companion","ci","--placed",error=True))

    def test_ci_opening_companions_keep_two_distinct_age_nine_profiles(self):
        from tools.ci_opening_companions_probe import source,after
        from tools.ci_opening_probe import advance,f32,FACTOR
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            origin=3314050119
            def execute(raw,status=0,rows=(origin,570,1709,2282)):
                model.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--ci-opening",model,"--session=0000,dialogue,empty-player,no-import,waits,trace",
                           status=status)
            initial=[]
            cursor=origin
            for i in range(1,1692):
                cursor=advance(cursor)
                if i in (550,1120,1691):
                    delta=f32(f32((cursor%65535)*f32(.2))*FACTOR)
                    initial.append(bits(f32(f32(f32(.23)+delta)-f32(.1))))
            for variant in ("observe","apply"):
                raw,count=source(variant,strict_end=True)
                state=execute(raw)
                events=stack_events(state,release_after_yield=True)
                self.assertEqual(state["instructions"],count+15)
                self.assertEqual(events[16],after(variant,initial)[0])
                self.assertEqual(events[17],[("POP",j) for j in (2,3,4)])
                self.assertEqual(state.get("placement105_actions",[]),[] if variant=="observe" else
                                 [[j,[[0],[21,22]]] for j in (2,3)])
                self.assertEqual(state.get("placement105_property19",[]),[] if variant=="observe" else
                                 [[2,bits(.3)],[3,bits(-.3)]])
                self.assertEqual(execute(source(variant)[0],3)["stop"]["reason"],"return_state")
            for rows in ((advance(origin),570,1709,2282),(origin,570,1709,2283),(origin,571,1709,2282)):
                failed=execute(raw,3,rows)
                self.assertEqual(failed["stop"]["pc"],220)
                self.assertEqual(failed["stack"],[[1,8],[4,2]])
                self.assertNotIn("placement105_property8",failed)
            def changed(pc,value):
                at=23+20*pc+12
                return raw[:at]+words(value)+raw[at+4:]
            for pc,value,reason in ((224,bits(1.),"opening_property_pair"),
                                    (232,bits(.25),"opening_property_pair"),
                                    (234,bits(3.),"opening_action_context"),
                                    (236,22,"opening_action_value"),(238,bits(10.),"opening_action_value"),
                                    (266,bits(.7),"opening_property_pair"),(275,bits(.9),"opening_property_pair")):
                failed=execute(changed(pc,value),3)
                self.assertEqual(failed["stop"]["reason"],reason)
                self.assertNotIn("placement105_property18",failed)

    def test_ci_opening_peer_distinguishes_property20_scale_and_weights(self):
        from tools.ci_opening_peer_probe import peer
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            model.write_bytes(b"0\t3314050119\n1\t570\n2\t1709\n3\t2282\n")
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--ci-opening",model,"--session=0000,dialogue,empty-player,no-import,waits,trace",
                           status=status)
            for weight in (1,10):
                raw,count=peer(weight)
                result=execute(raw)
                self.assertEqual(result["instructions"],count+15)
                self.assertEqual(result["placement105_property8"],[[2,bits(.9)],[3,bits(1.)]])
                self.assertEqual(result["placement105_property20"],[[4,bits(.3)]])
                self.assertEqual(result["placement105_property19"][-1],[4,0])
                self.assertEqual(result["placement105_action_weight"],[[4,bits(weight)]])
                self.assertEqual(result["placement105_actions"],[[j,[[0],[21,22]]] for j in (2,3,4)])
                events=stack_events(result,release_after_yield=True)
                self.assertEqual(sum(map(len,events.values())),266)
                self.assertEqual(events[16][-12:-3],[("POP",4),("POP",20),("PUSH",bits(.3),2),
                                 ("POP",4),("POP",19),("PUSH",0,2),
                                 ("POP",4),("POP",8),("PUSH",bits(.2),2)])
            for pc,value,reason in ((295,8,"unsupported_operation"),
                                    (301,bits(.2),"opening_property_pair"),
                                    (309,bits(.3),"opening_property_pair"),
                                    (313,22,"opening_action_value"),(315,bits(2.),"opening_action_value"),
                                    (321,bits(1.),"opening_action_value"),(327,0,"opening_action_value")):
                at=23+20*pc+12
                failed=execute(raw[:at]+words(value)+raw[at+4:],3)
                self.assertEqual(failed["stop"]["reason"],reason)
                self.assertEqual(failed["placement105_property8"],[[2,bits(.9)],[3,bits(1.)]])
                if pc<311:
                    self.assertNotIn("placement105_action_weight",failed)
            with self.assertRaises(ValueError):
                peer(2)

    def test_ci_opening_workers_bind_three_ordered_arguments_and_reuse_a_target(self):
        from tools.ci_opening_workers_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            model.write_bytes(b"0\t3314050119\n1\t570\n2\t1709\n3\t2282\n")
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--ci-opening",model,"--session=0000,dialogue,empty-player,no-import,waits,trace",
                           status=status)
            bindings=[3,5,7,3,2,5,4]
            releases=[3,5,7,2,4,6,*bindings]
            positions=[]
            for reverse in (False,True):
                raw,count=program(reverse)
                state=execute(raw)
                self.assertEqual((state["completed"],state["stack"],state["queued_tasks"]),(True,[],0))
                self.assertEqual(state["async_starts"],[2,3,3])
                self.assertEqual([state[k] for k in ("instructions","steps","handler_steps","yields","dispatch_update")],
                                 [515,496,19,19,17])
                self.assertEqual(state["sys_attempts"][-8][0:3],[16,1,1])
                calls=[(row[0],row[1],row[2],row[4]) for row in state["sys_attempts"][-7:]]
                self.assertEqual(calls,[(17,2,2,213)]*3+[(17,3,3,213),(17,3,3,20),(17,4,3,214),(17,4,3,20)])
                self.assertEqual(state["sys_references"][-20:],[[84,16,0,x] for x in bindings]+
                                 [[91,17,x,0] for x in releases])
                points=state["position_words"]
                self.assertEqual(points[9:],points[:6])
                positions.append([points[j:j+3] for j in (0,3,6)])
                events=stack_events(state)
                self.assertEqual(sum(map(len,events.values())),334)
                self.assertNotIn("placement105_links",state)
                for variant,target in (("second",5),("first",3)):
                    linked,_=program(reverse,link=variant)
                    result=execute(linked)
                    self.assertEqual(result["placement105_links"],[[7,target]])
                    self.assertEqual((result["instructions"],result["stack"],result["dispatch_update"]),(518,[],17))
                    self.assertEqual(result["sys_references"][-20:],[[85,16,0,x] for x in bindings]+
                                     [[92,17,x,0] for x in releases])
                    linked_events=stack_events(result)
                    self.assertEqual(linked_events[16][87:89],[("POP",target),("POP",7)])
                    del linked_events[16][87:89]
                    self.assertEqual(linked_events,events)
                    result["placement105_links"]=[[target,7]]
                    with self.assertRaises(ValueError):
                        stack_events(result)
                self.assertEqual(events[16][-7:],[("POP",x) for x in bindings])
                self.assertEqual(events[17][:8],[("POP",3),("PUSH",47,1),("POP",5),("PUSH",47,1),
                                                ("POP",7),("PUSH",12,1),("POP",3),("PUSH",47,1)])
                self.assertEqual(events[17][-13:],[("POP",x) for x in releases])
            self.assertEqual(positions[0],positions[1][::-1])
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[23:23+20*count])]
            at=code.index((24,2,1,2))
            child,shared=[j for j,x in enumerate(code) if j>at and x[0]==22]
            for pc,field,value,reason in (
                    (at-2,3,bits(2.),"source"), (at+1,3,bits(3.),"source"),
                    (at+2,3,bits(6.),"source"), (at+6,3,bits(5.),"source"),
                    (at+3,2,1,"source"), (at+7,3,bits(1.),"source"),
                    (at+4,3,2,"target"), (at+8,3,2,"target"),
                    (child+1,3,3,"target"), (child+4,1,1,"target"),
                    (shared+3,3,3,"target"), (shared+4,3,bits(1.),"target"),
                    (shared+17,3,10,"target"), (shared+18,1,1,"target")):
                offset=23+20*pc+4*field
                with self.subTest(pc=pc,field=field):
                    state=execute(raw[:offset]+words(value)+raw[offset+4:],3)
                    self.assertEqual(state["stop"]["reason"],"opening_start_"+reason)
                    self.assertEqual(state["stop"]["pc"],at)
                    self.assertNotIn("async_starts",state)
                    self.assertNotIn("queued_tasks",state)
                    self.assertEqual(state["stack"],[[4,3],[4,3 if pc==at-2 else 5],[4,7]])

            with self.assertRaises(ValueError):
                program(link="peer")
            linked,count=program(link="second")
            code=[x[:4] for x in struct.iter_unpack("<5I",linked[23:23+20*count])]
            at=code.index((5,1,0,473))
            for pc,field,value,reason in (
                    (at-2,3,bits(2.),"source"), (at-2,3,bits(3.),"source"),
                    (at-1,3,bits(4.),"source"), (at-1,3,bits(6.),"source"),
                    (at,2,2,"context")):
                offset=23+20*pc+4*field
                with self.subTest(pc=pc,field=field,value=value):
                    result=execute(linked[:offset]+words(value)+linked[offset+4:],3)
                    self.assertEqual(result["stop"]["reason"],"opening_link_"+reason)
                    self.assertEqual(result["stop"]["pc"],at)
                    self.assertNotIn("placement105_links",result)
                    self.assertEqual(result["stack"],result["sys_stacks"][-1][1])
                    self.assertEqual(len(result["stack"]),2)
            offset=23+20*(at+1)
            repeated=linked[:offset]+linked[offset-60:offset]+linked[offset+60:]
            state=execute(repeated,3)
            self.assertEqual(state["stop"]["reason"],"opening_link_context")
            self.assertEqual(state["placement105_links"],[[7,5]])
            self.assertEqual(state["stack"],[[4,7],[4,5]])

    def test_ci_opening_link_checks_record_slot_and_world_identity_separately(self):
        from tools.ci_opening_workers_probe import file_link,world_link
        cells=[[23452,29949],[33984,33106],[56642,44253]]
        ids=[895,647,1500]
        world=bytearray(4200)
        for i,(cell,handle) in enumerate(zip(cells,ids,strict=True),1):
            anchor=1024*i
            start=anchor-32
            world[start-21:start-13]=words(handle,105)
            world[anchor+158:anchor+170]=words(50,0,0xff00+i)
            for pos in (start,start+18,anchor+683):
                world[pos:pos+8]=words(*cell)
        for slot in (0,1,2):
            record=bytearray(96)
            suffix=(1,slot,1,0x7f7fffff) if slot else (0,0xffffffff,0,0)
            record[-65:-33]=words(0,0x3f800000,0,*suffix,0)
            world[anchor+739:anchor+747]=words(1,ids[slot-1]) if slot else words(0,0)
            file_link(record,slot)
            world_link(world,cells,slot)
            with self.assertRaises(ValueError):
                file_link(record,(slot+1)%3)
            with self.assertRaises(ValueError):
                world_link(world,cells,(slot+1)%3)
        for index in (1024+739,anchor+743,anchor+683,anchor+158,2048-32-21):
            wrong=world.copy()
            wrong[index]^=1
            with self.assertRaises(ValueError):
                world_link(wrong,cells,2)

    def test_ci_opening_home_is_separate_from_position_and_distance(self):
        from tools.ci_opening_workers_probe import HOME_CASES,program
        from tools.ci_opening_home_probe import home_cells
        from tools.ci_prefix_probe import stack_events
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            model.write_bytes(b"0\t3314050119\n1\t570\n2\t1709\n3\t2282\n")
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--ci-opening",model,"--session=0000,dialogue,empty-player,no-import,waits,trace",
                           status=status)
            baseline=execute(program(link="second")[0])
            self.assertNotIn("placement105_home",baseline)
            self.assertNotIn("placement105_distance",baseline)
            for number,(xyz,distance) in HOME_CASES.items():
                raw,count=program(link="second",home=number)
                state=execute(raw)
                self.assertEqual(state["instructions"],count+51)
                self.assertEqual((state["dispatch_update"],state["stack"],state["queued_tasks"]),(17,[],0))
                self.assertEqual(state["placement105_links"],[[7,5]])
                self.assertEqual(state["placement105_home"],[[7,*home_cells(xyz),0]])
                self.assertEqual(state["placement105_positions"],baseline["placement105_positions"])
                if number==580:
                    self.assertNotIn("placement105_distance",state)
                else:
                    self.assertEqual(state["placement105_distance"],[[7,bits(350. if number==581 else 137.)]])
                events=stack_events(state)
                self.assertEqual(sum(map(len,events.values())),356 if number==580 else 358)
                at=97 if distance is None else 99
                self.assertEqual(events[16][at:at+4],[("POP",7)]+[
                    ("PUSH",v,3) for v in state["placement105_positions"][2]])
                self.assertEqual(events[17][-8],("POP",8))
            self.assertEqual(home_cells(HOME_CASES[582][0]),[4557223,4940189])
            with self.assertRaises(ValueError):
                program(link="first",home=580)
            with self.assertRaises(ValueError):
                program(link="second",home=583)
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[23:23+20*count])]
            home=code.index((5,1,0,216))
            for delta,field,value,reason in (
                    (-5,3,bits(2.),"opening_home_arguments"),
                    (-3,3,bits(2.),"opening_home_source"),
                    (-2,3,bits(5.),"opening_home_arguments"),
                    (-2,3,bits(7.),"opening_home_arguments"),
                    (0,2,2,"opening_home_context"),
                    (1,3,bits(3.),"opening_home_source"),
                    (2,3,bits(349.),"opening_home_distance"),
                    (2,3,bits(137.),"opening_home_distance"),
                    (2,3,0x7fc00000,"opening_home_distance"),
                    (4,3,bits(2.),"placement105_age")):
                off=23+20*(home+delta)+4*field
                with self.subTest(delta=delta,value=value):
                    result=execute(raw[:off]+words(value)+raw[off+4:],3)
                    self.assertEqual(result["stop"]["reason"],reason)
                    self.assertEqual(result["stack"],result["sys_stacks"][-1][1])
                    if delta<=0:
                        self.assertNotIn("placement105_home",result)
                    if delta<=2:
                        self.assertNotIn("placement105_distance",result)
            # The same repeated query is outside the one measured read.
            off=23+20*(home+4)
            end=off+5*20
            delayed=execute(raw[:end]+raw[off:end]+raw[end+5*20:],3)
            self.assertEqual(delayed["stop"]["reason"],"placement105_age")
            self.assertEqual(delayed["stack"],[[4,7]])

    def _ci_opening_release(self,root):
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        level,camera,terrain,model=(root/name for name in ("local.txt","pose.edt","ground.lnd","counts.tsv"))
        level.write_bytes(level_bytes("ci"))
        camera.write_bytes(editor("ci"))
        terrain.write_bytes(landscape())
        model.write_bytes(b"0\t3314050119\n1\t570\n2\t1709\n3\t2282\n")
        def execute(raw,status=0):
            return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                       "--ci-opening",model,"--session=0000,dialogue,empty-player,no-import,waits,trace",
                       status=status)
        return execute

    def test_ci_opening_worker_retains_reference_across_the_release_request(self):
        from tools.ci_opening_workers_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            execute=self._ci_opening_release(Path(work))
            for number in (587,588):
                raw,count=program(link="second",home=581,worker=number)
                result=execute(raw)
                self.assertEqual(result["async_starts"],[2,3,3,4])
                self.assertEqual(result["instructions"],count+51)
                self.assertEqual(result["sys_attempts"][-1][:3],[17,5,4])
                self.assertEqual(result["sys_stacks"][-1],["returned",[[4,7]],[[1,12]]])
                self.assertEqual(result.get("placement105_release_request"),7 if number==588 else None)
                events=stack_events(result)
                self.assertEqual(events[16][-8:],[("POP",i) for i in [3,5,7,3,2,5,4,7]])
                self.assertEqual(sum(map(len,events.values())),358 if number==587 else 359)
                self.assertEqual(events[17][-1],("POP",7))
            for bad in (580,582):
                with self.assertRaises(ValueError):
                    program(link="second",home=bad,worker=588)
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[23:23+20*count])]
            at=code.index((24,2,1,4))
            child=max(i for i,row in enumerate(code) if row[0]==22)
            for pc,field,value,reason in (
                    (at-3,3,bits(137.75),"home_start_argument"),
                    (at-1,3,bits(2.),"home_start_argument"),
                    (at,3,3,"home_start_target"),
                    (child+1,2,1,"home_start_target"),
                    (child+2,1,1,"home_start_target"),
                    (at+1,3,bits(3.),"home_release_context"),
                    (at+2,2,2,"home_release_context")):
                with self.subTest(pc=pc):
                    offset=23+20*pc+4*field
                    failed=execute(raw[:offset]+words(value)+raw[offset+4:],3)
                    self.assertEqual(failed["stop"]["reason"],reason)
                    self.assertEqual(failed["stop"]["pc"],at+2 if reason=="home_release_context" else at)
                    self.assertEqual(failed["async_starts"],[2,3,3,4] if reason=="home_release_context" else [2,3,3])
                    self.assertEqual(len(failed["stack"]),1)
                    self.assertNotIn("placement105_release_request",failed)

            # Registration has no immediate branch, yield or stack operand.
            # The next START remains blocked with its marker still on the stack.
            raw,count=program(link="second",home=581,worker=588,protected=True)
            begin=raw.index(b"stop\0")+9
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[begin:begin+20*count])]
            at=max(i for i,op in enumerate(code) if op==(5,1,0,152))+1
            handler=code[at][3]
            state=execute(raw,3)
            self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("loop_context",at+14))
            self.assertEqual(state["stack"],[[4,2]])
            self.assertEqual(state["async_starts"],[2,3,3,4])
            self.assertEqual(state["sys_attempts"][-1],[16,1,1,at-1,152])
            self.assertEqual(state["placement105_release_request"],7)
            for pc,field,value in (
                    (at+2,3,bits(3.)),(at+8,3,bits(2.)),(at+11,3,bits(1.)),
                    (at+13,3,bits(7.)),(handler-1,3,at),(handler,3,bits(2.)),
                    (handler+3,3,bits(3.)),(handler+6,0,12),(handler+7,3,handler+14),
                    (handler+9,3,28),(handler+13,0,27),(handler+15,0,26)):
                with self.subTest(guard=pc):
                    offset=begin+20*pc+4*field
                    failed=execute(raw[:offset]+words(value)+raw[offset+4:],3)
                    self.assertEqual((failed["stop"]["reason"],failed["stop"]["pc"]),("handler_context",at))
                    self.assertEqual(failed["stack"],[])
                    self.assertEqual(state["instructions"],failed["instructions"]+14)
                    for key in ("sys_attempts","sys_stacks","async_starts","queued_tasks","dispatch_update",
                                "placement105_release_request"):
                        self.assertEqual(state[key],failed[key])

    def test_ci_opening_observer_requires_sleep_order_and_distinct_receivers(self):
        from tools.ci_opening_workers_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            execute=self._ci_opening_release(Path(work))
            def observer(n):
                return program(link="second",home=581,worker=588,observer=n)
            for number,steps,total in ((627,618,366),(633,666,402)):
                raw,count=observer(number)
                state=execute(raw)
                trace=stack_events(state)
                self.assertEqual((state["dispatch_update"],state["instructions"],state["wait_updates"]),
                                 (23,steps,[6]))
                self.assertEqual(sum(map(len,trace.values())),total)
                self.assertEqual([x[:2] for x in state["sys_attempts"] if x[-1]==163],[[17,3],[17,4]])
                self.assertEqual(trace[23][-3:],[("POP",i) for i in (3,5,7)])
                for key,value in ((32,bits(1.)),(35,0)):
                    rows=[[3,value],[5,value]] if number==633 else []
                    self.assertEqual(state.get(f"placement105_property{key}",[]),rows)
            for value in (True,627.,628):
                with self.assertRaises(ValueError):
                    observer(value)
            with self.assertRaises(ValueError):
                program(link="second",home=581,worker=587,observer=627)
            start=raw.index(words(count))+4
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[start:start+20*count])]
            pause=code.index((21,1,2,0))
            fire=code.index((5,1,0,163))
            for pc,value,reason in ((pause-1,bits(2.),"handler_context"),
                                    (pause+1,pause-2,"handler_context"),
                                    (pause+4,bits(1.),"handler_context"),
                                    (fire-1,bits(3.),"watch_wait_order"),
                                    (fire+2,35,"watch_wait_order"),(fire+8,0,"watch_wait_order"),
                                    (fire+11,bits(3.),"watch_wait_order")):
                with self.subTest(pc=pc):
                    at=start+20*pc+12
                    stopped=execute(raw[:at]+words(value)+raw[at+4:],3)
                    self.assertEqual(stopped["stop"]["reason"],reason)
                    self.assertNotIn("placement105_property32",stopped)
            i=next(i for i,row in enumerate(state["sys_attempts"]) if row[-1]==163)
            for id_,value in ((3,1),(7,0),(0,0)):
                stacks=list(state["sys_stacks"])
                stacks[i]=["returned",[[4,id_]],[[6,value]]]
                with self.assertRaises(ValueError):
                    stack_events(dict(state,sys_stacks=stacks))

    def test_ci_opening_timer_worker_binds_marker_after_older_siblings(self):
        from tools.ci_opening_workers_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        with tempfile.TemporaryDirectory() as work:
            execute=self._ci_opening_release(Path(work))
            raw,count=program(link="second",home=581,worker=588,timers=True)
            begin=raw.index(b"gate\0")+9
            code=[x[:4] for x in struct.iter_unpack("<5I",raw[begin:begin+20*count])]
            at=code.index((24,2,1,5))
            child=max(i for i,row in enumerate(code) if row[0]==22)
            handler=code[at-14][3]
            state=execute(raw,3)
            self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("handler_context",handler))
            # First visit takes the false OR, visits the outer handler and
            # retries the signal. The second visit has no parked worker.
            self.assertEqual((state["dispatch_update"],state["active_task"],state["stack"]),(18,1,[]))
            self.assertEqual((state["async_starts"],state["queued_tasks"]),([2,3,3,4,5],0))
            self.assertEqual((state["instructions"],state["handler_steps"],state["yields"]),(552,30,22))
            before=[row for row in state["sys_attempts"] if row[0]<=16]
            self.assertEqual(before[-2:],[[16,6,5,child+i,139] for i in (5,8)])
            self.assertEqual([(t,task,service) for t,task,_,_,service in state["sys_attempts"][len(before):]],
                             [(17,2,213)]*3+[(17,3,213),(17,3,20),(17,4,214),(17,4,20),(17,5,213)])
            self.assertEqual(stack_events(state)[17][-11:],
                             [("POP",i) for i in (3,5,7,3,2,5,4,7,2,9,10)])
            self.assertEqual(stack_events(state)[16][-15:],[("POP",i) for i in (3,5,7,3,2,5,4,7,2,0)]+
                             [("PUSH",9,4),("POP",9),("POP",0),("PUSH",10,4),("POP",10)])
            for pc,field,value in (
                    (at-1,3,bits(10.)),(at,3,4),(at+1,3,bits(2.)),(at+1,3,bits(4.)),
                    (at+2,3,bits(2.)),(at+3,0,15),(at+4,3,at+2),
                    (child+1,3,3),(child+2,3,bits(1.)),(child+5,3,140),
                    (child+7,3,bits(1.)),(child+9,3,4),(child+10,1,1),(code[child][3],0,26)):
                with self.subTest(worker=pc,field=field,value=value):
                    offset=begin+20*pc+4*field
                    failed=execute(raw[:offset]+words(value)+raw[offset+4:],3)
                    self.assertEqual((failed["stop"]["reason"],failed["stop"]["pc"]),("loop_context",at))
                    self.assertEqual(failed["stack"],[[4,4 if pc==at-1 else 2]])
                    self.assertEqual((failed["async_starts"],failed["queued_tasks"]),([2,3,3,4],4))
                    self.assertEqual(failed["dispatch_update"],16)
                    self.assertEqual(failed["sys_attempts"],before[:-2])
            # A second yield keeps the timer references alive, but does
            # not extend the approved first visit into another update.
            later=bytearray(raw)
            for pc in (child,child+12):
                struct.pack_into("<I",later,begin+20*pc+12,code[pc][3]+1)
            struct.pack_into("<I",later,begin-4,count+1)
            extra=begin+20*(child+11)
            later[extra:extra]=words(25,2,1,0,child+12)
            again=execute(later,3)
            self.assertEqual(again["stop"],state["stop"])
            self.assertEqual((again["dispatch_update"],again["active_task"],again["stack"]),(18,1,[]))
            self.assertEqual((again["queued_tasks"],again["yields"]),(1,23))
            self.assertEqual(again["sys_attempts"],state["sys_attempts"])
            self.assertEqual(stack_events(again)[17],stack_events(state)[17][:-3])

    def test_ci_opening_retry_trace_separates_handler_order_from_gate_timing(self):
        from tools.ci_opening_retry_probe import program,compare,expected
        from tools.property_probe import bits
        for early,count in ((False,142),(True,104)):
            raw,size=program(early)
            self.assertEqual(size,114)
            assembly=subprocess.run([self.binary,"lift","ci"],input=raw,timeout=3,
                                    check=True,capture_output=True).stdout
            self.assertEqual(subprocess.run([self.binary,"assemble","ci"],input=assembly,
                                          timeout=3,check=True,capture_output=True).stdout,raw)
            frames=expected(early)
            self.assertEqual([(t,row[2][1]) for t,row in frames.items()],
                             [(2,bits(511.))]+([] if early else [(3,bits(511.))]))
            self.assertEqual(sum(map(len,frames.values())),45 if early else 63)
            compare(early,frames,count)
            with self.assertRaises(ValueError):
                compare(early,frames,count+1)
            first=frames[2]
            for bad in (first[9:18]+first[:9]+first[18:],first[:-1],
                        first[:5]+[("PUSH",1,2)]+first[6:],
                        first[:2]+[("POP",bits(515.))]+first[3:]):
                with self.assertRaises(ValueError):
                    compare(early,{**frames,2:bad},count)
            with self.assertRaises(ValueError):
                compare(early,{**frames,4:first},count)

    def test_ci_named_orders_preserve_receiver_layout_and_membership(self):
        from tools.check_stage import example,replace_word
        from tools.ci_named_actions_probe import ORDER,compare_target
        from tools.property_probe import bits
        name="Sample"
        shift=87-60-2*len(name)
        def record(keys,first=()):
            tail=replace_word(example(first,keys,stage=0),4543,6)[87:]
            prefix=words(50,16,0xfd0f0702)+bytes(16)+words(len(name))+name.encode("utf-16-le")+bytes(28)
            raw=prefix+tail
            for offset,value in ((17,2),(755,bits(-.7)),(735,bits(1.)),(685,bits(.25))):
                raw=replace_word(raw,len(raw)-offset,value)
            for key in keys:
                raw=replace_word(raw,4623-shift+key*8,key+1)
            return raw
        def settings(data,error=False):
            return self.cli(data,"inspect-companion","ci","--placed-settings",error=error)
        empty,_=compare_target(record(()),len(name),())
        for keys in (ORDER,ORDER[::-1]):
            raw=record(keys)
            self.assertEqual(compare_target(raw,len(name),keys)[0],empty)
            data=json.loads(settings(raw))
            self.assertEqual(data["action_lists"],[[],list(keys)])
            self.assertEqual(data["property19_bits"],bits(-.7))
            self.assertEqual(data["property8_bits"],bits(.25))
            self.assertNotIn(name.encode(),settings(raw))
            self.cli(raw,"inspect-companion","ci","--placed",error=True)
        for keys in (ORDER[:-1],(1,2,2,5,22),(1,4,2,5,22),(1,2,4,5,21),ORDER+(21,)):
            settings(record(keys),True)
        settings(record(ORDER,(1,)),True)
        raw=record(ORDER)
        for offset,value,reason in ((4,12,"companion_actions"),(len(raw)-735,0,"named_strength"),
                                    (len(raw)-685,bits(1.),"named_scale"),
                                    (len(raw)-755,0,"named_alignment"),
                                    (len(raw)-747,12,"named_stage"),
                                    (4623-shift+8,0,"named_category"),
                                    (4623-shift+24,1,"named_category")):
            changed=replace_word(raw,offset,value)
            error=settings(changed,True)
            self.assertIn(reason,error)
        disabled=replace_word(replace_word(raw,8,0xfd0f0700),len(raw)-17,0)
        settings(disabled,True)
        self.cli(example((),ORDER),"inspect-companion","ci",error=True)
        with self.assertRaises(ValueError):
            compare_target(raw,len(name),ORDER[::-1])

    def test_ci_named_orders_do_not_bypass_the_opening_clock(self):
        from tools.ci_named_actions_probe import program
        from tools.ci_alignment_probe import source
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            for number in (537,549,550):
                raw,count=program(number)
                self.assertEqual(count,146 if number==537 else 176)
                state=run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
                self.assertEqual(state["stop"]["reason"],"companion_strength_draw_unverified")
                self.assertEqual(state["stack"],[[1,18],[4,3]]*2)
                self.assertNotIn("placement105_actions",state)
        for keys in ((1,2),(1,2,4,22,5)):
            with self.assertRaises(ValueError):
                source("negative",measure="strength",actions=keys)

    def test_ci_companion_property_and_action_are_scoped_to_the_named_target(self):
        from tools.ci_attribute_probe import program
        from tools.ci_calls_probe import program as calls
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        from tools.ci_prefix_probe import stack_events
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,counts in ((432,66),(433,78),(434,83),(435,83),(436,101),(437,96)):
                data=execute(program(number)[0])
                self.assertEqual(sum(map(len,stack_events(data).values())),counts)
                self.assertFalse(data["blocked_calls"])
                self.assertEqual(data.get("placement105_actions",[]),
                                 [[3 if number!=435 else 2,[[],[21]]]] if number in (434,435,436) else [])
                if number in (436,437):
                    ids=[1,3] if number==436 else [3,2]
                    expected=[[handle,bits(v)] for handle,v in zip(ids,(.6,.8))]
                    self.assertEqual(data["placement105_property8"],expected)
                    for turn in (6,7,8):
                        self.assertEqual([[before[1][1],after[-1][1]] for call,(_,before,after) in
                                          zip(data["sys_attempts"],data["sys_stacks"],strict=True)
                                          if call[0]==turn and call[-1]==18],expected)
            raw=program(434)[0]
            setter=raw.index(words(5,1,2,19))
            action=raw.index(words(5,1,0,68))
            for offset,value,cause in ((setter+12,18,"companion_property_pair"),
                                       (setter-8,bits(.45),"companion_property_value"),
                                       (action-48,22,"placed_action_value"),
                                       (action-8,bits(.5),"placed_action_value")):
                damaged=raw[:offset]+words(value)+raw[offset+4:]
                stopped=execute(damaged,3)
                self.assertEqual(stopped["stop"]["reason"],cause)
                self.assertNotIn("placement105_actions",stopped)
            later=calls(334,properties=((.6,None),(.8,21)),property_delay=4)[0]
            self.assertEqual(execute(later,3)["stop"]["reason"],"companion_property_context")

    def test_ci_companion_assignment_and_switch_follow_the_subtype_and_saved_index(self):
        from tools.ci_batch_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.check_placement105 import record
        from tools.placement105_probe import inspect
        from tools.placement_probe import coordinate_file
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("level.txt","pose.edt","ground.lnd","copy.sav"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,expected in ((327,[]),(328,[]),(329,[[3,0],[4,0]]),
                                    (330,[[3,1],[4,1]]),(331,[[3,1],[4,0]])):
                state=execute(program(number)[0])
                self.assertEqual(state.get("placement105_switches",[]),expected)
                self.assertEqual(state["valid_reads"],[1]*4)
            a,b=state["placement105_cells"]
            def flagged(cell,index,mask):
                raw=record(cell,index+7,index)
                return raw[:13]+words(mask)+raw[17:]
            header=world("ci")
            first=flagged(a,0,0x40000000)
            save.write_bytes(header+first+flagged(b,1,0x48000000))
            result=inspect(self.binary,level,terrain,save,[b,a],switches=True)
            self.assertEqual(result["switches"],[0,1])
            self.assertEqual(result["subtypes"],[12,12])
            self.assertNotIn("switches",inspect(self.binary,level,terrain,save,[b,a]))
            # A global reference changes the second record only. Neither
            # ordinary placement inspection nor a partial tail can pass.
            second=flagged(b,1,0x40000000)
            shared=(second[:30]+bytes([6])+words(0xa34)+second[35:]+bytes(52)+
                    words(1)+bytes(20)+words(1)+bytes(16)+words(0xffffffff,0,9))
            save.write_bytes(header+first+shared)
            pair=inspect(self.binary,level,terrain,save,[b,a],shared=True)
            self.assertEqual(pair["record_variants"],[6,0])
            self.assertEqual(pair["record_indices"],[1,0])
            self.assertEqual(pair["subtypes"],[16,12])
            self.assertFalse(pair["world_loaded"] or pair["executed"])
            self.assertNotIn("property19_bits",pair)
            from tools.property_probe import bits
            def marked(raw,scale,alignment=0):
                result=bytearray(raw.ljust(17+731,b"\0"))
                result[13:17]=words(0xc0000000)
                result[55:59]=words(bits(scale))
                result[17+695:17+731]=words(bits(1.),0,0,0,1,0,bits(scale),alignment,bits(1.))
                return bytes(result)
            left,right=marked(first,.2),marked(shared,.25,bits(-.7))
            save.write_bytes(header+left+right)
            result=inspect(self.binary,level,terrain,save,[b,a],shared=True)
            self.assertEqual(result["property19_bits"],[bits(-.7),0])
            self.assertEqual(result["property8_bits"],[bits(.25),bits(.2)])
            for bad,reason in ((first+right,"placement_alignment_pair"),
                               (left+marked(shared,.25,bits(-.8)),"placement_alignment"),
                               (marked(first,.2,bits(.25))+right,"placement_alignment"),
                               (left+marked(shared,.2),"placement_alignment_layout"),
                               (left+right[:55]+words(0)+right[59:],"placement_alignment_layout")):
                save.write_bytes(header+bad)
                with self.assertRaisesRegex(ValueError,reason):
                    inspect(self.binary,level,terrain,save,[a,b],shared=True)
            save.write_bytes(header+first+shared)
            with self.assertRaisesRegex(ValueError,"placement_record"):
                inspect(self.binary,level,terrain,save,[b,a],switches=True)
            for bad,reason in ((shared[:-1],"placement_shared_tail"),
                               (shared[:-12]+bytes(12),"placement_shared_tail"),
                               (shared[:30]+bytes([5])+shared[31:],"placement_record"),
                               (second,"placement_shared_pair")):
                save.write_bytes(header+first+bad)
                with self.assertRaisesRegex(ValueError,reason):
                    inspect(self.binary,level,terrain,save,[a,b],shared=True)
            save.write_bytes(header+first+flagged(b,1,0xc0000000))
            result=json.loads(self.cli(coordinate_file([b,a]),"inspect-placements","ci",level,terrain,save,
                                       "--layout=105-settings"))
            self.assertEqual(result["switches"],[1,1])
            self.assertEqual(result["leash_enabled"],[0,1])
            self.assertEqual(result["record_indices"],[1,0])
            with self.assertRaisesRegex(ValueError,"placement_switch"):
                inspect(self.binary,level,terrain,save,[a,b],switches=True)
            def property_copy(raw,error=False):
                save.write_bytes(header+raw)
                return self.cli(coordinate_file([a]),"inspect-placements","ci",level,terrain,save,
                                "--layout=105-property8",error=error)
            scalar=words(0x3f000000)
            pair=first[:55]+scalar+first[59:]+bytes(24)+scalar
            self.assertEqual(json.loads(property_copy(pair))["property8_bits"],[0x3f000000])
            self.assertIn("placement_scalar_extent",property_copy(pair[:-1],True))
            self.assertIn("placement_scalar_copy",property_copy(pair[:-4]+words(0),True))
            invalid=words(0x7f800000)
            self.assertIn("placement_scalar_copy",property_copy(pair[:55]+invalid+pair[59:-4]+invalid,True))
            save.write_bytes(header+first[:31]+words(0xa3c)+first[35:])
            self.assertEqual(inspect(self.binary,level,terrain,save,[a],switches=True)["subtypes"],[8])
            save.write_bytes(header+first[:31]+words(0xa30)+first[35:])
            with self.assertRaisesRegex(ValueError,"placement_record"):
                inspect(self.binary,level,terrain,save,[a],switches=True)
            before=header+flagged(a,0,0x44000000)
            save.write_bytes(before)
            proc=subprocess.run([self.binary,"inspect-placements","ci",level,terrain,save,"--layout=105-switch"],
                                input=coordinate_file([a]),timeout=4,capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertIn(b"placement_switch",proc.stderr)
            self.assertFalse(proc.stdout)
            self.assertEqual(save.read_bytes(),before)
            raw=program(331)[0]
            for old,new,reason in (
                    (words(2,1,1,7008),words(2,1,1,7022),"companion_name_unverified"),
                    (words(2,1,6,1),words(2,1,1,1),"companion_switch"),
                    (words(2,1,1,47),words(2,1,1,12),"reference_index")):
                failed=execute(raw.replace(old,new,1),3)
                self.assertEqual(failed["stop"]["reason"],reason)
                self.assertNotIn("placement105_switches",failed)

    def test_ci_companion_call_keeps_names_and_resumes_the_caller_after_release(self):
        from tools.ci_child_probe import program,CASES,bits
        from tools.ci_names_probe import CASES as assignments
        from tools.ci_batch_probe import program as batch
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,(source,order,delay) in CASES.items():
                state=execute(program(number)[0])
                self.assertEqual(state["calls"],len(order))
                self.assertEqual(state["placement105_names"],[list(p) for p in dict(assignments[source]).items()])
                expected=[]
                for i,slot in enumerate(order):
                    child=3+i*(delay+1)+delay
                    for tick in (child,child+1):
                        expected.extend([(tick,slot,47 if slot<=2 else 12),(tick,slot,12)])
                observed=[(call[0],args[0][1],results[0][1])
                          for call,(_,args,results) in zip(state["sys_attempts"],state["sys_stacks"],strict=True)
                          if call[-1] in (213,214)]
                self.assertEqual(observed,expected)
            siblings=execute(batch(326)[0])
            self.assertEqual(len(siblings["placement_cells"]),4)
            self.assertEqual(len(siblings["placement_changes"]),8)
            raw=program(323)[0]
            at=raw.index(words(24,1,1,2))
            scalar=raw[:at-20]+words(2,1,2,bits(1.))+raw[at-4:]
            failed=execute(scalar,3)
            self.assertEqual(failed["stop"]["reason"],"call_companion_required")
            self.assertEqual(failed["stack"],[[2,bits(1.)]])
            bind=raw.index(words(3,2,2,1),at)
            failed=execute(raw[:bind+12]+words(2)+raw[bind+16:],3)
            self.assertEqual(failed["stop"]["reason"],"call_parameter_slot")
            self.assertEqual(failed["stack"],[[4,1]])

    def test_ci_companion_placed_layout_keeps_private_units_out_of_output(self):
        from tools.check_stage import example,replace_word
        tail=replace_word(example(),4543,6)[87:]
        for kind,name in ((12,"Sample"),(12,"ExampleA"),(12,"ExampleAB"),(1,"Test"),(1,"Sample"),(1,"Example")):
            prefix=words(50,kind)+bytes(20)+words(len(name))+name.encode("utf-16-le")+bytes(28)
            raw=prefix+tail
            out=self.cli(raw,"inspect-companion","ci","--placed")
            self.assertNotIn(name.encode(),out)
            result=json.loads(out)
            self.assertEqual(result["placed_name_units"],len(name))
            self.assertEqual(result["placed_subtype"],kind)
            self.assertEqual(result["learning_enabled"],[0,0])
            for value in (0,2):
                marked=replace_word(replace_word(raw,8,0xfd0f0700|value),len(raw)-17,value)
                def settings(data,error=False):
                    return self.cli(data,"inspect-companion","ci","--placed-settings",error=error)
                self.assertEqual(json.loads(settings(marked))["tattoo_one_enabled"],value>>1)
                if kind==12:
                    changed=replace_word(marked,len(marked)-685,0x3f000000)
                    self.assertEqual(json.loads(settings(changed))["property8_bits"],0x3f000000)
                    self.assertIn("companion_property8",settings(replace_word(marked,len(marked)-685,0x7fc00000),True))
                    self.assertIn("relative_layout",self.cli(marked,"inspect-companion","ci",
                                                             "--relative-values",error=True))
                    self.assertIn("companion_padding",settings(replace_word(marked,len(marked)-755,1),True))
                else:
                    self.assertNotIn("property8_bits",json.loads(settings(marked)))
                    self.assertIn("relative_layout",self.cli(marked,"inspect-companion","ci",
                                                             "--relative-values",error=True))
                    changed=replace_word(marked,len(marked)-747,0)
                    for offset,b in ((735,0x3f400000),(755,0x3e800000),(685,0x3f000000)):
                        changed=replace_word(changed,len(changed)-offset,b)
                        self.assertIn("relative_scalar",settings(replace_word(changed,len(changed)-offset,
                                                                             0x7fc00000),True))
                    observed=self.cli(changed,"inspect-companion","ci","--relative-values")
                    self.assertNotIn(name.encode(),observed)
                    self.assertEqual(json.loads(observed)["relative_values"],
                                     {"18":0x3f400000,"19":0x3e800000,"20":0x3f000000})
                self.assertNotIn(name.encode(),settings(marked))
                self.assertIn("companion_tattoo_copy",settings(replace_word(marked,len(raw)-17,value^2),True))
                self.assertIn("companion_tattoo_mask",settings(replace_word(marked,8,0xfd0f0704),True))
            self.assertFalse(result["world_loaded"])
            self.cli(raw,"inspect-companion","ci","--learning",error=True)
            for bad,key in ((replace_word(raw,4,13),"subtype"),(replace_word(raw,28,5),"name_units"),
                            (replace_word(raw,32,0),"name_encoding"),(replace_word(raw,32,0x100),"name_encoding"),
                            (replace_word(raw,len(prefix)-4,1),"name_padding"),
                            (replace_word(raw,len(prefix),39),"rows"),(raw[:-1],"size"),
                            (raw+bytes(4),"extent")):
                reason=self.cli(bad,"inspect-companion","ci","--placed",error=True)
                self.assertIn("companion_"+key,reason)
                self.assertNotIn(name,reason)

    def test_ci_companion_name_tracks_handle_and_rejects_bad_assignments(self):
        from tools.ci_names_probe import CASES,program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,status=0):
                return run(self.binary,"ci",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,rows in CASES.items():
                state=execute(program(number)[0])
                self.assertEqual(state.get("placement105_names",[]),[list(p) for p in dict(rows).items()])
                self.assertEqual(state["valid_reads"],[1,1,1])
            raw=program(320)[0]
            old=words(2,1,1,5033)
            for new,reason in ((words(2,1,1,0),"companion_name_unverified"),
                               (words(2,1,2,bits(1.)),"companion_name_arguments")):
                state=execute(raw.replace(old,new,1),3)
                self.assertEqual(state["stop"]["reason"],reason)
                self.assertNotIn("placement105_names",state)
                self.assertEqual(state["stack"][0],[4,1])
            # Fail a later assignment without discarding the earlier one.
            state=execute(raw.replace(words(2,1,1,5035),words(2,1,1,1),1),3)
            self.assertEqual(state["placement105_names"],[[1,5033]])
            self.assertEqual(state["stack"],[[4,2],[1,1]])

    def test_ci_companion_learning_and_knowledge_are_independent(self):
        from tools.learning_probe import options,program
        from tools.flower_probe import scene
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.check_stage import example,replace_word
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(case,stop=None,**change):
                raw=program("ci",**(options(case)|change))[0]
                result=scene(self.binary,raw,level,camera,terrain,status=3 if stop else 0)
                if stop:
                    self.assertEqual(result["stop"]["reason"],stop)
                return result
            for case,flags in enumerate(([0,1],[1,1],[1,1],[1,0],[1,1],[1,1],[1,1],[0,1])):
                state=execute(case)
                self.assertEqual(state["learning_enabled"],flags)
                if case in (5,6):
                    known=[int(i in state["action_lists"][0]) for i in range(6)]
                    self.assertEqual(known,[int(case==6),1,0,1,1,int(case==5)])
                    self.assertEqual(state["knowledge_reads"],[[i,y] for i,y in enumerate(known)]*3)
                    longer=execute(case,extended_reads=True)
                    self.assertEqual(longer["knowledge_reads"],([[0,0]]+[[i,y] for i,y in enumerate(known)])*9)
                    self.assertEqual(longer["action_lists"],state["action_lists"])
                    self.assertEqual(longer["learning_enabled"],flags)
                    # The unrelated validity query still stops at age ten.
                    row=[[0,0]]+[[i,y] for i,y in enumerate(known)]
                    stopped=execute(case,"fallback_age_unverified",ticks=11,extended_reads=True)
                    self.assertEqual(stopped["stop"]["operand"],249)
                    self.assertEqual(stopped["knowledge_reads"],row*10)
                else:
                    self.assertEqual(state["knowledge_reads"],[[0,0]]*(2 if case==7 else 3))
                if case==7:
                    self.assertEqual(state["loop_updates"],1)
                    self.assertEqual(state["instructions"],283)
            execute(0,"learning_group",learning=((True,2),))
            execute(0,"knowledge_action",knowledge=(6,))
            execute(0,"learning_context",release=False)
            execute(0,"action_unverified",actions=options(0)["actions"]+((0,0,1,1.),))
            raw=replace_word(replace_word(example((0,1,3,4),(22,14,21)),4543,6),4567,1)
            shorter=replace_word(raw[:35]+raw[47:],35,4)
            for image in (raw,shorter):
                out=json.loads(self.cli(image,"inspect-companion","ci","--learning"))
                self.assertEqual(out["learning_enabled"],[0,1])
                self.assertEqual(out["action_lists"],[[0,1,3,4],[22,14,21]])
                self.assertNotIn("learning_enabled",json.loads(self.cli(image,"inspect-companion","ci")))
            for bad,key in ((replace_word(raw,4543,5),"count"),(replace_word(raw,4555,2),"flag"),
                            (replace_word(shorter,4555,7),"flag")):
                reason=self.cli(bad,"inspect-companion","ci","--learning",error=True)
                self.assertIn("companion_learning"+("_count" if key=="count" else " "),reason)

    def test_ci_town_worker_bindings_and_first_yield(self):
        from tools.ci_town_workers_probe import program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            paths=[root/filename for filename in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",*paths,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for reverse in (False,True):
                state=execute(program(reverse)[0])
                self.assertEqual(state["async_starts"],[2,3])
                self.assertEqual(state["instructions"],249)
                ids=list(range(11,0,-1) if reverse else range(1,12))
                bound=[ids[-1],13,*ids[:10],12]
                frames=stack_events(state)
                self.assertEqual(frames[10][22:35],[("POP",x) for x in bound])
                self.assertEqual([a[:2] for a in state["sys_attempts"][-11:]],[[11,2]]+[[11,3]]*10)
                self.assertEqual([row[1][0][1] for row in state["sys_stacks"][-11:]],[ids[-1],*ids[:10]])
                self.assertEqual(frames[11][-13:],[("POP",x) for x in bound])
                self.assertEqual(state["created_towns"],[])
            raw,_=program()
            for pc,value,reason in (
                (140,bits(1.),"town_start_arguments"), (141,bits(12.),"town_start_arguments"),
                (143,bits(2.),"town_start_arguments"), (144,bits(11.),"town_start_arguments"),
                (145,bits(2.),"town_start_arguments"), (153,bits(13.),"town_start_arguments"),
                (154,2,"town_start_sequence"), (160,2,"town_start_target"),
                (162,1,"town_start_target"), (183,10,"town_start_sequence"),
                (184,bits(1.),"town_start_sequence"), (186,1,"town_start_sequence")):
                with self.subTest(pc=pc):
                    offset=16+20*pc+12
                    changed=raw[:offset]+value.to_bytes(4,"little")+raw[offset+4:]
                    state=execute(changed,3)
                    self.assertEqual(state["stop"]["reason"],reason)
                    self.assertEqual(len(state["created_towns"]),2)

    def test_ci_town_abode_attachment_health_and_clock(self):
        from tools.ci_abode_probe import program,foundation,from_prefix,readback
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            paths=[root/filename for filename in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            def execute(data):
                return run(self.binary,"ci",data,"probe-scene","auto",*paths,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
            first=None
            for case,turn,count in ((609,11,223),(610,11,223),(615,20,362),(616,21,387),(617,11,223)):
                with self.subTest(case=case):
                    point=(2871.25,44.,2175.) if case==617 else None
                    state=execute(program(case,point)[0])
                    handle=12 if case==610 else 13
                    self.assertEqual(state["stop"]["reason"],"abode_observation_required")
                    self.assertEqual((state["dispatch_update"],state["instructions"]),(turn,count))
                    self.assertEqual(state.get("wait_updates",[]),[turn-11] if turn>11 else [])
                    self.assertEqual(state["stack"],[])
                    self.assertEqual(state["created_abodes"],[dict(
                        id=14,type=2,subtype=42,health=.3,xz=state["created_towns"][1]["xz"],
                        town_id=handle-4,town_handle=handle)])
                    frame=stack_events(state)[11][:23]
                    self.assertEqual(frame[11:19],[
                        ("PUSH",14,4),("POP",14),("POP",14),("POP",1),("PUSH",bits(1.),2),
                        ("POP",bits(.3)),("POP",14),("POP",1)])
                    self.assertEqual(frame[19:],[("POP",0),("POP",handle),("POP",14),("PUSH",handle,4)])
                    if case==609:
                        first=frame
                    elif case==610:
                        self.assertEqual(first[:20],frame[:20])
                    elif case==617:
                        self.assertEqual(from_prefix({17:frame}),point)
                        with self.assertRaises(ValueError):
                            from_prefix({17:frame+frame})
            for case,pc,value in ((609,168,bits(2.)),(609,173,0),(609,179,1),(609,180,43),
                                  (609,181,bits(6.)),(609,185,2),(609,187,0),(609,191,bits(.4)),
                                  (609,193,bits(2.)),(609,194,bits(4.)),(609,195,1),(609,196,35),
                                  (615,199,bits(.5)),(615,204,bits(1.)),(616,194,bits(3.))):
                with self.subTest(case=case,pc=pc):
                    raw,_=program(case)
                    at=16+len(b"site\0stop\0townA\0townB\0")+20*pc+12
                    changed=raw[:at]+words(value)+raw[at+4:]
                    state=execute(changed)
                    self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("handler_context",167))
                    self.assertNotIn("created_abodes",state)
                    self.assertNotIn(34,[row[-1] for row in state["sys_attempts"]])
            for args in ((608,),(617,),(617,(1.,float("nan"),1.)),(609,(1.,2.,3.))):
                with self.assertRaises(ValueError):
                    program(*args)
            key=words(55,17)
            raw=words(128)+bytes(13)+key+words(bits(-1.))+bytes([3,1])+words(0x999)+key+words(0,7,bits(.3))
            self.assertEqual(foundation(raw,55,17),-1.)
            for bad in (raw+raw,raw[:-1],raw[:-4]+words(bits(.4)),raw[:-8]+words(0,bits(.3))):
                with self.assertRaises(ValueError):
                    foundation(bad,55,17)
            self.assertEqual(readback(12,[1,2,3])[-6],("PUSH",14,4))
            self.assertEqual(readback(13,[1,2,3])[-6],("PUSH",0,4))

    def test_ci_town_selection_requires_ten_distinct_bound_abodes(self):
        from tools.ci_town_links_probe import events,inventory,program
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain,save=(Path(work)/name for name in ("map","view","land","state"))
            camera.write_bytes(editor("ci"))
            land=bytearray(landscape())
            for i in range(17*17):
                land[1072+8*i+4]=100
            terrain.write_bytes(land)
            text=b"\r\n".join(level_bytes("ci").splitlines()[:3])+b"\r\n"
            def pair(x,z):
                return words(int(x/10*65536),int(z/10*65536))
            def record(x,tag,ref):
                item=pair(x,600)+words(0)
                return item+bytes([3,128])+words(tag)+item+words(ref)
            tags=[0x803]+[0x802]*32+[0x831]+[0x830]*9
            text+=b"".join(f'CREATE_NEW_FEATURE("{100+20*i},600", "Group {tag}", 0, 1000, 0)\r\n'.encode()
                            for i,tag in enumerate(tags))
            base=world("ci")+words(0)+record(100,tags[0],1)+bytes(76-34)+words(0xa0000000)
            base+=b"".join(record(100+20*i,tag,i+1) for i,tag in enumerate(tags) if i)
            points=[]
            records=[]
            for i in range(10):
                wonder=i in (3,8)
                x,z=20+30*(i%5),40+60*(i//5)
                points.append((float(x if wonder else x+1),69.,float(z)))
                name="JAPANESE_ABODE_WONDER" if wonder else "EGYPTIAN_ABODE_C"
                text+=f'CREATE_ABODE({0 if wonder else 7}, "{x},{z}", "{name}", 0, 1000, 0, 0)\r\n'.encode()
                key=pair(x,z)
                records.append(words(500+i,128 if wonder else 7)+bytes(13)+key+words(bits(-.5))+
                               bytes([3,128])+words(0x989 if wonder else 0x971)+key+
                               words(0,100+i,bits(1.),bits(1.),0))
            raw,count=program(619,points)
            def execute(data=raw,rows=records,layout=text,*,fail=True):
                level.write_bytes(layout)
                save.write_bytes(base+b"".join(rows))
                state=run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,"--identify",save,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace,markers",status=3 if fail else 0)
                if fail:
                    self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("near_abode_scope",230))
                    self.assertNotIn("linked_abodes",state)
                    self.assertEqual(state["sys_attempts"][-1][-1],48)
                    self.assertEqual(state["sys_stacks"][-1],["stopped",state["stack"],[]])
                return state
            for case,turn,nops,steps in ((618,12,563,724),(619,12,603,774),(622,31,603,951),(623,33,606,1073),
                                         (626,12,621,796),(632,12,637,814)):
                data,_=program(case,points)
                state=execute(data,records[::-1],fail=False)
                trace=events(state,case)
                self.assertEqual((state["dispatch_update"],sum(map(len,trace.values())),state["instructions"]),
                                 (turn,nops,steps))
                if case==618:
                    self.assertNotIn("linked_abodes",state)
                    continue
                rows=state["linked_abodes"]
                self.assertEqual([r["id"] for r in rows],list(range(15,25)))
                self.assertEqual([r["subtype"] for r in rows],[58 if i in (3,8) else 82 for i in range(10)])
                self.assertTrue(all(r["position"][1]==66.5 and r["town_id"]==8 and r["town_handle"]==12
                                    and r["health"]==1 for r in rows))
                self.assertEqual([r[0] for r in inventory(b"".join(records),rows,0x80)],list(range(100,110)))
                with self.assertRaises(ValueError):
                    inventory(b"".join(records),rows,0x86)
            check,n=program(632,points)
            first=check.index(words(n))+4
            code=[x[:4] for x in struct.iter_unpack("<5I",check[first:first+20*n])]
            query=code.index((5,1,0,485))
            for pc,value in ((query-1,bits(2.)),(query,249),(query+1,1),(query+6,249)):
                with self.subTest(pc=pc):
                    at=first+20*pc+12
                    execute(check[:at]+words(value)+check[at+4:])
            damaged=list(state["sys_stacks"])
            j=next(j for j,x in enumerate(state["sys_attempts"]) if x[-1]==485)
            damaged[j]=["returned",[[4,14]],[[4,14]]]
            with self.assertRaises(ValueError):
                events(dict(state,sys_stacks=damaged),632)
            execute(rows=records[:-1])
            execute(rows=records+records[-1:])
            execute(layout=text.replace(b'EGYPTIAN_ABODE_C',b'EGYPTIAN_ABODE_B',1))
            execute(layout=text+b'CREATE_ABODE(7, "22,40", "EXTRA", 0, 1000, 0, 0)\r\n')
            execute(program(619,[(27.,69.,40.),*points[1:]])[0])
            execute(program(619,[*points[:7],points[0],*points[8:]])[0])
            start=raw.index(words(count))+4
            for pc,value in ((225,58),(226,bits(16.)),(228,bits(9.)),(229,1),(232,bits(6.)),
                             (233,bits(24.)),(234,1),(235,35),(276,5000),(386,bits(24.))):
                with self.subTest(pc=pc):
                    at=start+20*pc+12
                    execute(raw[:at]+words(value)+raw[at+4:])

    def test_ci_town_abode_optional_geometry_projects_terrain(self):
        from tools.ci_abode_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,box=[root/name for name in ("map","view","land","ci.foundation")]
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            land=bytearray(landscape())
            for i in range(17*17):
                land[1072+8*i+4]=100
            box.write_bytes(struct.pack("<8sII4f",b"CIFOUND1",2,42,0.,0.,10.,10.))
            def execute(x,*opts):
                terrain.write_bytes(land)
                row=run(self.binary,"ci",program(617,(x,40.,80.))[0],"probe-scene","auto",
                        level,camera,terrain,*opts,
                        "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
                return row["created_abodes"][0]
            options=("--ci-foundation",box)
            self.assertNotIn("position",execute(80.))
            self.assertNotIn("position",execute(5.,*options))
            self.assertEqual(execute(80.,*options)["position"],[80.,67.,80.])
            corner=1072+8*(9*17+9)+4
            land[corner]=99
            self.assertAlmostEqual(execute(80.,*options)["position"][1],66.33,places=4)
            land[corner]=70
            self.assertEqual(execute(80.,*options)["position"],[80.,65.,80.])
            row=box.read_bytes()
            for data in (row[:-1],row+b"Q",row[:12]+words(58)+row[16:],row[:24]+bytes(8)):
                box.write_bytes(data)
                with self.assertRaisesRegex(ValueError,"probe-scene status 2"):
                    execute(80.,*options)

    def test_ci_town_creation_identity_and_strict_inputs(self):
        from tools.ci_create_town_probe import ORDER, POINTS, program
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            paths=[root/filename for filename in ("level.txt","pose.edt","ground.lnd")]
            for path,data in zip(paths,(level_bytes("ci"),editor("ci"),landscape())):
                path.write_bytes(data)
            def execute(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",*paths,
                           "--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,order in ORDER.items():
                raw,_=program(number,paths[0])
                state=execute(raw)
                self.assertEqual(state["town_ids"],[None,None,9,8,None,9,8,None])
                self.assertEqual(state["town_creations"],
                    [dict(id=8+i,player=0,tribe=3,xz=list(POINTS[m-1][::2])) for i,m in enumerate(order)])
                self.assertEqual(state["town_releases"],[3,4])
                self.assertEqual(state["created_towns"],[])
                self.assertEqual(state["instructions"],92)
                self.assertEqual(sum(map(len,stack_events(state).values())),56)
            raw,_=program(526,paths[0])
            for pc,value,reason in (
                (40,bits(1.),"reference_index"), (41,bits(3.5),"reference_index"),
                (41,bits(1.),"reference_index"), (41,bits(2.),"local_target"),
                (44,bits(1.),"reference_index"), (45,bits(4.),"position_object"),
                (47,4,"reference_index"), (48,361,"reference_index"), (49,1,"reference_index"),
                (51,bits(3.),"local_target"), (55,bits(1.),"create_town_duplicate")):
                with self.subTest(pc=pc,value=value):
                    offset=16+20*pc+12
                    changed=raw[:offset]+value.to_bytes(4,"little")+raw[offset+4:]
                    state=execute(changed,3)
                    self.assertEqual(state["stop"]["reason"],reason)
                    self.assertEqual(len(state.get("created_towns",[])),int(pc>=50))

    def test_ci_action_list_reads_have_their_own_age_limit(self):
        from tools.ci_knowledge_probe import program
        from tools.learning_probe import options,program as request
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.flower_probe import scene
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            for number,case in ((524,5),(525,6)):
                raw,_=program(number)
                state=scene(self.binary,raw,level,camera,terrain)
                known=[int(case==6),1,0,1,1,int(case==5)]
                reads=([[0,0]]+[[i,y] for i,y in enumerate(known)])*44
                self.assertEqual(state["knowledge_reads"],reads)
                self.assertEqual(state["instructions"],1737)
                opt=options(case)|dict(extended_reads=True,knowledge_only_after=10)
                stop=request("ci",**(opt|dict(ticks=46)))[0]
                refused=scene(self.binary,stop,level,camera,terrain,status=3)
                self.assertEqual(refused["stop"]["reason"],"learning_context")
                self.assertEqual(refused["stop"]["operand"],484)
                self.assertEqual(refused["stack"],[[2,0],[1,0]])
                self.assertEqual(refused["knowledge_reads"],reads)
                # Disabling learning leaves the existing list intact.
                frozen=request("ci",**(opt|dict(ticks=45,learning=((False,0),))))[0]
                other=scene(self.binary,frozen,level,camera,terrain)
                self.assertEqual(other["learning_enabled"],[0,1])
                self.assertEqual(other["action_lists"],state["action_lists"])
                self.assertEqual(other["knowledge_reads"],reads)

    def test_ci_nested_wait_keeps_sibling_and_both_handlers(self):
        from tools.nested_wait_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape
        from tools.flower_probe import scene
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain=(root/name for name in ("level.txt","pose.edt","ground.lnd"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            for delay in (0,4):
                data=program(delay)[0]
                state=scene(self.binary,data,level,camera,terrain)
                self.assertEqual(state["instructions"],326+delay*2)
                self.assertEqual(state["handler_steps"],99+delay)
                self.assertEqual(state["wait_updates"],[48])
                self.assertEqual(state["dispatch_update"],51+delay)
                self.assertEqual(state["x_dispatch"],[[2+delay,1],[2+delay,2],[2+delay,3],
                                                      [3+delay,3],[51+delay,2]])
                self.assertEqual(state["queued_tasks"],0)
            invalid=scene(self.binary,program(0,4.)[0],level,camera,terrain,status=3)
            self.assertEqual(invalid["stop"]["reason"],"wait_duration")
            source=program(0)[0]
            head=source[:-len(b"slot\0")-12]+words(0,0,0,2)+words(2,0)+b"Null variable\0"
            tail=words(0,70,0,3,3,326)
            save=root/"Script_20.sav"
            image=head+words(2,0)+b"slot\0"+tail
            save.write_bytes(image)
            self.assertEqual(self.cli(source,"rebuild-save","ci",save),image)
            for extra in (words(2,0)+b"other\0",words(2,1)+b"slot\0",words(4,0)+b"slot\0"):
                save.write_bytes(head+extra+tail)
                self.assertIn("saved_globals",self.cli(source,"inspect-save","ci",save,error=True))
            save.write_bytes(image[:-24]+words(1)+tail[4:])
            self.assertIn("paired_globals_tasks",self.cli(source,"inspect-save","ci",save,error=True))

    def test_bw120_highlight_lifetime_and_distinct_saved_layout(self):
        from tools.bw_highlight_probe import program,bits
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.world_probe import run
        try:
            from .test_highlight_records import record,group
        except ImportError:
            from test_highlight_records import record,group
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("level.txt","pose.edt","ground.lnd","test.sav"))
            level.write_bytes(level_bytes("bw120"))
            camera.write_bytes(editor("bw120"))
            terrain.write_bytes(landscape())
            def execute(items=((4321,2),),status=0,**options):
                raw,_=program("bw120",items,**options)
                return run(self.binary,"bw120",raw,"probe-scene","auto",level,camera,terrain,
                           "--session=0000,dialogue,trace",status=status)
            kept=execute(local=True,convert=True)
            self.assertEqual(kept["highlight_queries"],[37,1,37,1])
            self.assertEqual(kept["highlights"][0]["height_offset_bits"],bits(17.5))
            self.assertEqual(kept["highlights"][0]["position"][1],0)
            self.assertEqual(kept["highlights"][0]["script_id"],4321)
            self.assertEqual(kept["highlights"],execute(release=False)["highlights"])
            self.assertEqual(execute(release=False,local=True)["highlights"],[])
            self.assertEqual(execute(((4321,5),),status=3)["stop"]["reason"],"highlight_properties")
            self.assertEqual(execute(((4321.25,2),),convert=True,status=3)["stop"]["reason"],
                             "highlight_integer")
            def read(rows,*,bad=False):
                data=world("bw120")+group(*rows)
                save.write_bytes(data)
                result=self.cli(b"","inspect-highlights","bw120",level,save,error=bad)
                self.assertEqual(save.read_bytes(),data)
                return result
            row=bytearray(record(category=3)[:-4])
            row[34]=0x87
            struct.pack_into("<I",row,35,2087)
            info=json.loads(read([row]))
            self.assertEqual(info["markers"],[[72,2087,654321,876543,23,3,1,bits(-.5),1]])
            self.assertFalse(info["executed"] or info["world_loaded"])
            self.assertIn("highlight_extent",read([row[:-1]],bad=True))
            self.assertIn("highlight_reference",read([row,row],bad=True))
            self.assertIn("highlight_layout",read([record()],bad=True))
            row[34]=0x88
            self.assertIn("highlight_layout",read([row],bad=True))

    def test_ci_highlight_search_and_release(self):
        from tools.highlight_probe import program
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.flower_probe import scene
        from tools.property_probe import bits
        if __package__:
            from .test_highlight_records import record,group
        else:
            from test_highlight_records import record,group
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("level.txt","pose.edt","ground.lnd","world.sav"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(case,stop=None,**kwargs):
                result=scene(self.binary,program(case,**kwargs)[0],level,camera,terrain,
                             "--import-highlights",save,status=3 if stop else 0)
                if stop:
                    self.assertEqual(result["stop"]["reason"],stop)
                return result
            missing=scene(self.binary,program(0)[0],level,camera,terrain,status=3)
            self.assertEqual(missing["stop"]["reason"],"highlight_inventory_required")
            save.write_bytes(world("ci")+group(record(scripted=False)))
            before=save.read_bytes()
            measured=execute(0)
            self.assertEqual(measured["highlight_answers"],[0,1,1,0,1,0,1,0,1,1,1,0])
            self.assertEqual(measured["highlight_queries"],[37,0])
            self.assertEqual(measured["position_words"],[0x441e8ffe,bits(32.25),0x443787fe])
            loose=execute(1)
            self.assertEqual(loose["position_words"][4],0)
            self.assertEqual(loose["highlight_queries"],[37,0,37,0])
            self.assertEqual(loose["highlights"][1]["script_id"],23)
            self.assertEqual(loose["highlights"][1]["category"],1)
            self.assertFalse(loose["highlights"][1]["controlled"])
            self.assertEqual(execute(2)["highlights"],loose["highlights"][:1])
            self.assertEqual(execute(4)["highlight_answers"],[0,1,0])
            self.assertEqual(execute(4)["highlights"],loose["highlights"])
            from tools.ci_local_highlight_probe import program as local,run
            def from_task(data,status=0):
                return run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,
                           "--import-highlights",save,"--session=0000,dialogue,empty-player,no-import,waits,trace",status=status)
            for number,identifier,category in ((406,57,1),(407,82,3)):
                raw=local(number)[0]
                result=from_task(raw)
                self.assertEqual(result["highlights"][:1],loose["highlights"][:1])
                item=result["highlights"][1]
                self.assertEqual((item["script_id"],item["category"],item["controlled"]),
                                 (identifier,category,False))
            for retain,answers in ((False,[2,2]),(True,[2,3])):
                result=from_task(local(406,after_return=True,retain=retain)[0])
                self.assertEqual(result["highlight_answers"],answers)
                self.assertEqual(result["highlights"][-1]["script_id"],57)
                self.assertFalse(result["highlights"][-1]["controlled"])
            destination=raw.index(words(2,1,7,bits(4.)))
            for slot in (1.,2.,3.,5.):
                altered=raw[:destination]+words(2,1,7,bits(slot))+raw[destination+16:]
                blocked=from_task(altered,3)
                self.assertEqual(blocked["stop"]["reason"],"reference_index")
                self.assertEqual(blocked["highlights"],loose["highlights"][:1])
            value=raw.index(words(2,1,2,bits(82.)))
            fractional=raw[:value]+words(2,1,2,bits(1.25))+raw[value+16:]
            self.assertEqual(from_task(fractional,3)["stop"]["reason"],"highlight_integer")
            self.assertEqual(execute(0,"highlight_create_type",kind=9)["highlights"],loose["highlights"][:1])
            execute(0,"highlight_search_subtype",subtype=7)
            execute(1,"highlight_properties",category=5)
            self.assertEqual(save.read_bytes(),before)
            lookup=execute(3,points=[(750.,2.,775.),(99.85,133.75)])
            self.assertEqual(lookup["highlight_answers"],[0,1,1])
            self.assertEqual(lookup["highlights"][0]["saved_id"],72)
            self.assertEqual(lookup["highlights"],loose["highlights"][:1])
            save.write_bytes(world("ci")+group(record(),record(6,73)))
            execute(3,"highlight_distance_tie",points=[(99.85,2.,133.75)])

    def test_ci_flower_creation_release_and_import(self):
        from tools.flower_probe import controls,source,scene,inspect
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.placement105_probe import program
        from tools.property_probe import bits
        if __package__:
            from .test_flower_records import record
        else:
            from test_flower_records import record
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            level,camera,terrain,save=(root/name for name in ("level.txt","pose.edt","ground.lnd","world.sav"))
            level.write_bytes(level_bytes("ci"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            def execute(raw,*args,status=0):
                return scene(self.binary,raw,level,camera,terrain,*args,status=status)
            for case,(variant,types,_) in enumerate(controls()):
                raw,n=source(case)
                state=execute(raw)
                self.assertEqual(state["instructions"],n+(1,0,2,0)[variant])
                self.assertEqual([o["subtype"] for o in state["flowers"]],types)
                self.assertEqual([o["id"] for o in state["flowers"]],list(range(1,len(types)+1)))
                if variant in (1,2):
                    self.assertEqual(state["flower_queries"],[v for t in types for v in (48,t)])
                if variant==3:
                    self.assertEqual(state["flowers"][0]["cell"],state["flowers"][5]["cell"])
                    self.assertFalse(state.get("valid_reads"))
                if variant==1:
                    self.assertEqual(state["flowers"][0]["cell"],[11394747,4811161])
                    self.assertEqual(state["flowers"][1]["position"],[0x441e8ffe,0,0x443787fe])
                    self.assertEqual(state["flowers"][1]["position"],state["flowers"][2]["position"])
            for point,sub,stop in [((1.,1.,1.),3,"flower_subtype"),((-5.,1.,1.),0,"flower_bounds")]:
                bad=program(3,[point],kind=48,subtypes=[sub])[0]
                refused=execute(bad,status=3)
                self.assertEqual(refused["stop"]["reason"],stop)
                self.assertNotIn("flowers",refused)
            image=world("ci")+record(8,94,721)+record(9,83,731,flags=0x8103)
            save.write_bytes(image)
            items=inspect(self.binary,level,terrain,save)
            self.assertEqual([v["id"] for v in items],[83,94])
            self.assertEqual([v["info_id"] for v in items],[731,721])
            self.assertNotIn("subtype",items[0])
            self.assertEqual(items[0]["scale_bits"],bits(1.5))
            mixed=execute(source(0)[0],"--import-flowers",save)
            self.assertEqual(mixed["flowers"][:-1],items[::-1])
            self.assertEqual(mixed["flowers"][-1]["id"],95)
            self.assertFalse(mixed["world_loaded"])
            self.assertEqual(image,save.read_bytes())
            self.assertIn("flower_version",self.cli(b"","inspect-flowers","bw120",level,terrain,save,error=True))
            save.write_bytes(image[:-1])
            self.assertIn("flower_extent",self.cli(b"","inspect-flowers","ci",level,terrain,save,error=True))

    def test_ci_ground_placements_and_closed_copies(self):
        from tools.check_placement import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],46)

    def test_ci_island_buildings_retain_targets_and_distinguish_fire_damage(self):
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.ci_building_probe import inventory,program,points_from
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain,save=(Path(work)/name for name in ("map","view","land","state"))
            camera.write_bytes(editor("ci"))
            land=bytearray(landscape())
            for i in range(17*17):
                land[1072+8*i+4]=100
            terrain.write_bytes(land)
            text=b"\r\n".join(level_bytes("ci").splitlines()[:3])+b"\r\n"
            def pair(x,z):
                return words(int(x/10*65536),int(z/10*65536))
            def record(x,tag,ref):
                item=pair(x,600)+words(0)
                return item+bytes([3,128])+words(tag)+item+words(ref)
            tags=[0x803]+[0x802]*32+[0x831]+[0x830]*9
            text+=b"".join(f'CREATE_NEW_FEATURE("{100+20*i},600", "Group {tag}", 0, 1000, 0)\r\n'.encode()
                            for i,tag in enumerate(tags))
            base=world("ci")+words(0)+record(100,tags[0],1)+bytes(76-34)+words(0xa0000000)
            base+=b"".join(record(100+20*i,tag,i+1) for i,tag in enumerate(tags) if i)
            text+=(b'CREATE_CREATURE_ISLES_BUILDING("20,20", "Training", 0, 1000)\r\n'
                   b'CREATE_CREATURE_ISLES_BUILDING("120,120", "Arena", 0, 759)\r\n'
                   b'CREATE_ABODE(7, "50,80", "A", 0, 1000, 0, 0)\r\n'
                   b'CREATE_ABODE(7, "70,90", "B", 0, 1000, 0, 0)\r\n'
                   b'CREATE_TOWN_CENTRE(7, "90,110", "C", 0, 1000, 0)\r\n')
            positions=[(120,120),(50,80),(70,90),(90,110),(20,20)]
            points=[(20.,63.5375,20.),(50.,67.,80.),(70.,67.,90.),(90.,67.,110.),(125.72,67.,120.)]
            single=struct.unpack("<f",words(bits(.001)))[0]
            def saved(i,write=False):
                header,tag=((274,0),(128,0x969),(8,0x96c),(96,0x967),(274,1),(127,0x179))[i]
                key=pair(*positions[i if i<5 else 3])
                mask=(4 if i==2 else 8) if write else 0
                return (words(500+i,header)+bytes(9)+words(mask<<24)+key+words(bits(-2. if i==1 else 0.))+
                        bytes([3,192 if write else 128])+words(tag)+key+
                        words(0,100+i,bits(1.),bits(759*single if not i else 1.),0))
            initial=[saved(i) for i in range(6)]
            raw,count=program(points,True)
            def execute(data=raw,records=initial,layout=text,*,fail=True):
                level.write_bytes(layout)
                save.write_bytes(base+b"".join(records))
                state=run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,"--identify",save,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace,markers",status=3 if fail else 0)
                if fail:
                    self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("reference_index",46))
                    self.assertEqual([x[-1] for x in state["sys_attempts"]],[24,23,23,23])
                    self.assertNotIn("ci_buildings",state)
                return state
            for write in (False,True):
                data,size=program(points,write)
                state=execute(data,initial[::-1],fail=False)
                rows=state["ci_buildings"]
                self.assertEqual(state["instructions"],size+1)
                self.assertEqual([r["id"] for r in rows],[5,2,3,4,6])
                self.assertEqual([r["position"] for r in rows],
                                 [[x,65 if i==1 else 67,z] for i,(x,z) in enumerate(positions)])
                self.assertEqual(program(points_from(stack_events(state)),write)[0],data)
                closed=[saved(i,write) for i in range(5)]
                self.assertEqual(inventory(b"".join(closed[::-1]),rows,write),list(range(100,105)))
                for offset in (20,34,35,51):
                    changed=bytearray(closed[2])
                    changed[offset]^=64 if offset==34 else 1
                    with self.assertRaises(ValueError):
                        inventory(b"".join([*closed[:2],changed,*closed[3:]]),rows,write)
            execute(records=initial[1:])
            execute(records=initial+initial[:1])
            execute(layout=text.replace(b'0, 759)',b'0, 1000)'))
            execute(layout=text.replace(b'"Training", 0',b'"Training", 1'))
            execute(program([(20.,67.,20.),*points[1:]],True)[0])
            execute(program([*points[:-1],(127.,67.,120.)],True)[0])
            for offset in (4,17,21,29,33,34,35,39,47,51,55,59,63):
                item=bytearray(initial[0])
                item[offset]^=1
                execute(records=[bytes(item),*initial[1:]])
            start=raw.index(words(2,1,7,bits(6.)))
            for step,value in ((0,bits(5.)),(3,3),(4,0),(11,bits(51.)),(12,1),(13,23),
                               (15,0),(21,0),(28,bits(5.)),(32,418),(38,314),(40,bits(2.)),
                               (44,1),(45,bits(3.)),(46,249),(48,1),(52,bits(4.)),(56,314)):
                at=start+20*step+12
                execute(raw[:at]+words(value)+raw[at+4:])

    def test_ci_six_piers_keep_one_local_and_two_separate_protections(self):
        from tools.check_level import level_bytes
        from tools.check_world import editor,landscape,world
        from tools.ci_pier_probe import expected,program,queries
        from tools.ci_prefix_probe import stack_events
        from tools.property_probe import bits
        from tools.world_probe import run
        with tempfile.TemporaryDirectory() as work:
            level,camera,terrain,save=(Path(work)/name for name in ("map","view","land","state"))
            camera.write_bytes(editor("ci"))
            terrain.write_bytes(landscape())
            header=b"\r\n".join(level_bytes("ci").splitlines()[:3])+b"\r\n"
            def declaration(x,name,angle=0,scale=1000):
                return f'CREATE_NEW_FEATURE("{x},600", "{name}", {angle}, {scale}, 0)\r\n'.encode()
            def record(x,tag,ref):
                key=words(int(x/10*65536),60*65536,0)
                return key+bytes([3,128])+words(tag)+key+words(ref)
            tags=[0x803]+[0x802]*32+[0x831]+[0x830]*9
            header+=b"".join(declaration(100+20*i,f"Group {tag}") for i,tag in enumerate(tags))
            base=world("ci")+words(0)+record(100,tags[0],1)+bytes(76-34)+words(0xa0000000)
            base+=b"".join(record(100+20*i,tag,i+1) for i,tag in enumerate(tags) if i)
            sites=[1200+100*i for i in range(7)]
            points=[(x-8.,600.) for x in sites[:-1]]
            raw,count=program(points)
            inventory=[]
            single=struct.unpack("<f",words(bits(.001)))[0]
            for i,x in enumerate(sites):
                angle,scale=-75*i,699 if i==6 else 1000
                header+=declaration(x,"Group X",angle,scale)
                inventory.append(words(500+i,116)+bytes(13)+record(x,0x813,100+i)+
                                 words(bits(1.),bits(scale*single),bits(angle*single)))
            def execute(data=raw,records=inventory,text=header,*,fail=True):
                level.write_bytes(text)
                save.write_bytes(base+b"".join(records))
                state=run(self.binary,"ci",data,"probe-scene","auto",level,camera,terrain,"--identify",save,
                          "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3 if fail else 0)
                if fail:
                    self.assertEqual((state["stop"]["reason"],state["stop"]["pc"]),("reference_index",3))
                    self.assertFalse(state["sys_attempts"])
                    self.assertNotIn("pier_protections",state)
                return state
            for order in (list(range(6)),list(reversed(range(6)))):
                sample=[points[i] for i in order]
                result=execute(program(sample)[0],inventory[::-1],fail=False)
                self.assertEqual(result["instructions"],count)
                self.assertEqual(result["pier_changes"],[[i,i+1] for i in range(6)]+[[6,0]])
                self.assertEqual(result["pier_protections"],[[44+row,i,1,1] for i,row in enumerate(order,1)])
                self.assertEqual(stack_events(result),{2:expected(sample,1)+[("POP",6)]})
                log=expected(sample,223)
                self.assertEqual(queries(log),sample)
                with self.assertRaises(ValueError):
                    queries(log[:-1]+[("POP",1)])
            # Reject the entire group before the first call, including an
            # invalid sixth target, a duplicate, a scaled or ambiguous row.
            for x in (sites[0]-8.,sites[6]-8.,sites[5]-12.,sites[5]-30.,float("nan")):
                execute(program(points[:-1]+[(x,600.)])[0])
            execute(text=header+declaration(sites[0]+10,"Nearby"))
            execute(text=header.replace(b"Group X",b"Group Y",1))
            execute(text=header.replace(b"-75, 1000",b"-75, 800"))
            execute(text=header.replace(b"-75, 1000",b"75, 1000"))
            execute(records=inventory[:-1])
            execute(records=inventory+inventory[:1])
            for offset in (0,4,17,21,29,33,34,35,39,47,51,55,59,63):
                item=bytearray(inventory[0])
                item[offset]^=2 if offset==34 else 1
                if offset==0:
                    item[:4]=words(0)
                execute(records=[bytes(item),*inventory[1:]])
            for step,value in ((0,bits(1.)),(1,bits(2.)),(4,44),(5,89),(8,bits(1.)),
                               (12,bits(31.)),(13,1),(14,23),(16,0),(17,bits(2.)),
                               (18,418),(19,1),(20,bits(2.)),(21,291)):
                at=raw.index(words(2,1,2,0,3))+20*(22*5+step)+12
                execute(raw[:at]+words(value)+raw[at+4:])

    def test_ci_feature_types_indexed_properties_and_saved_offsets(self):
        from tools.check_point import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],92)

    def test_ci_local_identity_and_saved_rows(self):
        from tools.check_local import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],51)

    def test_ci_static_records_and_incomplete_commands(self):
        from tools.check_static import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],29)

    def test_ci_argument_lifetime_and_overlapping_calls(self):
        from tools.check_handoff import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],42)

    def test_ci_stage_companions_pending_arguments_and_child_order(self):
        from tools.check_stage import check
        with tempfile.TemporaryDirectory() as work:
            result=check(self.binary,Path(work))
            self.assertEqual(result["probes"],74)

    def test_ci_saved_help_requires_a_unique_structural_match(self):
        from tools.check_ci import check
        from tools.check_level import level_bytes
        from tools.check_world import world
        with tempfile.TemporaryDirectory() as work:
            self.assertGreaterEqual(check(self.binary,Path(work))["probes"],22)
            path=Path(work)/"repere salvate.sav"
            level=Path(work)/"start.txt"
            level.write_bytes(level_bytes("ci"))
            tag=words(0xff7fffff,3,1,1,2,1)
            def read(value,*,extra=b"",tail=97336,cause=None):
                header=world("ci")+extra+bytes(32)+tag
                raw=header+words(value,0,0,0,1024)+bytes(tail-20)
                path.write_bytes(raw)
                result=self.cli(b"","inspect-scene","ci",level,path,error=bool(cause))
                self.assertEqual(path.read_bytes(),raw)
                if cause:
                    self.assertIn(cause,result)
                else:
                    return json.loads(result)["help_enabled"]
            for enabled in (0,1):
                self.assertEqual(read(enabled,extra=b"prefix"),enabled)
            self.assertIsNone(read(1,tail=97335))
            read(0,extra=tag,cause="help_record")
            read(2,cause="help_value")
            path.write_bytes(world("ci"))
            self.assertIsNone(json.loads(self.cli(b"","inspect-scene","ci",level,path))["help_enabled"])

    def test_scoped_player_setting_and_unavailable_world(self):
        from tools.object_probe import program
        for version,profile in PROFILES:
            data,_ = program(profile,services=True)
            proc = subprocess.run([self.binary,"probe-entry",profile,"auto"],input=data,
                                  timeout=4,capture_output=True)
            self.assertEqual(proc.returncode,3)
            state = json.loads(proc.stdout)
            self.assertEqual(state["player1_virtual_requests"],[False,True,False])
            self.assertFalse(state["world_loaded"])
            self.assertEqual(state["stop"]["reason"],"unsupported_search_type")
            self.assertEqual(len(state["stack"]),8)

    def test_handler_dispatch_counts_are_distinct_from_main_path_steps(self):
        from tools.object_probe import program
        for version,profile in PROFILES:
            for pauses in ((), (0,), (0,1,2)):
                data,count = program(profile,yields=pauses)
                state = json.loads(self.cli(data,"probe-entry",profile,"auto"))
                self.assertTrue(state["completed"])
                self.assertEqual(state["steps"],count-1)
                self.assertEqual(state["handler_steps"],len(pauses))
                self.assertEqual(state["instructions"],count-1+len(pauses))
                self.assertEqual(state["x_words"],[0x440ff7ff,0x44000ffe,0x440ff7ff])
            data,count = program(profile,yields=(0,1,2),signal=True)
            state = json.loads(self.cli(data,"probe-entry",profile,"auto"))
            self.assertEqual(state["handler_steps"],15)
            self.assertEqual(state["instructions"],count+10)
            self.assertEqual(state["x_words"],[0,0,0,0x440ff7ff,0x44000ffe,0x440ff7ff])
            # The handler is interpreted, including failures at its real PC.
            base = 16+len(b"First\0Second\0")+(6 if version==8 else 0)
            malformed = bytearray(data)
            struct.pack_into("<I",malformed,base+(count-4)*20+12,400)
            proc = subprocess.run([self.binary,"probe-entry",profile,"auto"],input=malformed,
                                  timeout=4,capture_output=True)
            self.assertEqual(proc.returncode,3)
            state = json.loads(proc.stdout)
            self.assertEqual(state["stop"]["pc"],count-4)
            self.assertEqual(state["stop"]["reason"],"unbound_sys")
            self.assertEqual((state["steps"],state["handler_steps"]),(2,2))
            self.assertEqual(state["markers_created"],0)

    def test_scoped_host_retains_two_objects_across_reordered_queries(self):
        from tools.object_probe import program
        for version,profile in PROFILES:
            data,count = program(profile)
            result = json.loads(self.cli(data,"probe-entry",profile,"auto"))
            self.assertTrue(result["completed"])
            self.assertEqual(result["steps"],count-1)
            self.assertEqual(result["x_words"],[0x440ff7ff,0x44000ffe,0x440ff7ff])
            self.assertEqual(result["object_globals"],[[1,1],[2,2]]+([[3,3]] if version==8 else []))
            self.assertEqual(result["markers_created"],2)
            self.assertFalse(result["world_loaded"] or result["clock_advanced"])
            changes = [(10,3,400,"unbound_sys"),(2,3,9,"unsupported_object"),
                       (4,3,0x7f800000,"marker_position"),(4,3,0xbf800000,"marker_bounds")]
            if version==8:
                changes.extend([(23,2,2,"push_encoding"),(34,3,0x3f800000,"unsupported_duration")])
            for pc,field,value,cause in changes:
                altered = bytearray(data)
                base = 16+len(b"First\0Second\0")+(6 if version==8 else 0)
                struct.pack_into("<I",altered,base+pc*20+field*4,value)
                result = subprocess.run([self.binary,"probe-entry",profile,"auto"],input=altered,
                                        capture_output=True,timeout=4)
                self.assertEqual(result.returncode,3,(cause,result.stderr))
                summary = json.loads(result.stdout)
                self.assertFalse(summary["completed"])
                self.assertEqual(summary["stop"]["reason"],cause)
                # Argument constraints are checked when SYS consumes the values.
                self.assertEqual(summary["stop"]["pc"],{2:10,4:10,34:35}.get(pc,pc))
            malformed = bytearray(data)
            struct.pack_into("<I",malformed,base+10*20+12,1111)
            self.assertIn("native_id",self.cli(malformed,"probe-entry",profile,"auto",error=True))

    def test_boolean_literals_keep_type_until_a_refused_host_call(self):
        for version,profile in PROFILES:
            p=version-7
            for value in (0,1,2):
                data = fixture(version,body=words(2,p,6,value,1, 5,p,0,9,2, 0,0,0,0,3))
                result = subprocess.run([self.binary,"probe-entry",profile,"auto"],input=data,
                                        capture_output=True,timeout=4)
                self.assertEqual(result.returncode,3,result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["stack"],[[6,value]] if value<2 else [])
                self.assertEqual(report["stop"]["reason"],"unbound_sys" if value<2 else "push_encoding")

    def test_native_entry_stops_before_unknown_host_and_keeps_initialized_values(self):
        for version, profile in PROFILES:
            p=version-7
            code=[(22,p,1,6), (2,p+1,2,1), (3,p+1,2,2), (2,p+1,2,2),
                  (23,p,3,0), (5,p,0,9), (0,0,0,0)]
            if version==8:
                code[1],code[3]=(2,p+1,7,0x3f800000),(2,p+1,7,0x40000000)
            raw=b"LHVM"+words(version,1)+b"V\0"+words(len(code))
            raw+=b"".join(words(*op,index+1) for index,op in enumerate(code))
            raw+=words(0,1)+b"Entry\0demo\0"+words(1,1,1)+b"X\0"+words(0,0,17,0)
            if version==8:
                raw+=words(0)+bytes(4096)+words(2,2,0)+b"reserved\0"+words(2,0x3f800000)+b"V\0"
            self.cli(raw,"begin",profile,"auto",error=True)
            self.cli(raw,"begin",profile,"1",error=True)
            proc=subprocess.run([self.binary,"begin",profile,"17"],input=raw,timeout=4,capture_output=True)
            self.assertEqual(proc.returncode,3,proc.stderr)
            state=json.loads(proc.stdout)
            self.assertEqual((state["profile"],state["completed"],state["steps"]),(profile,False,5))
            self.assertEqual(state["stop"],dict(reason="unbound_sys",script=17,pc=5,line=6,op=5,
                                                mode=p,type=0,operand=9))
            self.assertEqual(state["stack"],[[3,0x3f800000 if p else 0]])
            self.assertIn(b"unbound_sys",proc.stderr)

    def test_native_entry_executes_real_call_chain_and_refuses_recursion(self):
        for version, profile in PROFILES:
            state=json.loads(self.cli(chain(version),"begin",profile,"auto"))
            self.assertTrue(state["completed"])
            self.assertEqual(state["steps"],17)
            self.assertEqual(state["calls"],2)
            self.assertEqual(state["entry"],5)
            self.cli(chain(version,True),"begin",profile,"5",error=True)

    def test_lossless_listing_keeps_full_tables_and_inert_payloads(self):
        for version, profile in PROFILES:
            data = b"private\x00\xff\n\x00" + bytes(range(255))
            code = words(2,version-7,1,123,14)+words(0,0,0,0,15)
            raw = b"LHVM"+words(version,1)+b"key\0"+words(2)+code+words(0,1)
            raw += b"Main\0C:\\a b\n\xff%\0"+words(1,1,1)+b"value\0"+words(0,0,8,len(data))+data
            if version == 8:
                raw += words(1,3,7)+bytes(4087)+b"\xff"+words(2,2,0)+b"\0"+words(2,0x80000000)+b"key\0"
            listing = self.cli(raw, "lift", profile)
            self.assertIn(b"script S8", listing)
            self.assertIn(b"local @value", listing)
            self.assertIn(b"L0 push", listing)
            self.assertNotIn(b"C:\\a b", listing)
            self.assertEqual(self.cli(listing, "assemble", profile), raw)
            self.cli(listing, "assemble", "ci" if version == 7 else "bw120", error=True)
            self.cli(listing+b"end\n", "assemble", profile, error=True)
            self.cli(listing.replace(b"@value", b"@%00"), "assemble", profile, error=True)

    def test_lift_edit_and_reassemble_without_the_original_binary(self):
        for version, profile in PROFILES:
            source = sample(version)
            listing = self.cli(source, "lift", profile)
            self.assertIn(b"L2 div ", listing)
            edited = self.cli(listing.replace(b"L2 div ", b"L2 mul "), "assemble", profile)
            self.assertEqual(edited, source[:56]+words(8)+source[60:])
            self.assertNotEqual(self.cli(source,"run",profile), self.cli(edited,"run",profile))
            graph = self.cli(chain(version), "lift", profile)
            self.assertIn(b"call S47 ", graph)
            self.assertEqual(self.cli(graph, "assemble", profile), chain(version))
            for bad in (graph.replace(b"call S47 ",b"start S47 "), graph.replace(b"call S47 ", b"call S77 "),
                        graph.replace(b"L2 ", b"L0 "), graph[:40], b"X"*9000, graph.replace(b"script S5",b"script S0")):
                self.cli(bad, "assemble", profile, error=True)

    def test_marker_verifier_requires_the_corresponding_exit_state(self):
        from tools import property_probe as probe
        if __package__:
            from .test_property_probe import trace
        else:
            from test_property_probe import trace
        for v, profile in PROFILES:
            source, instructions = probe.program(profile)
            prefix = source if v == 7 else source[:-17]
            table = words(0) if v == 7 else words(1,2,0)+b"slot\0"
            with tempfile.TemporaryDirectory() as work:
                root = Path(work)
                (root/"marker.chl").write_bytes(source)
                (root/"first.log").write_bytes(trace(profile))
                def save(ticks=3, count=instructions, task=1):
                    data = prefix+words(0,0,0)+table+words(0,ticks,0,task,1,count)
                    (root/"first.sav").write_bytes(data)
                    (root/"first.sha256").write_text(hashlib.sha256(data).hexdigest())
                save()
                rows = probe.verify(profile, root, self.binary)
                probe.compare_reader(profile, rows, [self.binary])
                for bad in ({"ticks":2}, {"count":instructions-1}, {"task":2}):
                    save(**bad)
                    with self.assertRaises(ValueError):
                        probe.verify(profile, root, self.binary)
                save()
                (root/"first.sav").write_bytes(b"edited")
                with self.assertRaisesRegex(ValueError, "snapshot changed"):
                    probe.verify(profile, root, self.binary)
                (root/"marker.chl").write_bytes(source[:-1])
                with self.assertRaisesRegex(ValueError, "marker program"):
                    probe.verify(profile, root, self.binary)

    def test_marker_creator_cli(self):
        import sys
        from sdk.markers import queries
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"repere țintă.tsv"
            path.write_bytes(b"5\t9.5\n7\t1234\n")
            for v, profile in PROFILES:
                cmd = [sys.executable, "-B", "-m", "sdk", "marker-x", "--reader", self.binary,
                       "--profile", profile, path]
                result = subprocess.run([*cmd, "7", "0", "5", "7"], cwd=ROOT, timeout=5,
                                        capture_output=True, check=True)
                self.assertEqual(json.loads(result.stdout), {"profile":profile,
                    "markers":[{"id":i,"x":x} for i,x in [(7,1234),(0,0),(5,9.5),(7,1234)]]})
                for bad in ("12", "-1", "4294967296"):
                    error = subprocess.run([*cmd, "7", bad], cwd=ROOT, timeout=5, capture_output=True)
                    self.assertEqual((error.returncode,error.stdout), (2,b""))
                for ids in ([], [True], [7]*2049):
                    with self.assertRaises(ValueError):
                        queries(profile, ids)
                data = queries(profile, [7]*2048)
                self.assertEqual(len(json.loads(self.cli(data, "marker-x", profile, path))["bits"]), 4096)

    def test_marker_x_is_explicit_atomic_and_profile_bound(self):
        from tools.property_probe import bits, queries
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"repere țintă.tsv"
            for v, profile in PROFILES:
                src = queries(profile, [90, 8, 0])
                points = b"8\t0.125\r\n90\t512.25\n"
                path.write_bytes(points)
                out = json.loads(self.cli(src, "marker-x", profile, path))
                self.assertEqual(out, {"profile":profile, "type":"float32",
                                 "bits":[bits(512.25)]*2+[bits(.125)]*2+[0,0]})
                path.write_bytes(b"90\t512.25\n8\t0.125")
                self.assertEqual(out, json.loads(self.cli(src, "marker-x", profile, path)))
                self.cli(src, "run", profile, error=True)
                self.cli(src, "marker-x", profile, error=True)
                self.cli(src[:-1], "marker-x", profile, path, error=True)
                self.cli(queries(profile, [90, 91]), "marker-x", profile, path, error=True)
                for index, replacement in ((0, 3), (2, 4), (3, 25 if v == 7 else 23),
                                           (7, 2), (11, 18 if v == 7 else 21),
                                           (12, 1), (17, 1), (18, 8), (20, 20)):
                    at = 16 + 4*index
                    changed = src[:at]+words(replacement)+src[at+4:]
                    self.cli(changed, "marker-x", profile, path, error=True)
                for bad in (b"0\t1", b"91\t1\n91\t0", b"91\tinf", b"91\tnan", b"91\t1.1x",
                            b"91\t1\0!", b"91\t1\n\n", b"91\t"+b"1"*128, b"4294967296\t1"):
                    path.write_bytes(points+bad)
                    self.cli(src, "marker-x", profile, path, error=True)

    def test_base_snapshot_without_global_table(self):
        # A CHL 7 program without globals can omit even the reserved variable.
        # CI retains its initializer. Declared globals must still match in full.
        empty = words(0, 0, 0, 0, 0, 13, 0, 1, 1, 5)
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "Script_20.sav"
            program = sample(7)
            path.write_bytes(program + empty)
            state = json.loads(self.cli(program, "inspect-save", "bw120", path))
            self.assertEqual((state["globals"], state["ticks"], state["tasks"]), (0, 13, []))
            self.assertFalse(state["executed"])
            for source, prefix, profile, cause in (
                (program, program+empty[:-1], "bw120", "word_bytes"),
                (program, program+empty+b"x", "bw120", "trailing_bytes"),
                (sample(8), sample(8)[:-len(b"Null variable\0")-12]+empty, "ci", "saved_globals"),
                (fixture(7, globals_count=1), fixture(7, globals_count=1)+empty, "bw120", "saved_globals"),
            ):
                path.write_bytes(prefix)
                self.assertIn("cause="+cause, self.cli(source, "inspect-save", profile, path, error=True))
                self.assertEqual(path.read_bytes(), prefix)

    def test_rebuild_script_state_preserves_raw_variables_and_frames(self):
        for v, profile in PROFILES:
            data = sample(v)
            data = data[:8]+words(1)+b"signal\0"+data[12:]
            data = data.replace(b"test.asm\0"+words(1,0,0),b"test.asm\0"+words(1,1,1)+b"point\0")
            if v==8:
                data = data[:-len(b"Null variable\0")-12]
            prefix = data
            if v==8:
                data += words(2,2,0)+b"Null variable\0"+words(2,1)+b"signal\0"
            def variable(t,val,name):
                return (bytes([t]) if v==7 else words(t))+words(val)+name+b"\0"
            head = words(0,21,21,2)+variable(2,0,b"Null variable")+variable(2,0x80000000,b"signal")
            task = (words(1)+variable(4,0xffffffff,b"point")+words(3,2,1,0,1,1,31,1,1)
                    +bytes([0,255,255,0])+words(0,5,5,2,1,3))
            raw = prefix+head+words(1)+task+words(19,81,3,1,217)
            with tempfile.TemporaryDirectory() as work:
                path = Path(work)/"Salvare nouă.sav"
                path.write_bytes(raw)
                result = subprocess.run([self.binary,"rebuild-save",profile,path],
                                        input=data,capture_output=True,timeout=4)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout,raw)
                self.assertEqual(path.read_bytes(),raw)
                report = json.loads(self.cli(data,"inspect-save",profile,path))
                self.assertIs(report["state_roundtrip"],True)
                self.assertEqual((report["saved_locals"],report["saved_handlers"]),(1,2))
                self.assertEqual(report["cursor_opcodes"],{"9":1})
                path.write_bytes(raw[:-2])
                self.assertIn("word_bytes",self.cli(data,"rebuild-save",profile,path,error=True))
                path.write_bytes(raw+b"x")
                self.assertIn("trailing_bytes",self.cli(data,"rebuild-save",profile,path,error=True))

    def test_closed_ci_host_stack_keeps_float_words_and_one_balanced_pair(self):
        from tools.ci_opening_workers_probe import program
        data,n=program(link="second",home=581,worker=588,observer=634)
        initial=words(3,2,0)+b"Null variable\0"+words(2,0)+b"result\0"+words(2,0)+b"watch\0"
        self.assertTrue(data.endswith(initial))
        prefix=data[:-len(initial)]
        saved=initial.replace(words(2,0)+b"result",words(4,1)+b"result")
        floats=[0x3f800000+i for i in range(7)]
        def sample(pushes=8,pops=1,length=7,kind=2,live=0,ticks=33,highest=5):
            return (prefix+words(length,pushes,pops)+b"".join(words(kind,v) for v in floats[:length])+
                    saved+words(live,ticks,0,highest,4,n+148))
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"closed.sav"
            raw=sample()
            path.write_bytes(raw)
            state=json.loads(self.cli(data,"inspect-save","ci",path))
            self.assertFalse(state["executed"])
            self.assertEqual((state["host_stack_history"],state["pending_float_words"]),([8,1],floats))
            self.assertTrue(state["state_roundtrip"])
            self.assertEqual(subprocess.run([self.binary,"rebuild-save","ci",path],input=data,
                                            check=True,timeout=3,stdout=subprocess.PIPE).stdout,raw)
            for change in (dict(pushes=7),dict(pushes=9,pops=2),dict(pops=0),dict(kind=4),
                           dict(length=6,pushes=7),dict(live=1),dict(ticks=26),dict(highest=4)):
                with self.subTest(change=change):
                    path.write_bytes(sample(**change))
                    self.assertIn("cause=stack_",self.cli(data,"inspect-save","ci",path,error=True))

    def test_closed_ci_short_retry_requires_the_measured_source_and_history(self):
        from tools.ci_opening_workers_probe import program
        initial=words(3,2,0)+b"Null variable\0"+words(2,0)+b"result\0"+words(2,0)+b"watch\0"
        saved=initial.replace(words(2,0)+b"result",words(4,1)+b"result")
        floats=[0x3f800000+i for i in range(7)]
        def sample(ticks=30,steps=135,pops=1,highest=5):
            return (data[:-len(initial)]+words(7,8,pops)+b"".join(words(2,v) for v in floats)+
                    saved+words(0,ticks,0,highest,4,n+steps))
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"short.sav"
            data,n=program(link="second",home=581,worker=588,observer=664)
            self.assertTrue(data.endswith(initial))
            raw=sample()
            path.write_bytes(raw)
            state=json.loads(self.cli(data,"inspect-save","ci",path))
            self.assertFalse(state["executed"])
            self.assertEqual((state["host_stack_history"],state["pending_float_words"]),([8,1],floats))
            self.assertTrue(state["state_roundtrip"])
            self.assertEqual(subprocess.run([self.binary,"rebuild-save","ci",path],input=data,
                                            check=True,timeout=3,stdout=subprocess.PIPE).stdout,raw)
            for change in (dict(steps=134),dict(ticks=29),dict(ticks=31),dict(pops=2),dict(highest=4)):
                path.write_bytes(sample(**change))
                self.assertIn("cause=stack_",self.cli(data,"inspect-save","ci",path,error=True))
            data,n=program(link="second",home=581,worker=588,observer=665)
            path.write_bytes(sample())
            self.assertIn("cause=stack_",self.cli(data,"inspect-save","ci",path,error=True))

    def test_save_edition_specific_structure_and_prefix(self):
        for v, profile in PROFILES:
            data = sample(v)
            prefix = data if v == 7 else data[:-len(b"Null variable\0")-12]
            var = (bytes([2]) if v == 7 else words(2)) + words(0) + b"Null variable\0"
            stack = words(0, 0, 0)
            header = prefix + stack + words(1) + var
            task = words(0, 1, 2, 0, 0, 0, 0, 6, 1, 1) + bytes(4) + stack + words(0)
            end = words(10, 0, 1, 1, 7)
            blob = header + words(1) + task + end
            with tempfile.TemporaryDirectory() as root:
                file = Path(root) / "Script_20.sav"
                def observe(raw, reason=None):
                    file.write_bytes(raw)
                    result = self.cli(data, "inspect-save", profile, file, error=bool(reason))
                    self.assertEqual(raw, file.read_bytes())
                    if reason:
                        self.assertIn("cause="+reason, result)
                        self.assertIn("profile="+profile, result)
                        return
                    return json.loads(result)
                rep = observe(blob)
                self.assertFalse(rep["executed"])
                self.assertEqual((rep["profile"], rep["ticks"], rep["instructions"]), (profile,10,7))
                self.assertEqual(rep["tasks"][0]["script"], 1)
                self.assertEqual(rep["tasks"][0]["id"], 1)
                self.assertEqual(rep["globals"], 1)
                from sdk import slots
                area = Path(root).resolve()
                reference = area/"own.zip"
                with zipfile.ZipFile(reference, "w") as archive:
                    archive.writestr(slots.EDITIONS[profile]+"/Challenge.chl", data)
                folder = area/"20"
                folder.mkdir()
                for name in slots.names(profile, "20"):
                    (folder/name).write_bytes(blob if name.startswith("Script_") else b"own data")
                backup = area/"copy.zip"
                copy = area/"return"
                answer = slots.process("backup",profile,folder,reference,self.binary,backup)
                returned = slots.process("restore",profile,backup,reference,self.binary,copy)
                self.assertEqual(answer["ticks"],10)
                self.assertEqual(answer["backup_sha256"],returned["backup_sha256"])
                self.assertEqual((copy/"20/Script_20.sav").read_bytes(),blob)
                (folder/"Script_20.sav").write_bytes(blob[:-1])
                with self.assertRaisesRegex(ValueError,"word_bytes"):
                    slots.process("backup",profile,folder,reference,self.binary,area/"broken.zip")
                self.assertFalse((area/"broken.zip").exists())
                self.assertEqual(observe(header+words(0)+end)["tasks"], [])
                observe(blob[:-1], "word_bytes")
                observe(blob+b"\x00", "trailing_bytes")
                observe(b"X"+blob[1:], "program_prefix")
                observe(header+words(2)+task+task+end, "task_id")
                observe(header+words(1)+task[:32]+words(7)+task[36:]+end, "task_script")
                observe(header+words(1)+task[:8]+words(5)+task[12:]+end, "task_pc")
                observe(header+words(1)+task[:16]+words(3)+task[20:]+end, "task_wait")
                observe(header+words(1)+task[:16]+words(1)+task[20:]+end, "wait_cycle")
                observe(header+words(0xFFFFFFFF), "active_tasks")
                observe(prefix+words(1,1,0), "stack_count")
                observe(prefix+stack+words(2), "saved_globals")
                if v == 8:
                    observe(data + blob[len(prefix):], "stack_count")

    def test_lookup_never_selects_an_implicit_entry(self):
        for version, profile in PROFILES:
            data = sample(version)
            for name, ids in [("Share", [1]), ("share", []), ("Other", [])]:
                row = json.loads(self.cli(data, "lookup", profile, name))
                self.assertEqual(row, {"profile":profile, "executed":False, "matching_ids":ids})
            self.cli(data, "lookup", profile, "", error=True)
            self.cli(data, "lookup", profile, error=True)

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.binary = Path(temp.name) / "chl-engine"
        subprocess.run(["g++", "-std=c++20", "main.cpp", "script.cpp", "reader.cpp",
                        "-ffp-contract=off", "-o", cls.binary], cwd=ROOT / "engine", timeout=18, check=True)

    def cli(self, payload, action="audit", profile="bw120", *args, error=False):
        result = subprocess.run([self.binary, action, profile, *args], input=payload,
                                capture_output=True, timeout=3)
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        if error:
            self.assertEqual(result.stdout, b"")
            self.assertTrue(result.stderr)
            return result.stderr.decode().strip()
        return result.stdout

    def diagnostic(self, raw, action, version, stage, cause, observed, limit, *args):
        profile = dict(PROFILES)[version]
        message = self.cli(raw, action, profile, *args, error=True)
        expected = (f"CHL profile={profile} version={version} stage={stage} cause={cause} "
                    f"observed={observed} limit={limit} ")
        self.assertTrue(message.startswith(expected) and message[len(expected):], message)
        self.assertNotIn("\n", message)
        return message

    def test_interpreter_limits_independent_of_audit(self):
        for v, profile in PROFILES:
            accepted = fixture(v, scripts=64)
            self.assertEqual(json.loads(self.cli(accepted, "run", profile))["steps"], 5)
            self.assertIn(b"begin script Entry63", self.cli(accepted, "decompile", profile))
            self.assertEqual(json.loads(self.cli(arithmetic(v, 8192), "run", profile))["steps"], 8192)
            cases = [
                (fixture(v, scripts=65), "scripts", 65, 64),
                (arithmetic(v, 8193), "instructions", 8193, 8192),
                (fixture(v, starts=()), "autorun", 0, 1),
                (fixture(v, starts=(1, 2), scripts=2), "autorun", 2, 1),
                (fixture(v, globals_count=1), "globals", 1, 0),
                (fixture(v, data_bytes=2), "data_bytes", 2, 0),
                (fixture(v, parameters=1, locals_count=1), "autorun_parameters", 1, 0),
                (fixture(v, scripts=2, parameters=17, locals_count=17), "parameters", 17, 16),
                (fixture(v, locals_count=257), "locals", 257, 256),
                (fixture(v, kind=2), "script_kind", 2, 1),
                (fixture(v, body=words(2, v-7, 2, 0, 1)*129 + words(0, 0, 0, 0, 2)),
                 "stack", 129, 128),
            ]
            if v == 8:
                cases.extend([(fixture(v, tasks=1), "tasks", 1, 0),
                              (fixture(v, initializers=0), "initializers", 0, 1),
                              (fixture(v, initializers=2), "initializers", 2, 1)])
            for raw, cause, observed, limit in cases:
                with self.subTest(version=v, cause=cause, observed=observed):
                    self.assertFalse(json.loads(self.cli(raw, "audit", profile))["executed"])
                    for action in ("run", "decompile"):
                        self.diagnostic(raw, action, v, "verify", cause, observed, limit)

    def test_reader_and_link_diagnostics(self):
        for v, _ in PROFILES:
            raw = sample(v)
            self.diagnostic(raw[:3], "audit", v, "read", "word_bytes", 3, 4)
            self.diagnostic(sample(15-v), "run", v, "read", "version", 15-v, v)
            self.diagnostic(raw[:12] + words(500001), "run", v, "read", "instructions", 500001, 500000)
            self.diagnostic(raw[:8] + words(65537), "audit", v, "read", "globals", 65537, 65536)
            self.diagnostic(raw[:8] + words(0, 0, 0, 65537), "audit", v, "read", "scripts", 65537, 65536)
            self.diagnostic(raw[:8] + words(1) + b"x"*1025 + b"\0", "audit", v, "read", "name_bytes", 1025, 1024)
            self.diagnostic(raw + b"X", "audit", v, "read", "trailing_bytes", 1, 0)
            self.diagnostic(sample(v, start_id=2), "audit", v, "verify", "autorun_target", 2, "script_id")
            for offset, cause, maximum in [(16, "opcode", 29 if v == 7 else 44), (24, "type", v-1)]:
                bad = raw[:offset] + words(maximum+1) + raw[offset+4:]
                self.diagnostic(bad, "audit", v, "read", cause, maximum+1, maximum)

    def test_unsupported_operation_in_unreached_script(self):
        for v, profile in PROFILES:
            raw = fixture(v, scripts=2)
            start = 16 + 6*20
            for op, cause, observed, limit in ((5, "native_id", 1, "unsupported"),
                                                (21, "opcode", 21, "supported_subset")):
                bad = raw[:start] + words(op, v-7, 1, 1, 1) + raw[start+20:]
                self.assertEqual(json.loads(self.cli(bad, "audit", profile))["scripts"], 2)
                for action in ("run", "decompile"):
                    msg = self.diagnostic(bad, action, v, "verify", cause, observed, limit)
                    self.assertIn("nesuportat", msg)
                    if op == 5:
                        self.assertIn("script=2 pc=6 sys=1", msg)

    def test_opcode_24_profile_modes_and_cycles(self):
        for v, profile in PROFILES:
            raw = chain(v, recursive=True)
            index = 16 + 2 * 20 + 4
            for mode in (v-7, v-6):
                changed = raw[:index] + words(mode) + raw[index+4:]
                detail = json.loads(self.cli(changed, "classify", profile))
                audit = json.loads(self.cli(changed, "audit", profile))
                self.assertEqual(audit.keys(), chl_static.AUDIT)
                self.assertEqual({key: detail[key] for key in audit}, audit)
                self.assertIs(detail["executed"], False)
                self.assertEqual(detail["sync_call_sites"], 3 - (mode == v-6))
                self.assertEqual(detail["async_start_sites"], int(mode == v-6))
                self.assertEqual(detail["static_call_graph_from_autorun_including_roots"], 3)
                if mode == v-6:
                    self.diagnostic(changed, "run", v, "verify", "call_kind", "async", "sync")
            for mode in (2 if v == 7 else 0, 0xffffffff):
                bad = raw[:index] + words(mode) + raw[index+4:]
                for action in ("audit", "classify", "run"):
                    self.diagnostic(bad, action, v, "verify", "call_mode", mode, f"{v-7}..{v-6}")
            self.diagnostic(chain(15-v), "classify", v, "read", "version", 15-v, v)
            self.cli(raw[:-1], "classify", profile, error=True)
            code = (words(21, v-7, 1, 0, 1)*2 + words(24, v-6, 1, 1, 2)
                    + words(5, v-7, 0, 9, 3) + words(0, 0, 0, 0, 4))
            report = json.loads(self.cli(fixture(v, body=code), "classify", profile))
            self.assertEqual(report["direct_self_call_sites"], 1)
            self.assertEqual(report["sleep_sites"], 2)
            self.assertEqual(report["scripts_containing"],
                             {"native": 1, "sleep": 1, "async_start": 1, "async_start_or_sleep": 1})
            self.assertEqual(report["unbound_sys"], [{"id": 9, "mode": v-7, "type": 0,
                                                       "script": 1, "pc": 3, "reason": "no_verified_binding"}])

    def test_external_entries_never_create_autorun(self):
        entries = self.binary.parent / "entries.tsv"
        for v, profile in PROFILES:
            raw = chain(v)
            pos = 16 + struct.unpack_from("<I", raw, 12)[0] * 20
            no_auto = raw[:pos] + words(0) + raw[pos+8:]
            detail = json.loads(self.cli(no_auto, "classify", profile))
            self.assertIs(detail["autorun_present"], False)
            self.assertEqual(detail["static_call_graph_from_autorun_including_roots"], 0)
            for status in detail["entry_sources"].values():
                self.assertEqual(status, {"status": "unverified", "roots": 0, "reachable": 0})
            entries.write_bytes(b"event\t47\r\ninit 21\nexternal 5")
            supplied = json.loads(self.cli(no_auto, "classify", profile, entries))
            self.assertEqual(supplied["static_call_graph_from_autorun_including_roots"], 0)
            for source, reachable in (("event", 2), ("init", 1), ("external", 3)):
                self.assertEqual(supplied["entry_sources"][source],
                                 {"status": "declared", "roots": 1, "reachable": reachable})
            self.diagnostic(no_auto, "run", v, "verify", "autorun", 0, 1)
            for bad in (b"event 999", b"event 5\nevent 5", b"init 5x", b"unknown 5",
                        b"event 5\0", b"event " + b"0"*80):
                entries.write_bytes(bad)
                self.cli(no_auto, "classify", profile, entries, error=True)

    def test_dependencies_bound_to_roots_without_execution(self):
        entries = self.binary.parent / "scope.tsv"
        for version,profile in PROFILES:
            for cycle in (False,True):
                raw = bytearray(chain(version,recursive=cycle))
                for pc,identifier in ((0,23),(7,9),(14,23)):
                    at = 16 + 20*pc
                    raw[at:at+20] = words(5,version-7,1 if pc else 2,identifier,1)
                end = 16 + struct.unpack_from("<I",raw,12)[0]*20
                raw = raw[:end]+words(0)+raw[end+8:]
                empty = json.loads(self.cli(raw,"dependencies",profile))
                self.assertEqual(empty["sources"]["combined"]["reachable"],0)
                self.assertEqual(empty["sources"]["combined"]["unbound"],[])
                entries.write_text("external 47\nevent 5\n")
                result = json.loads(self.cli(raw,"dependencies",profile,entries))
                self.assertIs(result["executed"],False)
                self.assertEqual(result["profile"],profile)
                ext = result["sources"]["external"]
                self.assertEqual(ext["reachable"],3 if cycle else 2)
                self.assertEqual(ext["sites"],3 if cycle else 2)
                sites = {s["id"]:s for s in ext["unbound"]}
                self.assertEqual(sites[23]["depth"],1)
                self.assertEqual(sites[23]["pc"],14)
                self.assertEqual(sites[9]["depth"],0)
                self.assertEqual(sites[23]["mixed_encoding"],cycle)
                if cycle:
                    self.assertEqual(sites[23]["different_encoding"],
                                     {"script":5,"pc":0,"mode":version-7,"type":2})
                else:
                    self.assertNotIn("different_encoding",sites[23])
                merged = result["sources"]["combined"]
                self.assertEqual(merged["sites"],3)
                self.assertEqual(merged["roots"],2)
                self.assertEqual(merged["reachable"],3)
                both = {s["id"]:s for s in merged["unbound"]}[23]
                self.assertEqual(both["pc"],0)
                self.assertEqual(both["different_encoding"]["pc"],14)
                entries.write_text("event 5\nexternal 47\n")
                self.assertEqual(json.loads(self.cli(raw,"dependencies",profile,entries)),result)
                entries.write_text("external 999\n")
                self.cli(raw,"dependencies",profile,entries,error=True)

    def test_chl8_preserves_initializer_bits_and_checks_names(self):
        prefix = fixture(8, globals_count=2, initializers=0)[:-4] + words(3)
        prefix += words(2, 1) + b"reserved\0" + words(2, 0x80000000) + b"g\0"
        prefix += words(2, 0x3f800000)
        for name in (b"g", b"wrong"):
            raw = prefix + name + b"\0"
            detail = json.loads(self.cli(raw, "classify", "ci"))
            self.assertEqual(detail["nonzero_initializers_excluding_first"], 1)
            self.assertEqual(detail["initializer_names_after_first_match_globals"], name == b"g")

    def test_compare_archive_uses_independent_expected_values(self):
        archive = self.binary.parent / "own.zip"
        reference = self.binary.parent / "own.json"
        expected = {"profiles": {}, "shared_numeric_native_ids": 0}
        with zipfile.ZipFile(archive, "w") as pack:
            for folder, v in chl_static.PROFILES.values():
                raw = sample(v)
                pack.writestr(folder + "/Challenge.chl", raw)
                expected["profiles"][folder] = {
                    "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                    "chl_version": v, "executed": False, "global_slots": 0,
                    "scripts": 1, "autorun": 1, "instructions": 5, "distinct_opcodes": 4,
                    "native_calls": 0, "distinct_native_ids": 0, "script_calls": 0,
                    "distinct_call_targets": 0, "jumps": 0, "backward_or_self": 0,
                    "handlers": 0, "task_variables": 0, "initializers": int(v == 8),
                    "data_bytes": 0, "locals_total": 0, "max_locals": 0, "max_parameters": 0,
                    "largest_script_instructions": 5, "distinct_source_filename_fields": 1,
                    "script_kind_counts": {"1": 1}, "sync_call_sites": 0, "async_start_sites": 0,
                    "sleep_sites": 0, "direct_self_call_sites": 0, "call_mode_counts": {},
                    "scripts_containing": {}, "scripts_not_targeted_by_opcode_24": 1,
                    "static_call_graph_from_autorun_including_roots": 1,
                    "opcodes_by_id": {"2": 2, "3": 1, "9": 1, "0": 1}, "native_sites_by_id": {},
                }
                if v == 8:
                    expected["profiles"][folder].update(initializer_names_after_first_match_globals=True,
                                                       nonzero_initializers_excluding_first=0)
        reference.write_text(json.dumps(expected))
        result = chl_static.compare(self.binary, archive, reference, {}, roundtrip=True)
        for profile in chl_static.PROFILES:
            self.assertEqual(result["profiles"][profile]["matched_audit_fields"], 16)
            self.assertTrue(result["profiles"][profile]["exact_chlir_roundtrip"])
        expected["profiles"]["CreatureIsle"]["async_start_sites"] = 1
        reference.write_text(json.dumps(expected))
        with self.assertRaisesRegex(ValueError, "async_start_sites"):
            chl_static.compare(self.binary, archive, reference, {})

    def test_verified_sys_signatures_and_explicit_invocation(self):
        target = self.binary.parent / "check-native"
        subprocess.run(["g++", "-std=c++20", "check_native.cpp", "script.cpp",
                        "-ffp-contract=off", "-o", target], cwd=ROOT / "engine", timeout=18, check=True)
        result = subprocess.run([target], capture_output=True, timeout=3, check=True)
        self.assertEqual(result.stdout, b"synthetic signatures and explicit entries passed\n")

    def test_native_consumers_separate_cast_join_and_deferred_use(self):
        executable = self.binary.parent/"check-uses"
        subprocess.run(["g++","-std=c++20","check_uses.cpp","reader.cpp","-Wall","-Wextra","-Werror",
                        "-o",executable],cwd=ROOT/"engine",timeout=18,check=True)
        for v,profile in PROFILES:
            m = v-7
            body = b"".join(words(op,m,kind,arg,1) for op,kind,arg in [
                (5,0,9),(3,2,1),(5,2,9),(3,1,1),(5,2,9),(23,6,0),
                (5,0,9),(2,2,1),(5,0,9),(3,1,0),(20,1,9),(5,0,2),(0,0,0)])
            raw = fixture(v,body=body)
            def inspect(number,program=raw,fail=False):
                result = subprocess.run([executable,profile,str(number)],input=program,capture_output=True,timeout=4)
                self.assertEqual(result.returncode,2 if fail else 0,result.stderr)
                if not fail:
                    return json.loads(result.stdout)
            detail = inspect(9)
            self.assertEqual(detail["sites"],5)
            self.assertFalse(detail["executed"])
            self.assertFalse(detail["return_type_verified"])
            self.assertEqual({row["context"] for row in detail["contexts"]},
                             {"pop","cast","join","undetermined"})
            self.assertEqual(sum(row["count"] for row in detail["contexts"]),5)
            self.assertEqual(inspect(2)["contexts"][0]["context"],"undetermined")
            for number in (0,-1,999,"2x",3):
                inspect(number,fail=True)
            inspect(9,raw[:-1],fail=True)

    def test_explicit_native_variants_preserve_the_stack_on_error(self):
        target = self.binary.parent / "check-host"
        subprocess.run(["g++", "-std=c++20", "check_host.cpp", "script.cpp",
                        "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-ffp-contract=off", "-o", target],
                       cwd=ROOT / "engine",timeout=24,check=True)
        result = subprocess.run([target],capture_output=True,timeout=4,check=True)
        self.assertIn(b"two encodings and transactional stack passed",result.stdout)

    def test_execution_budgets_survive_pause_and_resume(self):
        for v, profile in PROFILES:
            self.diagnostic(chain(v, recursive=True), "run", v, "execute", "frames", 33, 32)
            raw = sample(v)
            zero = raw[:48] + words(0) + raw[52:]
            self.diagnostic(zero, "run", v, "execute", "divisor", 0, "nonzero")
            self.diagnostic(raw, "pause", v, "verify", "pause_steps", 100000, "1..99999", "100000")
            loop = endless(v)
            self.diagnostic(loop, "run", v, "execute", "steps", 100001, 100000)
            state = self.binary.parent / "endless.chs"
            state.write_bytes(self.cli(loop, "pause", profile, "99999"))
            self.diagnostic(loop, "resume", v, "execute", "steps", 100001, 100000, state)
            state.write_bytes(state.read_bytes()[:-1])
            self.diagnostic(loop, "resume", v, "verify", "state_integrity", "mismatch", "canonical", state)
            state.write_bytes(bytes(163840))
            self.diagnostic(loop, "resume", v, "read", "state_bytes", 163840, 163839, state)

    def test_read_budget_detects_first_excess_byte(self):
        for v, profile in PROFILES:
            size = 16 * 1024 * 1024
            raw = fixture(v, data_bytes=size - len(fixture(v)))
            self.assertEqual(len(raw), size)
            self.assertFalse(json.loads(self.cli(raw, "audit", profile))["executed"])
            self.diagnostic(raw + bytes(8192), "audit", v, "read", "file_bytes", size+1, size)

    def test_resume_pre_diagnostic_states(self):
        # Bytes saved by d4d5c157 at step 3. Keep these independent of the current writer.
        states = {
            7: (b"CHS1 7 11933305239571701661 3 3 0 0 1 0 1082654720 7413614911563836962\n",
                b"CHS2 7 13463022387669282509 3 0 2 5 3 0 0 0 47 7 0 0 0 0 753604058154553579\n"),
            8: (b"CHS1 8 3641948506830294122 3 3 0 0 1 0 1082654720 14885080458896890303\n",
                b"CHS2 8 2163254834560631097 3 0 2 5 3 0 0 0 47 7 0 0 0 0 12927207597188865231\n"),
        }
        state = self.binary.parent / "previous.chs"
        for v, profile in PROFILES:
            for raw, old in zip((sample(v), chain(v)), states[v]):
                state.write_bytes(old)
                self.assertEqual(self.cli(raw, "pause", profile, "3"), old)
                self.assertEqual(self.cli(raw, "resume", profile, state), self.cli(raw, "run", profile))
                self.assertEqual(state.read_bytes(), old)

    def test_both_formats_and_resume(self):
        for version, profile in ((7, "bw120"), (8, "ci")):
            with self.subTest(version=version):
                raw = sample(version)
                audit = json.loads(self.cli(raw, "audit", profile))
                self.assertEqual(audit["instructions"], 5)
                self.assertFalse(audit["executed"])
                self.assertIn(b"discard (8.5 / 2)", self.cli(raw, "decompile", profile))
                output = self.cli(raw, "run", profile)
                self.assertEqual(json.loads(output)["last"], 4.25)
                state = self.binary.parent / "resume.chs"
                for at in (1, 2, 3, 4):
                    state.write_bytes(self.cli(raw, "pause", profile, str(at)))
                    self.assertEqual(self.cli(raw, "resume", profile, state), output)
                state.write_bytes(state.read_bytes()[:-1])
                self.cli(raw, "resume", profile, state, error=True)

    def test_reject_malformed_or_unsupported(self):
        raw = sample(7)
        for bad in (raw[:-1], raw + b"X", sample(8), sample(7, start_id=2),
                    raw[:8] + words(0xffffffff) + raw[12:], raw[:16] + words(30) + raw[20:]):
            self.cli(bad, error=True)
        for cut in (0, 3, 15, 20, 128, 150, 300, 4100):
            self.cli(sample(8)[:cut], "audit", "ci", error=True)
        native = raw[:56] + words(5, 0, 1, 1, 2) + raw[76:]
        self.assertEqual(json.loads(self.cli(native))["native_calls"], 1)
        for action in ("run", "decompile"):
            self.cli(native, action, error=True)

    def test_nested_resume_and_depth_limit(self):
        state = self.binary.parent / "chain.chs"
        for version, profile in ((7, "bw120"), (8, "ci")):
            raw = chain(version)
            source = self.cli(raw, "decompile", profile)
            self.assertIn(b"run script Middle\n", source)
            self.assertIn(b"run script Last\n", source)
            expected = self.cli(raw, "run", profile)
            self.assertEqual(json.loads(expected)["callee"], {"name": "Middle", "locals": {}})
            for step, depth in ((3, 2), (6, 3), (11, 2), (14, 1)):
                saved = self.cli(raw, "pause", profile, str(step))
                self.assertEqual(int(saved.split()[5]), depth)
                state.write_bytes(saved)
                self.assertEqual(self.cli(raw, "resume", profile, state), expected)
            self.cli(chain(version, recursive=True), "run", profile, error=True)

    def test_reject_wrong_parent_even_with_valid_checksum(self):
        raw = chain(7)
        fields = self.cli(raw, "pause", "bw120", "6").split()
        fields[7] = b"2"  # the previous instruction is no longer a call
        prefix = b" ".join(fields[:-1])
        h = 14695981039346656037
        for byte in prefix:
            h = ((h ^ byte) * 1099511628211) % (1 << 64)
        state = self.binary.parent / "wrong.chs"
        state.write_bytes(prefix + b" " + str(h).encode() + b"\n")
        self.cli(raw, "resume", "bw120", state, error=True)


class EvidenceTest(unittest.TestCase):
    def test_edition_separation(self):
        evidence = json.loads((ROOT / "evidence/chl-xp.json").read_bytes())
        before = evidence["snapshots"]["installed"]
        after = evidence["snapshots"]["patched"]
        self.assertEqual(before["ci"], after["ci"])
        self.assertEqual(after["ci"]["primary"], after["ci"]["batch"])
        self.assertEqual(before["bw120"]["primary"], after["bw120"]["backup"])
        self.assertNotEqual(after["bw120"]["backup"], after["bw120"]["primary"])
        for profile in before:
            previous = json.loads((ROOT / f"evidence/corpus-{profile}.json").read_bytes())
            stats = evidence["distinct_contents"][before[profile]["primary"]]
            for field in evidence["compared_with_java"]:
                self.assertEqual(previous[field], stats[field])
        for item in evidence["distinct_contents"].values():
            self.assertFalse(item["executed"])

    def test_fixture_provenance(self):
        results = json.loads((ROOT / "evidence/engine.json").read_bytes())
        for profile in ("bw120", "ci"):
            tests = results["profiles"][profile]
            for key, record in tests.items():
                source = ROOT / "examples/authoring" / record["source"]
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), record["source_sha256"])
                if key != "difference":
                    self.assertTrue(record["recompiled_exact"])
            self.assertEqual(tests["loop"]["result"]["locals"]["scoreValue"], 17)
            self.assertEqual(len(set(tests["loop"]["resumed_exact"])), 4)
            self.assertEqual(tests["orchard"]["result"]["callee"]["locals"]["waterYield"], 10)
            self.assertEqual(len(set(tests["orchard"]["resumed_exact"])), 4)
        demo = json.loads((ROOT / "evidence/island.json").read_bytes())
        self.assertEqual(demo["binary_sha256"], demo["desktop"]["installed_sha256"])
        for profile in ("bw120", "ci"):
            self.assertEqual(demo["orchard_sha256"], results["profiles"][profile]["orchard"]["source_sha256"])
            self.assertTrue(demo["profiles"][profile]["completed"])
            self.assertEqual(demo["profiles"][profile]["gpu_soil_checks"], 12)
        self.assertEqual(demo["workshop"]["water_read_from_manual_save"],
                         demo["edited_ci"]["water_after_first_irrigation"])
        self.assertNotEqual(demo["profiles"]["ci"]["water_after_first_irrigation"],
                            demo["edited_ci"]["water_after_first_irrigation"])
        wine = json.loads((ROOT / "evidence/wine-probe.json").read_bytes())
        probe = wine["independent_probe"]
        self.assertEqual(hashlib.sha256((ROOT / probe["source"]).read_bytes()).hexdigest(),
                         probe["source_sha256"])
        self.assertEqual({row["bits"] for row in probe["results"]}, {32, 64})
        for row in probe["results"]:
            self.assertEqual(row["position_errors"], 0)
            self.assertEqual(row["triangle"] + row["background"], 4096)
        self.assertGreater(probe["negative"]["position_errors"], 0)
