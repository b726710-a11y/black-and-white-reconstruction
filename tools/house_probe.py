"""Private checks for isolated CHL 8 building settings using generated scripts."""
import re
from sdk.markers import words
from tools.property_probe import bits
from tools.radius_probe import isolated
from tools.start_events import require


def samples(level,full=False):
    points=isolated(level)
    require(len(points)>=8,"building controls")
    return points if full else points[-8:]


def program(points,alternate):
    require(8<=len(points)<=32 and alternate in (0,1),"building probe budget")
    code=[]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
    emit(22,1)
    emit(25,1,0,2)
    for i,(x,z) in enumerate(points):
        if i and i%8==0:
            emit(25,1,0,2)
        emit(2,1,2)
        emit(2,1,5000)
        for value in (x,0.,z):
            emit(2,2,bits(value))
            emit(23,3)
        emit(2,2,bits(2.))
        emit(2,6)
        emit(5,0,48)
        emit(3,2,i+1,2)
    if alternate:
        emit(25,1,0,2)
    for i in range(len(points)):
        if i and i%8==0:
            emit(25,1,0,2)
        emit(2,6,(alternate^(i//3))&1)
        emit(2,7,bits(float(i+1)),2)
        emit(5,0,291)
        emit(2,7,bits(float(i+1)),2)
        emit(5,0,249)
        emit(3,1)
        emit(2,1,25)
        emit(2,7,bits(float(i+1)),2)
        emit(5,0,18)
        emit(3,2)
    emit(25,1)
    emit(20,1,len(code)+2,2)
    code[0]=words(22,1,1,len(code),1)
    emit(27,1)
    emit(0,0,0,0)
    names=b"".join(f"local{i}\0".encode() for i in range(len(points)))
    data=b"LHVM"+words(8,0,len(code))+b"".join(code)
    data+=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,0,len(points))+names+words(0,0,1,0)
    data+=words(0)+bytes(4096)+words(1,2,0)+b"Null variable\0"
    return data,len(code)

def rows(level,points):
    with level.open("rb") as stream:
        raw=stream.read((2<<20)+1)
    require(len(raw)<=2<<20,"level budget")
    entries=[(float(x),float(z)) for x,z in
             re.findall(rb'^CREATE_ABODE\([0-9]+, "([0-9.]+),([0-9.]+)"',raw,re.M)]
    return [entries.index(point)+1 for point in points]
