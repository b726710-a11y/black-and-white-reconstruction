"""First CI read after release and independent named actor / timer controls."""
import argparse
import json
from pathlib import Path
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.bookmark_probe import checked_slot
from tools.ci_named_actions_probe import program as original
from tools.ci_opening_probe import f32
from tools.ci_opening_companions_probe import companion,control,word
from tools.ci_opening_workers_probe import file_link,program
from tools.property_probe import bits,snapshot
from tools.start_events import parse_frames,parse_host_frames,require


def named_timer(set_timer,*,request=None):
    require(type(set_timer) is bool,"unknown timer setting")
    raw,size=original(549)
    head=b"LHVM"+words(8,1)+b"shared\0"
    start=len(head)+4
    require(raw.startswith(head+words(size)),"changed timer control")
    code=[list(row[:4]) for row in struct.iter_unpack("<5I",raw[start:start+size*20])]
    tail=raw[start+size*20:]
    fourth=next(i for i,row in enumerate(code) if i>=100 and row[0]==22)
    at=fourth-4
    require(code[at]==[25,1,1,0] and code[at-2]==[5,1,0,249],"changed timer control")
    def ref(slot):
        return [2,2,7,bits(float(slot))]
    added=[]
    for k in (4,5):
        added.extend([[2,1,2,0],[5,1,0,139],[3,2,2,k]])
    added.extend([[25,2,1,0],ref(1),[5,1,0,163],[3,1,1,0],ref(5),[5,1,0,140],[3,1,1,0],
                  ref(1),[5,1,0,61],[3,1,1,0],ref(4),[5,1,0,140],[3,1,1,0],
                  ref(1),[5,1,0,20],ref(3),[5,1,0,20],[5,1,0,22],[3,1,1,0]])
    if request is not None:
        require(type(request) is bool and set_timer is True,"unknown control request")
        # Same named companion and two independent timers. Acquire
        # presentation before the yield and release it after eight
        # complete samples. Only one variant emits an action.
        added[6:7]=[[5,1,0,114],[3,1,1,0],[5,1,0,27],[3,1,1,0],[5,1,0,122],
                    [2,1,6,1],[5,1,0,29],[25,2,1,0]]
        initial=added[14:]
        added=added[:14]
        added.extend([[2,1,1,1],[2,1,1,0]])
        for component in (676.,34.,728.):
            added.extend([[2,1,2,bits(component)],[23,1,3,0]])
        added.extend([[5,1,0,24],[3,2,2,6]])
        def target(slot):
            added.extend([[2,1,2,0],[2,1,7,bits(float(slot))],[32,2,7,0],[3,1,1,0]])
        target(7)
        added.extend([[2,1,2,0],ref(6),[5,1,0,20],[2,1,1,3],[5,1,0,478],[33,2,2,0]])
        target(8)
        added.extend([[2,1,1,2],[2,1,1,42],ref(6),[5,1,0,20],[5,1,0,24],[33,2,2,0]])
        added.extend([[2,1,1,1],ref(8),[30,0,0,1],[30,0,0,1],[5,1,2,18],[3,1,1,0],
                      [2,1,2,bits(.3)],[5,1,2,19],ref(8),ref(7),[2,1,6,0],[5,1,0,34],[3,1,4,0]])
        health=[[2,1,1,1],ref(8),[5,1,0,18],[3,1,1,0]]
        added.extend([*initial[:3],*health,*initial[3:]])
        if request:
            added.extend([ref(1),[2,1,1,163],ref(8),[2,1,4,0],[5,1,0,72]])
        added.extend([ref(4),[2,1,2,bits(20.)],[5,1,0,138]])
        # Continuous through age 40. Only the request control
        # brackets the predicted change at 57 with a second series.
        for i in range(64 if request else 41):
            if i:
                added.append([25,2,1,0])
            if 40<i<51:
                continue
            if i==8:
                added.extend([[2,1,6,0],[5,1,0,29],[5,1,0,123],[5,1,0,28],[5,1,0,115]])
            added.extend([ref(1),[5,1,0,61],[3,1,1,0],*health,ref(1),[5,1,0,163],[3,1,1,0],
                          ref(8),[5,1,0,485],[5,1,0,249],[3,1,1,0],ref(8),[5,1,0,163],[3,1,1,0],
                          ref(4),[5,1,0,140],[3,1,1,0],ref(5),[5,1,0,140],[3,1,1,0],
                          ref(1),[5,1,0,20],ref(8),[5,1,0,20],[5,1,0,22],[3,1,1,0]])
    else:
        if set_timer:
            added.extend([ref(4),[2,1,2,bits(20.)],[5,1,0,138]])
        for t in range(2):
            if t:
                added.append([25,2,1,0])
            for k in (4,5):
                added.extend([ref(k),[5,1,0,140],[3,1,1,0]])
    shift=len(added)
    a=b"Measure3\0probe.txt\0"+words(1,1,2)+b"a\0b\0"
    b=b"Measure3\0probe.txt\0"+words(1,1,4)+b"a\0b\0c\0d\0"
    if request is not None:
        b=b"Measure3\0probe.txt\0"+words(1,1,7)+b"a\0b\0c\0d\0e\0f\0g\0"
    require(tail.count(a)==1,"changed timer control")
    tail=tail.replace(a,b)
    a=b"Measure4\0probe.txt\0"+words(1,1,2)+b"a\0b\0"
    require(tail.count(a+words(fourth,1,4))==1,"changed timer control")
    tail=tail.replace(a+words(fourth,1,4),a+words(fourth+shift,1,4))
    for op in code:
        if op[0] in (1,20,22) and op[3]>=at:
            op[3]+=shift
    code[at:at]=added
    return head+words(len(code))+b"".join(words(*op,i+1) for i,op in enumerate(code))+tail,len(code)


def check_release(frames,ticks,world,files,number):
    release=number!=643
    wide=number==646
    # Near .3, a single observed step is 108 binary32 units. This
    # comparison is specific to these initial values and four exits.
    start=18 if wide else 16 if release else 23
    age=ticks-start
    initial=bits(.3)
    current=initial+108*int(release and not wide)
    require(0<age<=31 and frames[16][-20:-11]==[
        ("POP",7),("POP",20),("PUSH",initial,2),("POP",7),("POP",19),("PUSH",0,2),
        ("POP",7),("POP",8),("PUSH",bits(.2),2)] and
        frames[16][-11:-9]==[("POP",7),("POP",18)] and frames[16][-9][0::2]==("PUSH",2) and
        frames[17][16:27]==[("POP",7),("POP",20),("PUSH",current,2),
            ("POP",7),("POP",19),("PUSH",0,2),("POP",7),("POP",19),("PUSH",0,2),
            ("POP",7),("PUSH",12,1)],"different held settings")
    tag=words(50,0,0xff03)
    require(world.count(tag)==1,"missing or duplicate peer")
    base=world.index(tag)-158
    require(base>=0,"short peer record")
    file_link(files[2],2,distance=350)
    values=companion(files[2],((0,),(21,22)),linked=True)
    require(values==[word(world,base+i) for i in (715,719,723)]==
            [frames[16][-9][1]-138*age,initial+108*age,0],"different closed value")
    return current,age


def compare_release(plain,held,wide,camera):
    # All other visible operations must remain unchanged, including the
    # parent's reads, the first two children and their reference releases.
    without=dict(plain)
    without[16]=plain[16][:99]+plain[16][100:]
    without[17]=plain[17].copy()
    without[17][18]=("PUSH",bits(.3),2)
    require(plain[16][99]==("POP",7) and without==held,"unrelated change after release")
    owner=dict(plain)
    owner[8]=[("PUSH",1,6),("PUSH",1,6)]+plain[8]
    owner[18]=plain[17][27:34]
    owner[17]=plain[17][:27]+plain[17][34:]
    require(owner==camera,"different camera control")
    owner[8]=owner[8][:2]+[("POP",1)]+owner[8][2:]
    owner[17][18]=("PUSH",bits(.3),2)
    owner[18]=[("POP",0)]+owner[18]
    require(owner==wide,"unrelated change after widescreen")


def compare_timers(before,frames,setting):
    def reads(value):
        return [("POP",4),("PUSH",bits(value),2),("POP",5),("PUSH",0,2)]
    seq=frames[12]
    require(len(seq)==27+2*setting and seq[0:8]==[
        ("POP",3),("PUSH",0,6),("POP",5),("PUSH",0,2),
        ("POP",3),("PUSH",1,6),("POP",4),("PUSH",0,2)] and
        seq[8]==("POP",3) and seq[12]==("POP",2),"different timer subjects")
    args=seq[9:12]+seq[13:16]
    require(all(x[0::2]==("PUSH",3) for x in args) and args[0]==args[3] and args[2]==args[5] and
            args[1]!=args[4] and seq[16:23]==[("POP",x[1]) for x in reversed(args)]+[("PUSH",0,2)],
            "different planar check")
    # The single sample is one binary32 step above 19.9f. The product
    # reproduces that value. No general countdown rule is asserted.
    next_read=19900*f32(.001) if setting else 0.
    require(before[11][-1]==("POP",2) and frames=={
        **before,11:before[11][:-1]+[("POP",0),("PUSH",4,4),("POP",4),("POP",0),("PUSH",5,4),("POP",5)],
        12:seq[:23]+([("POP",bits(20.)),("POP",4)] if setting else [])+reads(20. if setting else 0.),
        13:reads(next_read)+[("POP",2),("POP",4),("POP",5)]},"different timer or releases")


def verify(engine,observed):
    rows=[]
    profiles=[]
    pushes=None
    for number,executed in ((642,630),(643,628),(646,644),(647,640)):
        raw,count=program(link="second",home=581,worker=587 if number==643 else 588,observer=number)
        require(executed==count+102+int(number>=646),"different peer source")
        ticks,frames,world,files=control(engine,observed,number,raw,executed,highest_task=5)
        require((ticks,sum(map(len,frames.values())))==
                {642:(33,375),643:(54,374),646:(33,379),647:(33,377)}[number],"different peer clock")
        with (observed/f"sync{number}/ci/first.log").open("rb") as stream:
            _,_,external=parse_host_frames(stream)
        if pushes is None:
            pushes=[v for t,v in external]
        prefix=18 if number>=646 else 8
        require(external==list(zip([6,7,*range(prefix,prefix+5)],pushes,strict=True)),
                "different external arguments")
        value,age=check_release(frames,ticks,world,files,number)
        profiles.append(frames)
        rows.append([number,sum(map(len,frames.values())),executed,ticks,value,age])
    compare_release(*profiles)
    timers=[]
    baseline=records=first=None
    for number,executed in ((549,209),(644,249),(645,252)):
        directory=observed/f"sync{number}/ci"
        raw,_=original(549) if number==549 else named_timer(number==645)
        checked_slot(directory,"first","ci",player="_T_e_s_t")
        save=snapshot("ci",directory,engine,raw,"first")
        with (directory/"first.log").open("rb") as stream:
            event,frames=parse_frames(stream,"ci")
        require(sum(map(len,frames.values()))=={549:121,644:160,645:162}[number] and
                event["closed"] and event["save_updates"]==event["exit_updates"]==[23] and
                save["ticks"]==event["updates"]==23 and not save["tasks"] and
                save["state_roundtrip"] and save["program_prefix_matched"] and save["highest_task"]==5 and
                save["instructions"]==executed,"different named control exit")
        slot=directory/"first-tree/CreatureIsle/Profiles/_T_e_s_t/Saved Games/20"
        values=[]
        for i in range(2):
            with (slot/f"SavedCreature{i}").open("rb") as stream:
                values.append(stream.read(6007))
        require(all(5959<=len(x)<6007 for x in values),"unexpected companion size")
        if number==549:
            baseline,records=frames,values
            continue
        require(values==records,"closed companion changed")
        compare_timers(baseline,frames,number==645)
        if first is None:
            first=frames[12][:23]
        require(frames[12][:23]==first,"different pre-timer response")
        timers.append([number,sum(map(len,frames.values())),executed])
    return dict(profile="ci",peer_cases=rows,timer_cases=timers,
                later_updates_simulated=False,action_dispatched=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    parser.add_argument("observed",type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
