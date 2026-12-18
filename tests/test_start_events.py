"""Synthetic compatibility-plugin traces. No original script names or saves."""
import io
import unittest

from tools import start_events


def sequence(profile="ci", name="TestEntry", number=4, turns=3, *, closed=False, resume=False):
    key = "12340000"
    directory = "CreatureIsles" if profile == "ci" else "Quests"

    def pair(method, suffix="", result=0):
        return (f"0010:CALL ScriptLibraryR.{method}({key}{suffix}) ret=00abcdef\n"
                f"0010:RET  ScriptLibraryR.{method}() retval={result:08x} ret=00abcdef\n")

    boot = (pair("Reboot")*2 + pair("LoadBinary", f',12340004 ".\\Scripts\\{directory}\\Challenge.chl"')
            + pair("AutoStart"))
    slot = r',11111111 ".\Profiles\Lab\Saved Games\20\Script_20.sav'
    entry = (boot + pair("Reboot") + pair("RestoreState",slot+'"') if resume else
             pair("StartScript", f',12340008 "{name}",0000007f', number))
    return (pair("Initialise") + boot + entry + turns*pair("LookIn", ",0000007f")
            + pair("SaveState",slot+'.tmp"') + (boot+"Wine exit 0\n" if closed else "")).encode()


class StartEvents(unittest.TestCase):
    def test_ci_opening_requires_independent_values_after_identification(self):
        from tools.ci_opening_probe import advance,recover,result,advances
        x=126
        values=[]
        for _ in range(6):
            x=advance(x)
            values.append(result(x,0,65534))
        self.assertEqual(recover(values),126)
        self.assertEqual(advances(126,x),6)
        for bad in (values[:-1],values[:4]+[values[4]^1]+values[5:],values[:5]+[False]):
            with self.assertRaises(ValueError):
                recover(bad)

    def test_reference_release_after_final_yield_is_only_for_completed_tasks(self):
        from tools.ci_prefix_probe import stack_events
        state=dict(sys_attempts=[[4,1,1,10,25]],sys_references=[[1,5,7,0]],
                   sys_stacks=[["returned",[[2,0],[2,0]],[[2,0]]]],stop=None,completed=True,yields=4)
        with self.assertRaises(ValueError):
            stack_events(state)
        self.assertEqual(stack_events(state,release_after_yield=True)[5],[("POP",7)])
        for bad in (dict(state,completed=False),dict(state,yields=5),
                    dict(state,sys_references=[[1,5,0,8]]),dict(state,sys_references=[[1,6,7,0]])):
            with self.assertRaises(ValueError):
                stack_events(bad,release_after_yield=True)

    def test_ci_heading_effect_requires_matched_ids_and_fixed_tolerance(self):
        from tools.ci_focus_probe import check_effect
        import math
        base={i:math.tau-.1 for i in range(4)}
        measured={i:base.copy() for i in (355,358)}
        requests={i:{key:.2 for key in base} for i in (356,357,359,360)}
        measured.update({i:{key:.1 for key in base} for i in requests})
        self.assertEqual(len(check_effect(measured,requests)),16)
        measured[359][1]+=.011
        with self.assertRaises(ValueError):
            check_effect(measured,requests)
        del measured[359][1]
        with self.assertRaises(ValueError):
            check_effect(measured,requests)

    def test_ci_shoreline_change_rejects_unrelated_or_incomplete_deltas(self):
        from tools.ci_shore_probe import positions
        before=[[i,10,2*i] for i in range(11)]
        after=[[x,8 if x in (3,4,5) else y,z] for x,y,z in before]
        old=dict(placement_positions=before,steps=17)
        new=dict(placement_positions=after,steps=17)
        self.assertEqual(positions(old,new),[3,4,5])
        for bad in (old,dict(new,steps=18),dict(new,extra=0),
                    dict(new,placement_positions=after[:-1]),
                    dict(new,placement_positions=after[:3]+[[0,8,6]]+after[4:]),
                    dict(new,placement_positions=after[:5]+before[5:])):
            with self.assertRaises(ValueError):
                positions(old,bad)

    def test_ci_diagnostic_identifies_the_first_divergent_word(self):
        from tools.ci_prefix_probe import StackDifference
        prefix=[("POP",5),("PUSH",1,6)]
        for observed,native in (([("POP",7)],[("POP",9)]),([("POP",7)],[]),([],[("PUSH",9,4)])):
            error=StackDifference(4,prefix+observed,prefix+native)
            self.assertEqual(error.details,dict(update=4,operation=3,
                observed=observed[0] if observed else None,native=native[0] if native else None,
                observed_count=len(prefix+observed),native_count=len(prefix+native)))

    def test_conditional_ci_comparison_cannot_promote_a_calibrated_draw(self):
        from tools.ci_prefix_probe import compare_calibrated,stack_events
        vector=[[3,x] for x in (4,5,6)]
        stack=["returned",[[2,0],[2,0]],[[2,0]]]
        state=dict(dispatch_update=2,draw_rows_used=1,instructions=16,
                   random_draws=[[2,0,0,0],[2,0,0,0]],
                   stop=dict(op=24,reason="unresolved_call",script=3,pc=3,operand=4),
                   sys_attempts=[[2,7,3,pc,service] for pc,service in enumerate((25,25,130))],
                   sys_stacks=[stack,stack,["returned",vector*2+[[2,7],[2,8]],vector]],
                   sys_references=[])
        baseline=dict(partial_update=2,stack_operations=0,matching_pending_operands=2,
                      draw_result_verified=False)
        frame=stack_events(state)[2]+[("POP",3)]
        held=[[4,7],*vector,[2,0]]
        pending30=dict(state,stop=dict(op=5,reason="transfer_service",operand=30,script=3,pc=9),
                       stack=held,placement105_property32=[[7,0x3f800000]],
                       sys_attempts=state["sys_attempts"]+[[2,7,3,7,20],[2,7,3,9,30]],
                       sys_stacks=state["sys_stacks"]+[
                           ["returned",[[4,7],[4,2]],held[:-1]],["stopped",held,[]]])
        exact=frame[:-1]+[("POP",2)]+[("PUSH",v,3) for _,v in vector]
        matching={2:exact+[("POP",v) for _,v in reversed(held)]+[frame[-1]]}
        measured30=compare_calibrated(pending30,matching,baseline)
        self.assertEqual(measured30["stack_operations_including_calibration"],len(exact))
        self.assertEqual(measured30["matching_pending_operands"],5)
        for bad in (dict(pending30,placement105_property32=[]),
                    dict(pending30,stop=dict(pending30["stop"],reason="unbound_sys")),
                    dict(pending30,sys_attempts=pending30["sys_attempts"][:-1]+[[2,8,3,9,30]])):
            with self.assertRaises(ValueError):
                compare_calibrated(bad,matching,baseline)
        edge=(2,"unresolved_call",3,3,24,4)
        report=compare_calibrated(state,{2:frame},baseline,boundary=edge)
        self.assertFalse(report["world_random_state_verified"])
        self.assertFalse(baseline["draw_result_verified"])
        self.assertEqual(report["stack_operations_including_calibration"],17)
        for rows in (frame[:-1],frame[:2]+[("PUSH",1,2)]+frame[3:],frame[1:]):
            with self.assertRaises(ValueError):
                compare_calibrated(state,{2:rows},baseline,boundary=edge)
        for item in (dict(state,draw_rows_used=2),dict(state,random_draws=[]),
                     dict(state,stop=None),dict(state,sys_references=[[4,2,1,0]])):
            with self.assertRaises(ValueError):
                compare_calibrated(item,{2:frame},baseline,boundary=edge)
        with self.assertRaises(ValueError):
            compare_calibrated(state,{2:frame},baseline)
        for index,bad in enumerate((3,"budget_exhausted",999,999,21,0)):
            other=edge[:index]+(bad,)+edge[index+1:]
            with self.assertRaises(ValueError):
                compare_calibrated(state,{2:frame},baseline,boundary=other)
        clock=dict(state,stack=[],sys_attempts=state["sys_attempts"]+[[2,7,3,4,126]],
                   sys_stacks=state["sys_stacks"]+[["stopped",[],[]]],
                   stop=dict(op=5,reason="widescreen_clock_required",operand=126,script=3,pc=4))
        for value in (0,1):
            measured=compare_calibrated(clock,{2:frame[:-1]+[("PUSH",value,6)]},baseline)
            self.assertEqual(measured["stack_operations_including_calibration"],17)
        for word in (("POP",99),("PUSH",1,2),("PUSH",2,6),("PUSH",True,6)):
            with self.assertRaises(ValueError):
                compare_calibrated(clock,{2:frame[:-1]+[word]},baseline)
        follower=dict(state,stack=[[4,3]],assigned_handle=3,relative_handle=9,
                      parked_recipient=dict(update=2,task=5,handle=9,wake_verified=False),
                      sys_attempts=state["sys_attempts"]+[[2,7,3,7,249],[2,7,3,8,163]],
                      sys_stacks=state["sys_stacks"]+[
                          ["returned",[[4,3]],[[6,1]]],["stopped",[[4,3]],[]]],
                      stop=dict(op=5,reason="follower_query_unverified",operand=163,script=3,pc=8))
        observed=frame+[("PUSH",1,6),("POP",3)]
        for result in (0,1):
            report=compare_calibrated(follower,{2:observed+[("PUSH",result,6)]},baseline)
            self.assertEqual(report["matching_pending_operands"],1)
            self.assertEqual(report["stack_operations_including_calibration"],19)
        for change in (dict(task=7),dict(update=1),dict(handle=3),dict(wake_verified=True)):
            other=dict(follower,parked_recipient=dict(follower["parked_recipient"],**change))
            with self.assertRaises(ValueError):
                compare_calibrated(other,{2:observed+[("PUSH",0,6)]},baseline)
        for reply in (("PUSH",0,2),("PUSH",2,6),("POP",1)):
            with self.assertRaises(ValueError):
                compare_calibrated(follower,{2:observed+[reply]},baseline)
        args=[[4,8],[1,123]]
        stop=dict(op=5,reason="unbound_sys",operand=336,script=3,pc=9)
        pending=dict(state,stop=stop,stack=args,sys_attempts=state["sys_attempts"]+[[2,7,3,9,336]],
                     sys_stacks=state["sys_stacks"]+[["stopped",args,[]]])
        original={2:frame[:-1]+[("POP",123),("POP",8),frame[-1]]}
        report=compare_calibrated(pending,original,baseline)
        self.assertEqual(report["matching_pending_operands"],2)
        self.assertEqual(report["stack_operations_including_calibration"],17)
        for item in (dict(pending,stack=[]),dict(pending,stop=dict(stop,pc=4)),
                     dict(pending,stop=dict(stop,operand=24)),dict(pending,sys_references=[[4,2,1,0]])):
            with self.assertRaises(ValueError):
                compare_calibrated(item,original,baseline)
        with self.assertRaises(ValueError):
            compare_calibrated(pending,{2:frame[:-1]+[("POP",8),("POP",123),frame[-1]]},baseline)
        position=[[4,8],[3,12],[3,0],[3,21]]
        pending=dict(state,stop=dict(stop,operand=21),stack=position,
                     sys_attempts=state["sys_attempts"]+[[2,7,3,9,21]],
                     sys_stacks=state["sys_stacks"]+[["stopped",position,[]]])
        original={2:frame[:-1]+[("POP",21),("POP",0),("POP",12),("POP",8),frame[-1]]}
        report=compare_calibrated(pending,original,baseline)
        self.assertEqual(report["matching_pending_operands"],4)
        self.assertEqual(report["stack_operations_including_calibration"],17)
        focus=dict(pending,stop=dict(stop,operand=31),sys_attempts=state["sys_attempts"]+[[2,7,3,9,31]])
        self.assertEqual(compare_calibrated(focus,original,baseline)["matching_pending_operands"],4)
        with self.assertRaises(ValueError):
            compare_calibrated(dict(focus,stack=[]),original,baseline)
        destination=[[2,0],[7,0x40800000]]
        inputs=[[4,7],[2,0],[3,12],[3,0],[3,21],[1,1],[6,1]]
        held=destination+inputs
        waiting=dict(state,stop=dict(stop,operand=66),dispatch_update=3,stack=held,
                     sys_attempts=state["sys_attempts"]+[[3,7,3,9,66]],
                     sys_stacks=state["sys_stacks"]+[["stopped",held,[]]])
        next_turn=[("POP",x) for kind,x in reversed(inputs)]+[("PUSH",3,4)]
        measured={2:frame[:-1],3:next_turn}
        report=compare_calibrated(waiting,measured,baseline)
        self.assertEqual(report["matching_pending_operands"],7)
        self.assertEqual(report["stack_operations_including_calibration"],17)
        self.assertEqual(report["complete_updates"],2)
        with self.assertRaises(ValueError):
            compare_calibrated(waiting,{2:frame,3:next_turn},baseline)
        destination[1][1]=0x3fc00000
        with self.assertRaises(ValueError):
            compare_calibrated(waiting,measured,baseline)
        position[1][0]=2
        with self.assertRaises(ValueError):
            compare_calibrated(pending,original,baseline)

    def test_long_query_trace_keeps_a_bounded_batch_and_requires_complete_frames(self):
        insert=(b"0010:CALL ScriptLibraryR.PUSH(00000001,00000006) ret=00abcdef\n"
                b"0010:RET  ScriptLibraryR.PUSH() retval=00000000 ret=00abcdef\n")
        before=b"0010:RET  ScriptLibraryR.LookIn"
        def read(n,limit=146,batch=80):
            raw=sequence("bw120",number=0,turns=n,closed=True).replace(before,insert+before)
            return start_events.parse_frames(io.BytesIO(raw),"bw120",frame_limit=limit,batch_limit=batch)
        event,frames=read(146)
        self.assertEqual(event["updates"],146)
        self.assertEqual(frames[146],[("PUSH",1,6)])
        for args in ((65,64),(147,146),(1,147),(1,146,256),(1,True)):
            with self.assertRaises(ValueError):
                read(*args)

    def test_native_prefix_counts_words_and_rejects_mismatches_before_draw(self):
        from tools.ci_prefix_probe import compare
        bounds=[[2,0],[2,0x3f800000]]
        state=dict(dispatch_update=2,stack=bounds,
                   sys_attempts=[[1,1,1,2,139],[2,1,1,5,25]],
                   sys_stacks=[["returned",[[2,0]],[[4,1]]],["stopped",bounds,[]]],
                   sys_references=[[1,1,0,1]],
                   stop=dict(reason="random_state_required",script=1,pc=5,operand=25))
        observed={1:[("POP",0),("PUSH",1,4),("POP",1)],
                  2:[("POP",0x3f800000),("POP",0),("PUSH",0,2)]}
        result=compare(state,observed)
        self.assertEqual(result["stack_operations"],3)
        self.assertFalse(result["draw_result_verified"])
        self.assertFalse(result["original_exit_verified"])
        for bad in (dict(state,sys_references=[]),dict(state,stack=[]),
                    dict(state,sys_stacks=state["sys_stacks"][:1]),
                    dict(state,stop=dict(state["stop"],pc=6))):
            with self.assertRaises(ValueError):
                compare(bad,observed)
        for bad in ([("POP",1),("PUSH",1,4),("POP",1)],
                    [("POP",0),("PUSH",1,2),("POP",1)],observed[1][:-1]):
            with self.assertRaises(ValueError):
                compare(state,{1:bad,2:observed[2]})

    def test_named_prefix_requires_complete_pairs_and_cannot_attest_an_exit(self):
        insert=(b"0010:CALL ScriptLibraryR.PUSH(00000001,00000006) ret=00abcdef\n"
                b"0010:RET  ScriptLibraryR.PUSH() retval=00000000 ret=00abcdef\n")
        before=b"0010:RET  ScriptLibraryR.LookIn"
        for profile in ("bw120","ci"):
            raw=sequence(profile,turns=1).split(b"0010:CALL ScriptLibraryR.SaveState")[0]
            raw=raw.replace(before,insert+before)
            def read(data,count=1):
                return start_events.parse_startup_prefix(io.BytesIO(data),profile,count)
            event,frames=read(raw+b"Wine exit 7\n")
            self.assertEqual(event,dict(entry="TestEntry",task=4,updates=1,prefix_only=True))
            self.assertEqual(frames,{1:[("PUSH",1,6)]})
            with self.assertRaises(ValueError):
                start_events.parse_frames(io.BytesIO(raw),profile)
            for bad in (raw.split(before)[0],raw.replace(b"0010:RET  ScriptLibraryR.PUSH",b"0011:RET  ScriptLibraryR.PUSH"),
                        raw.replace(b"retval=00000004",b"retval=00000000"),b"wine: Unhandled error\n"+raw):
                with self.assertRaises(ValueError):
                    read(bad)
            for count in (True,0,2,65):
                with self.assertRaises(ValueError):
                    read(raw,count)

    def trace(self, raw, profile="ci"):
        return start_events.parse(io.BytesIO(raw), profile)

    def test_explicit_and_saved_clock_are_separate(self):
        for profile in ("bw120", "ci"):
            value = self.trace(sequence(profile), profile)
            self.assertEqual(value["entry"], "TestEntry")
            self.assertEqual(value["task"], 4)
            self.assertEqual(value["updates_before_start"], 0)
            self.assertEqual(value["save_updates"], [3])
            self.assertFalse(value["resumed"])

    def test_ambiguity_failure_and_incomplete_pairs(self):
        full = sequence()
        for bad in [full.replace(b"12340008", b"no pointer"), full.replace(b"00000004", b"00000000"),
                    full.replace(b"0010:RET  ScriptLibraryR.StartScript",b"0020:RET  ScriptLibraryR.StartScript"),
                    full.replace(b"12340000,",b"12000000,"), sequence("bw120"), sequence(name="../test"),
                    full.replace(b"AutoStart", b"Reboot"), full[:full.index(b"0010:RET  ScriptLibraryR.Start")],
                    full.replace(b"LookIn",b"RestoreState"), full+full,
                    b"X"*8193+b"\n"+full, b"wine: Unhandled exception\n"+full]:
            with self.subTest(bad=bad[:40]), self.assertRaises(ValueError):
                self.trace(bad)

    def test_confirm_requires_both_identifiers(self):
        state = {"tasks":[{"id":4,"script":19}],"ticks":3,"profile":"ci","executed":False,
                 "program_prefix_matched":True}
        event = self.trace(sequence())
        self.assertTrue(start_events.confirm(event, 19, state)["task_matches"])
        for wrong in [dict(state, profile="bw120"),dict(state, tasks=[{"id":2,"script":19}]),
                      dict(state, ticks=4),dict(state, program_prefix_matched=False),dict(state, executed=True)]:
            with self.assertRaises(ValueError):
                start_events.confirm(event, 19, wrong)
        with self.assertRaises(ValueError):
            start_events.confirm(event, 18, state)

    def test_restart_checks_exit_slot_and_retained_task(self):
        for profile in ("bw120", "ci"):
            initial = self.trace(sequence(profile,closed=True),profile)
            raw = sequence(profile,closed=True,resume=True,turns=5)
            later = start_events.parse(io.BytesIO(raw),profile,resume=True)
            before = {"tasks":[{"id":4,"script":19}], "ticks":3, "profile":profile,
                      "executed":False,"program_prefix_matched":True,"instructions":100}
            after = dict(before,ticks=8,instructions=130)
            self.assertEqual(start_events.resume_check(later,initial,before,after)["updates_to_save"], 5)
            for wrong in [dict(after,tasks=[]), dict(after,ticks=9), dict(after,instructions=100),
                          dict(after,tasks=[{"id":4,"script":20}])]:
                with self.assertRaises(ValueError):
                    start_events.resume_check(later,initial,before,wrong)
            for bad in [raw.replace(b'Script_20.sav"',b'Script_20.sav.copy"'),
                        raw.replace(b"RestoreState() retval=00000000",b"RestoreState() retval=00000001"),
                        raw.replace(b"SaveState() retval=00000000",b"SaveState() retval=ffffffff"),
                        raw.replace(b"LoadBinary() retval=00000000",b"LoadBinary() retval=ffffffff"),
                        raw.replace(b"AutoStart() retval=00000000",b"AutoStart() retval=00000001"),
                        raw.replace(b"Script_20.sav.tmp",b"Script_19.sav.tmp"),
                        raw.replace(b"Wine exit 0",b"Wine exit 7")]:
                with self.assertRaises(ValueError):
                    start_events.parse(io.BytesIO(bad),profile,resume=True)
