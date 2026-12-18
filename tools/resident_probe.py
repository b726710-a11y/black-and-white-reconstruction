"""Short synthetic property round trips on created resident handles."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import words
from tools.property_probe import bits
from tools.start_events import require


def program(profile,alternate=False,*,detail=(),delayed=False,wait=1,transition=None,motion=(),
            samples=25,origins=None,interval=1,rates=(),detail_modes=(),departure=None):
    require(profile=="bw120","unmeasured resident profile")
    code=[]
    def emit(op,kind,value=0,mode=0):
        code.append(words(op,mode,kind,value,len(code)+1))
    def entry(slot,index):
        emit(2,1,slot)
        emit(2,2,index,1)
    def read(slot,index):
        entry(slot,index)
        emit(5,2,21)
        emit(3,1)
    emit(22,1)
    emit(25,1,0,1)
    if delayed:
        emit(25,1,0,1)
    if origins is None:
        origins=[(540.25+15*i,17.5,655.25 if delayed else 650.75) for i in range(3)]
    require(len(origins)==3 and all(len(point)==3 for point in origins),"three resident origins required")
    for i,subtype in enumerate((53,49,52) if delayed else (49,53,52)):
        emit(2,1,4)
        emit(2,1,subtype)
        for v in origins[i]:
            emit(2,2,bits(v))
            emit(23,3)
        emit(5,0,27)
        emit(3,2,i+1,1)
    tests=[(16,3,6.),(8,3,1.),(8,1,.75),(8,2,.875)] if alternate else [
           (16,3,8.),(8,3,.7),(8,1,.9),(8,2,1.)]
    for slot,index,value in tests:
        entry(slot,index)
        read(slot,index)
        emit(2,2,bits(value))
        emit(5,2,22)
        read(slot,index)
    for index,flag in detail:
        require(1<=index<=3 and flag in (0,1),"invalid detail request")
        emit(2,6,flag)
        emit(2,2,index,1)
        emit(5,0,290)
    require(1<=wait<=90,"resident wait budget")
    for _ in range(wait):
        emit(25,1,0,1)
    for slot,index,_ in tests:
        read(slot,index)
    if motion:
        require(len(motion)<=3 and 1<=samples<=55 and 1<=interval<=5 and
                samples*interval<=210,"motion control budget")
        require(not rates or len(rates)==len(motion),"one rate per move required")
        def position(index):
            emit(2,2,index,1)
            emit(5,0,23)
            for _ in range(3):
                emit(3,3)
        for i,(index,dx,dz,height,speed) in enumerate(motion):
            require(1<=index<=3,"invalid motion slot")
            x,_,z=origins[index-1]
            position(index)
            emit(2,2,index,1)
            for v in (x+dx,height,z+dz):
                emit(2,2,bits(v))
                emit(23,3)
            emit(2,2,bits(speed))
            emit(5,0,33)
            if rates:
                entry(11,index)
                read(11,index)
                emit(2,2,bits(rates[i]))
                emit(5,2,22)
                read(11,index)
            position(index)
        for sample in range(samples):
            for _ in range(interval):
                emit(25,1,0,1)
            for index,*_ in motion:
                position(index)
                if rates and sample in (0,samples-1):
                    read(11,index)
    if departure is not None:
        ticks,target,rate,checkpoints,extra,request=departure
        require(len(motion)==1 and motion[0][0]==3 and samples==interval==1 and
                1<=ticks<=264 and len(target)==3 and 1<=len(checkpoints)<=100 and
                min(checkpoints)==1 and max(checkpoints)<=550,"invalid second resident walk")
        for _ in range(ticks-1):
            emit(25,1,0,1)
        position(3)
        entry(11,3)
        read(11,3)
        emit(2,2,bits(rate))
        emit(5,2,22)
        read(11,3)
        if extra:
            position(3)
        emit(2,2,3,1)
        for value in target:
            emit(2,2,bits(value))
            emit(23,3)
        emit(2,2,0)
        emit(5,0,33)
        if request:
            emit(2,2,3,1)
            emit(2,1,379)
            emit(5,0,68)
        read(11,3)
        position(3)
        for tick in range(1,max(checkpoints)+1):
            emit(25,1,0,1)
            if tick in checkpoints:
                position(3)
                if tick in (1,max(checkpoints)):
                    read(11,3)
    for flag,mode,delay in detail_modes:
        require(flag in (0,1) and 7<=mode<=9 and 0<=delay<=2,"invalid detail control")
        for _ in range(delay):
            emit(25,1,0,1)
        emit(2,6,flag)
        emit(2,1,mode)
        emit(2,2,3,1)
        emit(5,0,349)
        read(8,3)
    if transition is not None:
        # A separate worker scope for observed presentation timing.
        flag,duration,turns=transition
        require(flag in (0,1) and 0<=duration<=12 and 2<=turns<=180,"invalid fade control")
        emit(2,6,flag)
        emit(2,1,7)
        emit(2,2,3,1)
        emit(5,0,349)
        for _ in range(4):
            emit(2,2,bits(0.))
        emit(5,0,241)
        emit(5,0,243)
        emit(3,1)
        emit(2,2,bits(float(duration)))
        emit(5,0,242)
        for tick in range(turns):
            if tick:
                emit(25,1,0,1)
            emit(5,0,243)
            emit(3,1)
    emit(25,1)
    emit(20,1,len(code)+2,1)
    code[0]=words(22,0,1,len(code),1)
    emit(27,1)
    emit(0,0)
    head=b"LHVM"+words(7,3)+b"a\0b\0c\0"+words(len(code))
    table=words(1,1,1)+b"Inspect\0probe.txt\0"+words(1,3,0,0,0,1,0)
    return head+b"".join(code)+table,len(code)+1
