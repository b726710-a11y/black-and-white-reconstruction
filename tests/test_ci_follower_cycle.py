"""Small synthetic checks for the second CI follower pass."""
from copy import deepcopy
from unittest import TestCase
from tools.ci_follower_cycle_probe import repeated_wait,compare
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits


class FollowerCycleTest(TestCase):
    def test_only_the_cycle_counter_changes_the_generated_program(self):
        a,n=repeated_wait(1)
        b,m=repeated_wait(2)
        self.assertEqual((n,m),(426,426))
        self.assertEqual(sum(u!=v for u,v in zip(a,b,strict=True)),2)
        for invalid in (False,True,0,3,"2"):
            with self.assertRaises(ValueError):
                repeated_wait(invalid)

    def test_the_back_edge_and_third_wake_have_different_update_numbers(self):
        player=[("POP",1),("PUSH",1,6),("POP",1),("PUSH",0,6),("POP",1)]+[("POP",i) for i in range(14)]
        empty=[("POP",0),("PUSH",0,6)]
        relative=[("POP",3),("PUSH",1,6),("POP",3),("PUSH",0,6)]
        before={14:[("POP",0)]*11+player,15:empty,16:relative,43:[("POP",3)]}
        for cycles,executed,last in ((1,607,18),(2,678,22)):
            frames=dict(before)
            if cycles==2:
                frames.update({18:player,19:empty,20:relative})
            frames[last]=player[:2]
            self.assertEqual(compare(before,frames,cycles,executed),last)
            with self.assertRaises(ValueError):
                compare(before,frames,cycles,executed+1)
            for t in (18,last,43):
                shifted=dict(frames)
                shifted[t-1]=shifted.pop(t)
                with self.assertRaises(ValueError):
                    compare(before,shifted,cycles,executed)

    def test_repeated_observer_reuses_primary_companion_and_its_marker(self):
        held=dict(handle=3,update=14,task=5,wake_verified=False)
        calls=[]
        stacks=[]
        state=dict(sys_attempts=calls,sys_stacks=stacks,sys_references=[],parked_recipient=held,
                   relative_handle=3,assigned_handle=1)
        def emit(t,pc,service,args,reply):
            calls.append([t,6,9,pc,service])
            stacks.append(["returned",deepcopy(args),deepcopy(reply)])
        p=[[3,bits(x)] for x in (2.,8.,3.)]
        q=[[3,bits(x)] for x in (2.,11.,3.)]
        flag=[[6,0]]
        for turn in (14,18):
            emit(turn,22,249,[[4,1]],[[6,1]])
            emit(turn,25,163,[[4,1]],flag)
            emit(turn,27,20,flag+[[4,1]],flag+p)
            emit(turn,29,20,flag+p+[[4,2]],flag+p+q)
            emit(turn,30,22,flag+p+q,flag+[[2,0]])
            if turn==14:
                emit(15,35,249,[[4,0]],flag)
                emit(16,54,249,[[4,3]],[[6,1]])
                emit(16,57,163,[[4,3]],flag)
        events=stack_events(state)
        self.assertEqual(events[14],events[18])
        self.assertEqual(len(events[18]),19)
        for i in range(-5,0):
            for field in (1,2):
                bad=deepcopy(state)
                bad["sys_stacks"][i][field][-1][1]^=1
                with self.assertRaises(ValueError):
                    stack_events(bad)
            for field in (0,1,2,3):
                bad=deepcopy(state)
                bad["sys_attempts"][i][field]+=1
                with self.assertRaises(ValueError):
                    stack_events(bad)
