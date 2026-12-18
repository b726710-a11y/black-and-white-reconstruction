"""Independent CI focus controls for four residents on the same initial cells."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_resident_probe import program as create

TARGETS=((),(664.75,74.25,765.25),(648.75,85.,746.5))
DELAYS=(0,38,39,40,40,40)
CASES={349+3*block+i:point for block in range(len(DELAYS)) for i,point in enumerate(TARGETS)}


CASES.update({362:(645.125,81.,758.75),363:(667.125,81.,754.625),
              365:(639.375,44.,784.625),366:(709.25,32.,728.125)})


def program(number):
    return create(number,focus=CASES[number],delay=DELAYS[(number-349)//3])


# At an 80,000-cell minimum radius the sum of quantization errors
# on the two vectors is at most 2*sqrt(2)/80000 radians plus rounding.
MAX_TARGET_ERROR=0.00005
MAX_EFFECT_ERROR=0.01


def angle_errors(measured,requested,bases=(355,358)):
    import math
    from tools.start_events import require
    errors=[]
    for base in bases:
        for test in (base+1,base+2):
            require(measured[base].keys()==measured[test].keys()==requested[test].keys()
                    and len(measured[test])==4,"missing or unpaired subject")
            for key,origin in measured[base].items():
                error=abs(math.remainder(measured[test][key]-origin-requested[test][key],math.tau))
                require(math.isfinite(error),"invalid angle")
                errors.append(error)
    return errors


def check_effect(measured,requested,bases=(355,358)):
    from tools.start_events import require
    errors=angle_errors(measured,requested,bases)
    require(max(errors)<=MAX_EFFECT_ERROR,"unmatched saved heading effect")
    return errors


def verify(engine,level,camera,terrain,observed,*,target_only=False,continuous=False):
    import struct
    import math
    import json
    import tempfile
    import subprocess
    from tools.bookmark_probe import checked_slot
    from tools.ci_resident_probe import verify as controls,bits
    from tools.start_events import require
    def number(word):
        return struct.unpack("<f",struct.pack("<I",word))[0]
    measured,requested,destinations={},{},{}
    changed=[]
    def compare(key,state,info):
        rows=sorted(info["moving_residents"])
        headings=dict(info["resident_headings"])
        points={sid:(x,z,last) for sid,x,z,last in info["resident_destinations"]}
        turn=2+DELAYS[(key-349)//3]
        require(len(rows)==len(points)==len(headings)==4 and all(r[1]==36 for r in rows),"different resident set")
        measured[key]={r[0]:number(headings[r[0]]) for r in rows}
        destinations[key]={}
        for sid,_,x,z,*_,elapsed in rows:
            tx,tz,same=points[sid]
            if not elapsed:
                require(same is None and math.hypot(tx-x,tz-z)>=80000,"short or inconsistent initial destination")
                destinations[key][sid]=math.atan2(tz-z,tx-x)
            elif not same:
                changed.append(key)
        actual=state.get("island_focus",[])
        if CASES[key]:
            expected=[[turn,i+1,*map(bits,CASES[key])] for i in range(4)]
            require([cmd[:-1] for cmd in actual]==expected,"different focus commands")
            requested[key]={row[0]:number(cmd[-1]) for row,cmd in zip(rows,actual,strict=True)}
        else:
            require(not actual,"unexpected command in control")
    result=controls(engine,level,camera,terrain,observed,cases=CASES,source=program,check_focus=compare)
    require(changed==[352],"unexpected difference between velocity and previous step")
    bases=(355,358,361,364)
    targets=angle_errors(destinations,requested,bases)
    require(max(targets)<=MAX_TARGET_ERROR,"unmatched destination effect")
    errors=angle_errors(measured,requested,bases)
    result.update(paired_angles=len(targets),max_target_error_rad=round(max(targets),8),
                  target_limit_rad=MAX_TARGET_ERROR,velocity_changed=changed,
                  heading_outside=sum(v>MAX_EFFECT_ERROR for v in errors),
                  max_effect_error_rad=round(max(errors),8),limit_rad=MAX_EFFECT_ERROR,
                  absolute_heading_verified=False)
    if target_only:
        return result
    if continuous:
        check_effect(measured,requested,bases)
        return result
    # Feed only the no-command control and the public input coordinates
    # to the engine. The target slot is used solely for comparison.
    projected={}
    for base in bases:
        folder=observed/f"sync{base}"/"ci"
        control=checked_slot(folder,"first","ci",player="_T_e_s_t")
        projected[base]=measured[base]
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"control.sav"
            path.write_bytes(control)
            for test in (base+1,base+2):
                x,_,z=CASES[test]
                output=subprocess.run([engine,"project-focus","ci",level,path,str(bits(x)),str(bits(z))],
                                      timeout=8,capture_output=True)
                require(not output.returncode,output.stderr[:200])
                prediction=json.loads(output.stdout)
                require(prediction["requires_control"] and not prediction["world_loaded"] and
                        not prediction["executed"],"missing conditional scope")
                expected=sorted([sid,bits(yaw)] for sid,yaw in measured[test].items())
                require(prediction["projected_headings"]==expected,f"different direction word {test}")
                projected[test]={sid:number(v) for sid,v in prediction["projected_headings"]}
            require(control==path.read_bytes(),"control save changed")
    result.update(exact_controlled_headings=sum(len(projected[n]) for n in projected if CASES[n]),
                  held_out_pairs=len(projected[365])+len(projected[366]),
                  unconditioned_heading_verified=False)
    return result


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--continuous",action="store_true",help="Enforce the original continuous angle test")
    mode.add_argument("--target-only",action="store_true",help="Report heading differences without accepting headings")
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
