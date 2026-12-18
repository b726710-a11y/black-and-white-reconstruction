"""Synthetic, independent flock property controls for the 1.20 scene reader."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import autorun,words
from tools.start_events import require
from tools.property_probe import bits


def program(profile,reverse=False):
    require(profile=="bw120","unmeasured flock profile")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,1)
    for i,setting in enumerate(((2.,4.,0.),(1.,3.,0.),(1.,3.,0.)) if reverse else
                               ((1.,3.,0.),(2.,4.,0.),(2.,4.,0.))):
        for v in (614.25+i*45,18.75,745.5+i*30):
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,36)
        for value in setting:
            emit(2,2,bits(value))
        emit(5,0,56)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    return autorun(7,b"".join(code)),len(code)
