"""Independent CI synchronous calls with named handles, using only authored scripts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_names_probe import program as names
from tools.property_probe import bits


CASES={323:(320,(1,),0),324:(321,(3,1,2),1),325:(322,(2,3,1),2)}


def program(number):
    case,order,delay=CASES[number]
    raw,count=names(case)
    # Keep the authored setup up to the caller's final exception handler.
    code=[raw[16+i*20:36+i*20] for i in range(count-4)]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read(slot):
        emit(2,7,bits(float(slot)),2)
    def finish(start):
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[start]=words(22,1,1,len(code),start+1)
        emit(27,1)
        emit(0,0,0,0)
    def query(slot):
        for service in (213,214,249):
            read(slot)
            emit(5,0,service)
            emit(3,1)
    for slot in order:
        read(slot)
        emit(24,1,2)
        query(slot)
    finish(0)
    start=len(code)
    emit(22,1)
    emit(3,2,1,2)
    emit(2,2)
    emit(3,2,2,2)
    for _ in range(delay):
        emit(25,1,0,2)
    query(1)
    finish(start)
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,2)+b"Measure\0probe.txt\0"+words(1,0,3)+b"a\0b\0c\0"+words(0,0,1)
    data+=b"Read\0probe.txt\0"+words(1,0,2)+b"arg\0test\0"+words(start,1,2)
    data+=words(0,0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)


def verify(engine,level,camera,terrain,observed):
    from tools.ci_names_probe import observe,CASES as assignments
    results=[]
    for number,(case,order,delay) in CASES.items():
        row,_,_=observe(engine,level,camera,terrain,observed,number,
                                 program(number)[0],assignments[case],1+len(order))
        results.append(row)
    from tools.ci_batch_probe import verify_siblings
    results.append(verify_siblings(engine,level,camera,terrain,observed))
    return dict(profile="ci",case_operations_instructions=results,
                synchronous_calls=sum(len(order) for _,order,_ in CASES.values()),full_world=False)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
