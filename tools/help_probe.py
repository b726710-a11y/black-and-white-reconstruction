"""Read the CHL 8 help switch before and after the next update in an isolated profile."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words,autorun
from tools.start_events import require


def program(profile,reverse=False,*,restart=False):
    require(profile=="ci","help control needs CHL 8")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read():
        emit(5,0,193)
        emit(3,1)
    emit(22,1)
    emit(25,1,0,2)
    for value in (0,1,0):
        emit(2,6,int(value)^int(reverse))
        emit(5,0,246)
        read()
        emit(25,1,0,2)
        read()
    if restart:
        from tools.property_probe import bits
        # A separate, longer program displaces the record in the file.
        # Sleep after the first real update count has advanced.
        pc=len(code)
        emit(2,2,bits(18.))
        emit(21,2)
        emit(1,1,pc)
        read()
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    return autorun(8,b"".join(code)),len(code)


def verify(engine,level,camera,terrain,observed):
    import json
    import subprocess
    import tempfile
    from tools.schedule_probe import observations
    from tools.world_probe import run
    for reverse in (0,1):
        values=[x^reverse for x in (0,1,0)]
        a,b,c=values
        data,n=program("ci",reverse)
        folder=observed/("help"+str(49+reverse))/"ci"
        save,_,frames,short_world=observations(folder,engine,data)
        require(not save["tasks"] and save["highest_task"]==1 and save["instructions"]==n+3==30,
                "unexpected help snapshot")
        expected={2:[("POP",a),("PUSH",a,6)],3:[("PUSH",a,6),("POP",b),("PUSH",b,6)],
                  4:[("PUSH",b,6),("POP",c),("PUSH",c,6)],5:[("PUSH",c,6)]}
        require(frames==expected,"host switch observations changed")
        native=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,"--session=0000,dialogue")
        require(native["instructions"]==30 and native["help_commands"]==values and
                native["help_reads"]==[x for x in values for _ in range(2)],"different help state")
        source,_=program("ci",reverse,restart=True)
        pair=observed/("help"+str(51+reverse))/"ci"
        first,before,early,world=observations(pair,engine,source)
        second,after,late,final=observations(pair,engine,source,"second")
        wait=181-before
        require(early==frames and late=={wait:[("PUSH",c,6)]} and not second["tasks"] and
                first["tasks"]==[dict(id=1,script=1,pc=23,wait=0,timer=before+1)] and
                second["ticks"]==before+after and second["instructions"]==739,"cold host mismatch")
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"world.sav"
            for raw in (short_world,final,world):
                path.write_bytes(raw)
                out=subprocess.run([engine,"inspect-scene","ci",level,path],capture_output=True,
                                   check=True,timeout=5).stdout
                require(path.read_bytes()==raw and json.loads(out)==dict(profile="ci",executed=False,
                        world_loaded=False,help_enabled=c),"saved help field")
            model=run(engine,"ci",source,"probe-world","1",level,path,pair/"first.sav")
            require(model["wake_updates"]==wait and model["restored_help"]==c and
                    model["help_reads"]==[c] and not model["help_commands"] and
                    model["instructions"]+first["instructions"]==739,"native restore mismatch")
    return dict(profile="ci",cases=4,writes=12,reads=26,world_fields=6,restarts=2,instructions=739)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
