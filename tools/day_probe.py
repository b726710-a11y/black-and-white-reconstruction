"""Time of day read-after-write and paused-update controls for 1.20."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import autorun,words
from tools.start_events import require
from tools.property_probe import bits


def program(profile,alternate=False):
    require(profile=="bw120","unmeasured time profile")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def read():
        emit(5,0,113)
        emit(3,2)
    emit(22,1)
    emit(25,1,0,1)
    for value in (8.,12.,16.,20.,6.5,7.3,12. if alternate else 7.3):
        emit(2,2,bits(value))
        emit(5,0,112)
        read()
    emit(2,6,int(alternate))
    emit(5,0,288)
    read()
    for _ in range(2):
        emit(25,1,0,1)
        read()
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code)),len(code)+2
