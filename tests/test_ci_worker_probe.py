"""Synthetic differential trace checks for the two CI worker controls."""
from copy import deepcopy
from unittest import TestCase
from tools.ci_opening_workers_probe import program
from tools.ci_named_site_probe import compare_samples
from tools.ci_opening_probe import f32
from tools.ci_worker_watch_probe import compare_timers,named_timer
from tools.property_probe import bits


class WorkerProbeTest(TestCase):
    def test_control_contexts_remain_separate(self):
        def source(worker,observer):
            return program(link="second",home=581,worker=worker,observer=observer)
        self.assertEqual(source(588,642)[1]-source(587,643)[1],2)
        self.assertEqual(source(588,646)[1]-source(588,647)[1],4)
        self.assertEqual(named_timer(True)[1]-named_timer(False)[1],3)
        for args in ((587,642),(588,643),(587,646),(587,647),(588,645)):
            with self.assertRaises(ValueError):
                source(*args)
        with self.assertRaises(ValueError):
            named_timer(1)

    def test_timer_value_uses_the_measured_binary32_word(self):
        xyz=[("PUSH",bits(x),3) for x in (4.,2.,9.,4.,5.,9.)]
        initial={11:[("POP",2)]}
        frames={
            11:[("POP",0),("PUSH",4,4),("POP",4),("POP",0),("PUSH",5,4),("POP",5)],
            12:[("POP",3),("PUSH",0,6),("POP",5),("PUSH",0,2),
                ("POP",3),("PUSH",1,6),("POP",4),("PUSH",0,2),
                ("POP",3),*xyz[:3],("POP",2),*xyz[3:],*(("POP",x[1]) for x in reversed(xyz)),
                ("PUSH",0,2),("POP",bits(20.)),("POP",4),("POP",4),("PUSH",bits(20.),2),
                ("POP",5),("PUSH",0,2)],
            13:[("POP",4),("PUSH",bits(19.9)+1,2),("POP",5),("PUSH",0,2),
                ("POP",2),("POP",4),("POP",5)]}
        compare_timers(initial,frames,True)
        for tick,index,value in ((13,1,("PUSH",bits(19.9),2)),(13,2,("POP",4)),
                                 (12,5,("PUSH",0,6)),(12,13,("PUSH",0,3)),(11,4,("PUSH",4,4))):
            bad=deepcopy(frames)
            bad[tick][index]=value
            with self.assertRaises(ValueError):
                compare_timers(initial,bad,True)

    def test_only_the_requested_worker_changes_state_at_the_measured_age(self):
        for flag,size in ((False,1492),(True,1897)):
            self.assertEqual(named_timer(True,request=flag)[1],size)
        for setting,request in ((False,True),(False,False),(True,0),(True,"1")):
            with self.assertRaises(ValueError):
                named_timer(setting,request=request)
        coords=[("PUSH",bits(x),3) for x in (3.,-17.,4.,0.,55.,0.)]
        position=[("POP",3),*coords[:3],("POP",8),*coords[3:],
                  *(("POP",x[1]) for x in reversed(coords)),("PUSH",bits(8192./1638.),2)]
        for requested in (False,True):
            frames={}
            for age in range(64 if requested else 41):
                if 40<age<51:
                    continue
                elapsed=bits((20000-100*age)*f32(.001))
                prefix=([("POP",0)]*(71 if requested else 67)) if age==0 else []
                if age==8:
                    prefix=[("POP",0)]
                frames[age+12]=prefix+[
                    ("POP",3),("PUSH",int(not requested or age>=57),6),
                    ("POP",8),("POP",1),("PUSH",bits(.3),2),("POP",3),("PUSH",0,6),
                    ("POP",8),("PUSH",0,4),("POP",0),("PUSH",0,6),("POP",8),("PUSH",0,6),
                    ("POP",4),("PUSH",elapsed,2),("POP",5),("PUSH",0,2),*position]
            frames[max(frames)].extend(("POP",x) for x in (2,4,5,6,7,8))
            self.assertEqual(compare_samples(frames,requested,position),57 if requested else 0)
            for t,index in [(13,k) for k in range(32)]+[(20,0),(max(frames),-1)]:
                bad=frames.copy()
                bad[t]=bad[t].copy()
                prior=bad[t][index]
                bad[t][index]=(prior[0],prior[1]^1,*prior[2:])
                with self.assertRaises(ValueError):
                    compare_samples(bad,requested,position)
            if requested:
                for t in (68,69):
                    prior=frames[t][1]
                    frames[t][1]=("PUSH",prior[1]^1,6)
                    with self.assertRaises(ValueError):
                        compare_samples(frames,True,position)
                    frames[t][1]=prior
                frames[60]=frames[63]
                with self.assertRaises(ValueError):
                    compare_samples(frames,True,position)
