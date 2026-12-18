"""Synthetic nested Wine API calls only. No installation or real trace needed."""
import io
from pathlib import Path
import tempfile
import unittest

from tools import observe_wine, property_probe as probe, start_events
if __package__:
    from .test_start_events import sequence
else:
    from test_start_events import sequence


def stack_for(profile):
    stack = []
    handle = 40
    prop = 23 if profile == "bw120" else 25

    def marker(x):
        nonlocal handle
        handle += 1
        stack.extend(("POP", value) for value in (probe.bits(512), 0, probe.bits(x), 0, 1))
        stack.extend([("PUSH", handle, 4), ("POP", handle)])

    for x in (512, 512.25, 575.875, None):
        if x is not None:
            marker(x)
            stack.extend(("PUSH", probe.bits(i), 3) for i in (x, 0, 512))
        for _ in range(2):
            if x is not None:
                marker(x)
            else:
                stack.append(("POP", 0))
            stack.extend([("POP", prop), ("PUSH", probe.bits(x or 0), 2)])
    return stack


def pair(op):
    method, value, *tag = op
    args = f"{value:08x},{tag[0]:08x}" if tag else "12341111"
    result = "00000001" if tag else f"{value:08x}"
    return (f"0010:CALL ScriptLibraryR.{method}({args}) ret=00abc000\n"
            f"0010:RET  ScriptLibraryR.{method}() retval={result} ret=00abc000\n").encode()


def trace(profile):
    raw = sequence(profile, number=0, closed=True)
    split = raw.index(b"0010:RET  ScriptLibraryR.LookIn")
    return raw[:split] + b"".join(map(pair, stack_for(profile))) + raw[split:]


class MarkerTest(unittest.TestCase):
    def test_child_observation_requires_assignment_and_release(self):
        from tools.handoff_probe import batches,decode
        value=probe.bits
        points=[(620.,831.),(712.,415.)]
        frames={}
        for tick,signals in batches(0).items():
            events=frames[tick]=[]
            def pop(*items):
                events.extend(("POP",x) for x in items)
            def select(key):
                x,z=points[key]
                pop(0,value(10.),value(z),0,value(x),5000,9)
                events.append(("PUSH",41+key,4))
                pop(41+key)
            for s in signals:
                if not s:
                    pop(521 if tick==6 else 0)
                    events.append(("PUSH",int(tick==6),6))
                    continue
                if s==80:
                    pop(41,value(.25),6,41)
                if s==81:
                    pop(value(-.5),6,41)
                pop(value(512.),0,value(500.+s),0,1)
                events.append(("PUSH",500+s,4))
                if s==21:
                    pop(521)
                pop(500+s,25)
                events.append(("PUSH",value(500.+s),2))
                if s==10:
                    select(0)
                if s==11:
                    select(1)
                    pop(41,value(.75),6,42)
            if tick in (6,7):
                pop(42 if tick==6 else 41)
        self.assertEqual(len(decode(frames,points,0)),22)
        for tick,pos in [(2,17),(6,20),(6,60),(6,63),(6,-1),(7,11),(7,-1)]:
            bad={**frames,tick:frames[tick].copy()}
            bad[tick][pos]=("POP",43)
            with self.assertRaises(ValueError):
                decode(bad,points,0)

    def test_isolated_program_and_no_shared_profile(self):
        launcher = (observe_wine.start.HERE/"wine.sh").read_text()
        self.assertNotIn("ScriptLibraryR.POP", observe_wine.instrument(launcher))
        self.assertIn("ScriptLibraryR.PUSH", observe_wine.instrument(launcher, marker=True))
        for profile in probe.PROFILES:
            with tempfile.TemporaryDirectory() as work:
                source = Path(work)
                original = source/"game"/probe.TARGETS[profile]
                original.parent.mkdir(parents=True)
                original.write_bytes(b"untouched")
                cmd = ["--chdir", "/home/lab"]
                bound = probe.mount_probe(cmd, source, source, profile)
                self.assertEqual(bound[0], "--ro-bind")
                self.assertEqual(bound[1].read_bytes(), probe.program(profile)[0])
                self.assertEqual(bound[2], "/media/game/"+probe.TARGETS[profile])
                self.assertEqual(bound[3:], cmd)
                self.assertEqual(probe.program(profile)[1], 125)
                with self.assertRaises(FileExistsError):
                    probe.mount_probe(cmd, source, source, profile)
                with self.assertRaises(ValueError):
                    observe_wine.record(source, profile, True, 2, marker=True)
                self.assertEqual(original.read_bytes(), b"untouched")

    def test_objects_controls_only_overlay_the_selected_synthetic_program(self):
        from tools.object_probe import program, CONTROLS
        for profile in probe.PROFILES:
            for control,(pauses,signal) in CONTROLS.items():
                with tempfile.TemporaryDirectory() as work:
                    root = Path(work)
                    original = root/"game"/probe.TARGETS[profile]
                    original.parent.mkdir(parents=True)
                    original.write_bytes(b"untouched")
                    bound = probe.mount_probe(["--chdir","/home/lab"],root,root,profile,objects=control)
                    self.assertEqual(bound[0],"--ro-bind")
                    self.assertEqual(bound[1].read_bytes(),program(profile,yields=pauses,signal=signal)[0])
                    self.assertEqual(original.read_bytes(),b"untouched")

    def test_nested_calls_require_one_thread_and_one_update(self):
        for profile in probe.PROFILES:
            raw = trace(profile)
            event, stack = start_events.parse_probe(io.BytesIO(raw), profile)
            self.assertEqual(event["exit_updates"], [3])
            self.assertEqual(stack, stack_for(profile))
            self.assertEqual(len(probe.observations(profile, stack)), 4)
            with self.assertRaises(ValueError):
                start_events.parse(io.BytesIO(raw), profile)
            call = pair(stack[0])
            # Snoop may decorate an output address before POP overwrites it.
            address = b"POP(12341111)"
            noted = raw.replace(address,b'POP(12341111 "abc123")',1)
            self.assertNotEqual(noted,raw)
            self.assertEqual(start_events.parse_probe(io.BytesIO(noted),profile)[1],stack)
            escaped=raw.replace(address,rb'POP(12341111 "x\\y")',1)
            self.assertEqual(start_events.parse_probe(io.BytesIO(escaped),profile)[1],stack)
            for bad_args in (b'POP(12341111,00000001)',b'POP(12341111 "a" "b")',rb'POP(12341111 "x\y")'):
                with self.assertRaises(ValueError):
                    start_events.parse_probe(io.BytesIO(raw.replace(address,bad_args,1)),profile)
            look = b"0010:RET  ScriptLibraryR.LookIn"
            tail = raw.rfind(look)
            for bad in (raw.replace(b"0010:CALL ScriptLibraryR.POP", b"0011:CALL ScriptLibraryR.POP", 1),
                        raw.replace(b"00abc000", b"00abc001", 1),
                        raw.replace(call, call.splitlines(keepends=True)[0], 1),
                        raw[:tail]+call+raw[tail:], call+raw, raw.replace(call, call*270, 1),
                        raw.replace(b"StartScript() retval=00000000", b"StartScript() retval=00000001"),
                        raw.replace(b"Wine exit 0", b"Wine exit 7"), raw[:-12],
                        raw.replace(b"00000004)", b"ZZZZZZZZ)", 1), sequence(profile, closed=True)):
                with self.assertRaises(ValueError):
                    start_events.parse_probe(io.BytesIO(bad), profile)

    def test_external_argument_requires_one_failed_entry_on_the_same_update(self):
        body=trace("ci")
        index=body.index(b"0010:CALL ScriptLibraryR.SaveState")
        push=pair(("PUSH",probe.bits(1.25),2))
        entry=(b'0010:CALL ScriptLibraryR.StartScript(12340000,12340008 "Event",0000007f) ret=00abcdef\n'
               b'0010:RET  ScriptLibraryR.StartScript() retval=00000000 ret=00abcdef\n')
        def inject(extra):
            return io.BytesIO(body[:index]+extra+body[index:])
        _,frames,external=start_events.parse_host_frames(inject(push+entry))
        self.assertEqual(external,[(3,probe.bits(1.25))])
        self.assertEqual(frames[1],stack_for("ci"))
        with self.assertRaises(ValueError):
            start_events.parse_frames(inject(push+entry),"ci")
        for extra in (push,entry,entry+push,push+entry+entry,(push+entry)*8,
                      push+entry.replace(b"retval=00000000",b"retval=00000001"),
                      pair(("PUSH",1,4))+entry):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(extra))

    def test_external_object_is_a_separate_balanced_pair(self):
        raw=trace("ci")
        push=pair(("PUSH",probe.bits(1.25),2))
        entry=(b'0010:CALL ScriptLibraryR.StartScript(12340000,12340008 "Event",0000007f) ret=00abcdef\n'
               b'0010:RET  ScriptLibraryR.StartScript() retval=00000000 ret=00abcdef\n')
        at=raw.rindex(b"0010:CALL ScriptLibraryR.LookIn")
        end=raw.index(b"0010:CALL ScriptLibraryR.SaveState")
        def inject(extra,n=7):
            return io.BytesIO(raw[:at]+(push+entry)*n+raw[at:end]+extra+raw[end:])
        take=pair(("PUSH",18,4))
        drop=pair(("POP",18))
        event,frames,external=start_events.parse_host_frames(inject(take+drop),paired=True)
        self.assertEqual(event["host_reference_pairs"],[(3,18)])
        self.assertEqual(external,[(2,probe.bits(1.25))]*7)
        self.assertEqual(frames[1],stack_for("ci"))
        with self.assertRaises(ValueError):
            start_events.parse_host_frames(inject(take+drop))
        with self.assertRaises(ValueError):
            start_events.parse_host_frames(inject(take+drop,6),paired=True)
        event,alone,external=start_events.parse_host_frames(inject(take+drop,0),standalone=True)
        self.assertEqual(event["host_reference_pairs"],[(3,18)])
        self.assertEqual((alone,external),(frames,[]))
        for count in (1,6,7):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(take+drop,count),standalone=True)
        for kwargs in ({},{"paired":True},{"paired":True,"standalone":True}):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(take+drop,0),**kwargs)
        for extra in (b"",take,drop,take+take+drop,take+entry+drop,take+pair(("POP",17)),(take+drop)*2,
                      pair(("PUSH",0,4))+pair(("POP",0)),pair(("PUSH",18,2))+drop):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(extra),paired=True)
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(extra,0),standalone=True)

    def test_external_pair_between_two_and_five_floats_is_explicit(self):
        raw=trace("ci")
        push=pair(("PUSH",probe.bits(1.25),2))
        entry=(b'0010:CALL ScriptLibraryR.StartScript(12340000,12340008 "Event",0000007f) ret=00abcdef\n'
               b'0010:RET  ScriptLibraryR.StartScript() retval=00000000 ret=00abcdef\n')
        at=raw.rindex(b"0010:CALL ScriptLibraryR.LookIn")
        end=raw.index(b"0010:CALL ScriptLibraryR.SaveState")
        update=raw[at:end]
        take=pair(("PUSH",18,4))
        drop=pair(("POP",18))
        def inject(extra=take+drop,n=2,m=5,gap=update):
            return io.BytesIO(raw[:at]+(push+entry)*n+update+extra+gap+(push+entry)*m+raw[end:])
        event,frames,external=start_events.parse_host_frames(inject(),interleaved=True)
        self.assertEqual(event["host_reference_pairs"],[(3,18)])
        self.assertEqual([frame for frame,_ in external],[2,2,4,4,4,4,4])
        self.assertEqual(frames[1],stack_for("ci"))
        for kwargs in ({},{"paired":True},{"standalone":True},{"interleaved":True,"paired":True},
                       {"interleaved":True,"standalone":True}):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(),**kwargs)
        for kwargs in (dict(n=3,m=4),dict(n=1,m=6),dict(m=4),dict(m=6),dict(gap=b""),
                       dict(extra=take+pair(("POP",17))),dict(extra=(take+drop)*2),dict(extra=drop)):
            with self.assertRaises(ValueError):
                start_events.parse_host_frames(inject(**kwargs),interleaved=True)

    def test_every_argument_type_and_result_matters(self):
        for profile in probe.PROFILES:
            stack = stack_for(profile)
            for bad in [stack[:-1], stack + [stack[0]], stack[::-1]]:
                with self.assertRaises(ValueError):
                    probe.observations(profile, bad)
            for index in (0, 1, 5, 6, 8, 9, 17, 18, -1, -2, -3):
                row = stack[index]
                bad = stack.copy()
                bad[index] = (*row[:-1], row[-1] ^ 1)
                with self.assertRaises(ValueError, msg=str(index)):
                    probe.observations(profile, bad)
            bad = stack.copy()
            bad[-1] = ("PUSH", 1, 2)
            with self.assertRaises(ValueError):
                probe.observations(profile, bad)
