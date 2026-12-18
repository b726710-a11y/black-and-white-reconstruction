"""CI subtype 16 alignment on a shared handle, with two closed-world records."""
from pathlib import Path
import sys,struct
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from sdk.markers import words
from tools.ci_calls_probe import program as calls
from tools.ci_settings_probe import SETTINGS
from tools.property_probe import bits
from tools.start_events import require


def source(variant,*,measure=None,with_strength=True,actions=()):
    require(variant in ("observe","negative","positive"),"unknown alignment control")
    if actions:
        require(measure=="strength" and with_strength and
                actions in ((1,2,4,5,22),(22,5,4,2,1)),"unsupported action control")
    raw,size=calls(509,settings=SETTINGS[424][1])
    head=b"LHVM"+words(8,1)+b"shared\0"
    start=len(head)+4
    require(raw.startswith(head+words(size)),"changed shared case")
    code=[list(row[:4]) for row in struct.iter_unpack("<5I",raw[start:start+size*20])]
    tail=raw[start+size*20:]
    # Insert only into the delayed subtype 16 caller, immediately after
    # its synchronous setup task returns, preserving the existing checks.
    sites=[i for i,v in enumerate(code) if v==[24,1,1,4]]
    require(len(sites)==2,"missing paired calls")
    at=sites[1]+1
    require(code[at]==[2,2,7,bits(1.)] and code[at+1]==[5,1,0,213],"wrong caller")
    def pair(key=19):
        return [[2,1,1,key],[2,2,7,bits(1.)]]
    def read(key=19):
        return pair(key)+[[5,1,0,18],[3,1,1,0]]
    if variant=="observe":
        insert=read()
    else:
        insert=pair()+[[30,0,0,1],[30,0,0,1],[5,1,2,18],[3,1,1,0],
                       [2,1,2,bits(.7 if variant=="negative" else .25)]]
        if variant=="negative":
            insert+=[[7,1,2,0]]
        insert+=[[5,1,2,19]]
    if measure is not None:
        require(variant=="negative" and measure in ("observe","scale","strength"),"unsupported measurement")
        def unit(key):
            return pair(key)+[[30,0,0,1],[30,0,0,1],[5,1,2,18],[3,1,1,0],
                              [2,1,2,bits(1.)],[5,1,2,19]]
        insert+=read(8) if measure=="observe" else unit(8)
        if with_strength:
            insert+=unit(18) if measure=="strength" else read(18)
            for key in actions:
                insert+=[[2,2,7,bits(1.)],[2,1,1,1],[2,1,1,key],[2,1,1,1],
                         [2,1,2,bits(1.)],[5,1,0,68]]
        insert+=read(8)
        if with_strength:
            insert+=read(18)
    insert+=read()
    shift=len(insert)
    fourth=next(i for i,row in enumerate(code) if i>=at and row[0]==22)
    table=b"Measure4\0probe.txt\0"+words(1,1,2)+b"a\0b\0"
    old=table+words(fourth,1,4)
    require(tail.count(old)==1,"wrong task table")
    tail=tail.replace(old,table+words(fourth+shift,1,4))
    for op in code:
        if op[0] in (1,20,22) and op[3]>=at:
            op[3]+=shift
    code[at:at]=insert
    return head+words(len(code))+b"".join(words(*op,i+1) for i,op in enumerate(code))+tail,len(code)


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.ci_calls_probe import replay
    from tools.placement105_probe import inspect
    results=[]
    for number,variant,expected in ((530,"observe",0),(531,"negative",bits(-.7)),(532,"positive",bits(.25))):
        folder=observed/f"sync{number}/ci"
        raw,_=source(variant)
        state,world,frames=replay(engine,level,camera,terrain,folder,number,raw,(2,3))
        require(state["object_globals"]==[[1,3]] and state["placement105_names"]==[[1,5033],[3,7022]] and
                state["placement105_leash"]==[[1,0],[3,0]] and state["placement105_tattoo_one"]==[[1,1],[3,1]] and
                state.get("placement105_property19",[])==([[3,expected]] if expected else []) and
                "relative_handle" not in state,"alignment on wrong companion")
        read=[("POP",3),("POP",19)]
        write=[("POP",expected),*read] if expected else []
        sequence=[*read,("PUSH",0,2),*write,*read,("PUSH",expected,2)]
        require(frames[11][:len(sequence)]==sequence,"different property reads or write")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"20.sav"
            path.write_bytes(world)
            info=inspect(engine,level,terrain,path,state["placement105_cells"],shared=True)
        require(info["record_variants"]==[0,6] and info["property19_bits"]==[0,expected] and
                info["placement_positions"]==state["placement105_positions"] and
                info["subtypes"]==[12,16] and info["record_indices"]==[0,1] and
                len(set(info["saved_ids"]))==2 and not info["world_loaded"] and not info["executed"],
                "different indexed placements or saved alignment")
        slot=folder/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        for index,kind in enumerate(info["subtypes"]):
            with (slot/f"SavedCreature{index}").open("rb") as stream:
                proc=subprocess.run([engine,"inspect-companion","ci","--placed-settings"],stdin=stream,
                                    stdout=subprocess.PIPE,timeout=5,check=True)
            data=json.loads(proc.stdout)
            require(data["placed_subtype"]==kind and data["tattoo_one_enabled"]==1 and
                    data["property8_bits"]==bits(.25 if index else .2) and
                    (data["property19_bits"]==expected if index else "property19_bits" not in data) and
                    not data["executed"] and not data["world_loaded"],"different companion file")
        results.append([number,sum(map(len,frames.values())),state["instructions"],expected])
    return dict(profile="ci",case_operations_instructions_alignment_bits=results,
                closed_companions=2*len(results),reload_verified=False,morph_verified=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
