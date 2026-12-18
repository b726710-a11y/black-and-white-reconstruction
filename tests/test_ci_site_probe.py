"""Synthetic stack tests for the CI site observer, independent of any capture."""
from copy import deepcopy
from unittest import TestCase

from tools.ci_opening_workers_probe import program
from tools.ci_prefix_probe import stack_events
from tools.ci_site_action_probe import distance_bits
from tools.property_probe import bits


class SiteProbeTest(TestCase):
    def test_self_and_idle_sources_have_only_the_expected_extra_instructions(self):
        def generate(number):
            return program(link="second",home=581,worker=588,observer=number)
        first,n=generate(640)
        second,m=generate(641)
        self.assertEqual((m-n,len(second)-len(first)),(5,100))
        with self.assertRaises(ValueError):
            generate(639)

    def test_both_coordinate_sources_and_the_binary32_distance_are_checked(self):
        coordinates=[("PUSH",bits(x),3) for x in (3.,-17.,4.,0.,55.,0.)]
        result=bits(8192./1638.)
        seq=[("POP",5),*coordinates[:3],("POP",11),*coordinates[3:],
             *(("POP",x[1]) for x in reversed(coordinates)),("PUSH",result,2)]
        self.assertEqual(distance_bits(seq),result)
        for i in range(len(seq)):
            bad=seq.copy()
            bad[i]=(bad[i][0],bad[i][1]+1,*bad[i][2:])
            with self.assertRaises(ValueError):
                distance_bits(bad)

    def test_pending_foundation_consumes_only_the_final_reference(self):
        coords=[[6,1],[3,bits(4.)],[3,0],[3,bits(3.)]]
        stack=coords+[[4,15]]
        state=dict(dispatch_update=17,placement105_names=[[7],[8],[9]],
                   placement105_release_request=9,created_abodes=[dict(id=15,subtype=42,health=.3)],
                   stop=dict(reason="watch_foundation_required",script=2,pc=9,operand=20),
                   sys_attempts=[[17,14,2,2,485],[17,14,2,7,20],[17,14,2,9,20]],
                   sys_stacks=[["returned",[[4,15]],[[4,0]]],["returned",[[6,1],[4,8]],coords],
                               ["stopped",stack,[]]],sys_references=[],stack=stack)
        batch=stack_events(state,pending_call=True)[17]
        self.assertEqual(batch[-2:],[("PUSH",bits(3.),3),("POP",15)])
        for key in ("pc","reason","operand"):
            changed=deepcopy(state)
            changed["stop"][key]=None
            with self.assertRaises(ValueError):
                stack_events(changed,pending_call=True)
        for i in range(len(stack)):
            changed=deepcopy(state)
            other=deepcopy(stack)
            other[i][1]+=1
            changed["stack"]=changed["sys_stacks"][-1][1]=other
            with self.assertRaises(ValueError):
                stack_events(changed,pending_call=True)

    def test_busy_result_is_bound_to_the_immediately_preceding_order(self):
        order=dict(actor=7,action=248,target=15,started=17,completed=False)
        state=dict(dispatch_update=17,placement105_names=[[7],[8],[9]],ci_site_actions=[order],
                   placement105_release_request=9,created_abodes=[dict(id=15,subtype=42,health=.3)],
                   sys_attempts=[[17,13,2,2,485],[17,13,2,8,72],[17,13,2,10,61]],
                   sys_stacks=[["returned",[[4,15]],[[4,0]]],
                               ["returned",[[4,7],[1,248],[4,15],[4,0]],[]],
                               ["returned",[[4,7]],[[6,0]]]],sys_references=[])
        self.assertEqual(stack_events(state)[17][-2:],[("POP",7),("PUSH",0,6)])
        for key,value in dict(actor=8,action=75,target=7,started=18,completed=True).items():
            changed=deepcopy(state)
            changed["ci_site_actions"][0][key]=value
            with self.assertRaises(ValueError):
                stack_events(changed)
