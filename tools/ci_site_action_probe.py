"""Compare the two closed CI site controls and the external stack history."""
import argparse,json,math,struct,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.bookmark_probe import checked_slot
from tools.ci_opening_workers_probe import program
from tools.property_probe import bits,snapshot
from tools.start_events import parse_host_frames,require


def sample(engine,directory,number):
    require(number in (634,635,640,641),"unknown site control")
    data,count=program(link="second",home=581,worker=588,observer=number)
    save=snapshot("ci",directory,engine,data,"first")
    checked_slot(directory,"first","ci",player="_T_e_s_t")
    with (directory/"first.log").open("rb") as stream:
        event,frames,external=parse_host_frames(stream,paired=True)
    require(save["ticks"]==event["updates"]==33 and save["state_roundtrip"] and
            save["program_prefix_matched"] and save["highest_task"]==5 and not save["tasks"] and
            save["instructions"]==count+(166 if number>=640 else 148) and save["pending_global_floats"]==len(external)==7 and
            save["host_stack_history"]==[8,1] and [t for t,_ in external]==list(range(6,13)) and
            save["pending_float_words"]==[value for _,value in external] and
            event["host_reference_pairs"]==[(26,10)],"different exit or external history")
    return frames,external,save["instructions"]


def compare(first,second):
    require(first.keys()==second.keys() and list(range(17,27))==[k for k in first if k>=17],
            "different worker updates")
    # Only the action and ten boolean results may differ. The site
    # remains reachable with the same health and no wood or fire.
    site=[("POP",11),("POP",1),("PUSH",bits(.3),2),("POP",11),("PUSH",0,4),
          ("POP",0),("PUSH",0,6),("POP",11),("PUSH",0,6)]
    order=[("POP",0),("POP",11),("POP",248),("POP",3)]
    before=first[17]
    require(before[36:38]==[("PUSH",10,4),("POP",10)] and before[47:49]==[("PUSH",11,4),("POP",11)] and
            before[55:59]==[("POP",0),("POP",10),("POP",11),("PUSH",10,4)] and
            before[59:68]==site,"different site or town identity")
    for tick in first:
        base=first[tick]
        if tick<17:
            require(base==second[tick],"different initial activity")
            continue
        at=68 if tick==17 else 9 if tick==24 else 0
        require(base[at:at+11]==[("POP",3),("PUSH",1,6),*site] and
                second[tick]==base[:at]+(order if tick==17 else [])+
                [("POP",3),("PUSH",0,6)]+base[at+2:],"different site or agenda transition")
    require(before and first[24][9+11:]==[("POP",3),("POP",5),("POP",7)] and
            first[26][-5:]==[("POP",i) for i in (3,2,9,10,11)],"different worker exit")


def distance_bits(events):
    return planar_distance(events,5,11)


def planar_distance(events,actor,target):
    # Both SYS20 results are consumed by SYS22 in reverse order.
    require(len(events)==15 and events[0]==("POP",actor) and events[4]==("POP",target),
            "different distance subjects")
    args=events[1:4]+events[5:8]
    require(all(x[0::2]==("PUSH",3) for x in args) and
            events[8:14]==[("POP",x[1]) for x in reversed(args)],"different coordinate stack")
    def value(word):
        return struct.unpack("<f",struct.pack("<I",word))[0]
    def f32(x):
        return value(bits(x))
    p=[value(x[1]) for x in args]
    require(all(math.isfinite(x) and abs(x)<8192. for x in p),"invalid coordinate")
    # Keep intermediate products in binary32. This pair lies well above
    # the small-distance cutoff and below the branch threshold.
    dx,dz=f32(p[0]-p[3]),f32(p[2]-p[5])
    squared=f32(f32(dx*dx)+f32(dz*dz))
    require(1.<squared<10000.,"unexpected distance interval")
    mantissa,scale=math.frexp(squared)
    bucket=math.ldexp(math.floor(1024*mantissa),scale-10)
    fraction,exponent=math.frexp(f32(1./f32(math.sqrt(bucket))))
    boundary=fraction==.5
    count=2047 if boundary else math.floor(2048*fraction)
    length=f32(1./math.ldexp(count,exponent-11-int(boundary)))
    require(length<100. and events[-1]==("PUSH",bits(length),2),"different planar distance")
    return bits(length)


def compare_second(first,second):
    require(first.keys()==second.keys() and list(range(17,27))==[k for k in first if k>=17],
            "different paired updates")
    before=first[17]
    order=[("POP",0),("POP",5),("POP",75),("POP",5)]
    site=[("POP",11),("POP",1),("PUSH",bits(.3),2),("POP",11),("PUSH",0,4),
          ("POP",0),("PUSH",0,6),("POP",11),("PUSH",0,6)]
    busy=[("POP",3),("PUSH",0,6),*site]
    require(before[47:49]==[("PUSH",11,4),("POP",11)] and
            before[55:59]==[("POP",0),("POP",10),("POP",11),("PUSH",10,4)] and
            before[61:74]==site+[("POP",0),("POP",11),("POP",248),("POP",3)],
            "missing first request")
    result=distance_bits(before[105:120])
    for tick in first:
        base=first[tick]
        if tick<17:
            require(base==second[tick],"different initial activity")
            continue
        i=74 if tick==17 else 9 if tick==25 else 0
        at=120 if tick==17 else 17 if tick==26 else i+11
        require(base[i:i+11]==busy and base[at:at+2]==[("POP",5),("PUSH",1,6)] and
                second[tick]==base[:at]+(order if tick==17 else [])+
                [("POP",5),("PUSH",0,6)]+base[at+2:],"different second actor or site")
    return result


def verify(engine,idle,requested,distance=False):
    first,external,a=sample(engine,idle,640 if distance else 634)
    second,other,b=sample(engine,requested,641 if distance else 635)
    require(external==other and (a,b)==((966,971) if distance else (895,900)),"different site controls")
    counts=[sum(map(len,s.values())) for s in (first,second)]
    require(counts==([604,608] if distance else [563,567]),"different event counts")
    result=dict(profile="ci",instructions=[a,b],operation_counts=counts,
                polls_per_worker=10,action_completion_observed=False)
    if distance:
        result["distance_bits"]=compare_second(first,second)
    else:
        compare(first,second)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ("engine","idle","requested"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--distance",action="store_true",help="compare the second actor controls")
    print(json.dumps(verify(**vars(parser.parse_args()))))
