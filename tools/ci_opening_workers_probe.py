"""Verify ordered companion starts and the direction of the opening SYS473 link."""
from pathlib import Path
import argparse,json,tempfile
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from tools.ci_opening_peer_probe import check_peer,expected,peer
from tools.ci_opening_companions_probe import calibrate,companion,control,word,world_record
from tools.ci_prefix_probe import stack_events
from tools.world_probe import run
from tools.property_probe import bits
from tools.start_events import require


HOME_CASES={580:((657.1234,17.625,726.2421),None),
            581:((657.1234,17.625,726.2421),350.),
            582:((695.377,42.375,753.813),137.75)}


def program(reverse=False,*,link="none",home=None,worker=None,protected=False,timers=False,observer=None):
    three_polls=observer==671
    retry=observer in (664,665,671)
    if retry:
        require(type(observer) is int,"unknown retry control")
        wide=observer!=665
        observer=641
    if observer is not None:
        require(type(observer) is int and observer in (627,633,634,635,640,641,642,643,646,647) and
                worker==(587 if observer==643 else 588) and
                not protected and not timers,"unmeasured opening observer")
    if worker is not None:
        require(type(worker) is int and worker in (587,588) and home==581,"unmeasured home worker")
    if home is not None:
        require(type(home) is int and home in HOME_CASES and link=="second" and not reverse,
                "unmeasured home control")
        xyz,distance=HOME_CASES[home]
    require(link in ("none","first","second"),"unmeasured link control")
    data,n=peer(10)
    head=b"LHVM"+words(8,1)+b"result\0"
    start=len(head)+4
    require(data.startswith(head+words(n)),"unexpected peer control")
    code=[list(row[:4]) for row in struct.iter_unpack("<5I",data[start:start+n*20])]
    # The control creates the same three objects, each through its own
    # local marker. Exchange the positions to catch index substitutions.
    sites=[i for i,op in enumerate(code) if op==[5,1,0,24] and code[i-7]==[2,1,1,12]]
    require(len(sites)==3,"unexpected placement sequence")
    coords=[code[i-6:i] for i in sites]
    if reverse:
        coords.reverse()
    def ref(slot):
        return [2,2,7,bits(float(slot))]
    for j in (2,1,0):
        pos=sites[j]
        code[pos-8:pos]=[[2,1,1,1],[2,1,1,0],*coords[j],[5,1,0,24],[3,2,2,5+j],
                         *code[pos-8:pos-6],ref(5+j),[5,1,0,20]]
    if home is not None:
        # Use a fourth, independent marker. Its altitude is deliberately
        # different from the one written into the closed home position.
        index=code.index([3,2,2,4])+1
        require(code[index]==[25,2,1,0],"opening marker slot")
        marker=[[2,1,1,1],[2,1,1,0]]
        for x in xyz:
            marker.extend([[2,1,2,bits(x)],[23,1,3,0]])
        code[index:index]=[*marker,[5,1,0,24],[3,2,2,8]]
    at=max(i for i,op in enumerate(code) if op==[5,1,0,68])+1
    code[at:at]=[ref(2),ref(3),ref(4),[24,2,1,2],ref(2),ref(5),[2,1,2,bits(1.)],[24,2,1,3],
                 ref(3),ref(6),[2,1,2,bits(2.)],[24,2,1,3]]
    if link!="none":
        code[at+12:at+12]=[ref(4),ref(2 if link=="first" else 3),[5,1,0,473]]
    if home is not None:
        request=[ref(4),ref(8),[5,1,0,20],[5,1,0,216]]
        if distance is not None:
            request.extend([ref(4),[2,1,2,bits(distance)],[5,1,0,464]])
        if worker is None:
            request.extend([ref(4),[5,1,0,20],*([[3,1,3,0]]*3)])
        else:
            request.extend([ref(4),[24,2,1,4]])
            if worker==588:
                request.extend([ref(4),[5,1,0,152]])
        code[at+15:at+15]=request
    # Preserve the parent's readbacks before the children can run.
    require(code[-5:][:2]==[[25,2,1,0],[25,1,1,0]],"parent return sequence")
    names=[b"result\0"]
    if protected or timers:
        # Synthetic boundary only. Give the parent separate scalars
        # and move its original locals after them. Children keep their slots.
        require(worker==588,"missing release request")
        names+=[b"first\0",b"second\0",b"stop\0"]
        if timers:
            names.append(b"gate\0")
        head=b"LHVM"+words(8,len(names))+b"".join(names)
        start=max(i for i,op in enumerate(code) if op==[5,1,0,152])+1
        tail=code[-5:]
        code=code[:start]
        def local(slot):
            # The first local of this caller is a marker in the timer case.
            if timers:
                slot={2:5,5:2}.get(slot,slot)
            return slot+len(names)-1
        for op in code:
            if op[:3]==[2,2,7] and op[3]!=bits(1.):
                op[3]=bits(local(struct.unpack("<f",words(op[3]))[0]))
            if op[:3]==[3,2,2] and op[3]>1:
                op[3]=local(op[3])
        code.append([22,1,1,0])
        for slot in (2,3):
            code.extend([[2,1,2,0],[2,1,7,bits(float(slot))],[32,2,7,0],
                         [3,1,1,0],[2,1,2,0],[33,2,2,0]])
        code.extend([ref(local(5)),[24,2,1,5 if timers else 4]])
        if timers:
            code.extend([ref(5),[2,1,2,bits(1.)],[14,1,2,0],[1,1,1,len(code)]])
        code.append([20,1,1,start+1])
        handler=len(code)
        code[start][3]=handler
        for slot in (3,4):
            code.extend([ref(slot),[2,1,2,bits(1.)],[14,1,2,0]])
        code.extend([[13,1,1,0],[1,2,1,handler+15],[2,1,6,0],
                     *[[5,1,0,s] for s in (29,123,115,28)],
                     [28,1,1,0],[20,2,1,handler+16],[27,1,1,0],*tail])
    if retry or observer in (646,647):
        # The parent retains its controls through the first readback.
        # Only the SYS29 pair distinguishes the two programs.
        begin=next(i for i,row in enumerate(code) if row==[5,1,0,25])-2
        require(code[begin-1]==[25,2,1,0] and code[:begin].count([25,2,1,0])==7,
                "unexpected opening clock")
        start=[[5,1,0,114],[3,1,1,0],[5,1,0,27],[3,1,1,0],[5,1,0,122]]
        finish=[[5,1,0,123],[5,1,0,28],[5,1,0,115]]
        if observer==646 or (retry and wide):
            start.extend([[2,1,6,1],[5,1,0,29]])
            finish[:0]=[[2,1,6,0],[5,1,0,29]]
        code[begin:begin]=start
        code[-4:-4]=[[25,2,1,0]]*(3 if retry else 1)+finish
    if observer:
        names.append(b"watch\0")
        head=b"LHVM"+words(8,len(names))+b"".join(names)
    code[0][3]=len(code)-2
    code[-3][3]=len(code)-1
    table=bytearray()
    tasks=[(1,6 if home is None else 7),(2,3),(3,10)]
    if worker is not None:
        tasks.append((4,1))
    if timers:
        tasks.append((5,4))
    for task,count in tasks:
        first=0 if task==1 else len(code)
        skip=(2 if task==2 else 1) if observer else (len(names) if task==1 else 1)
        table+=f"Opening{task}\0probe.txt\0".encode()+words(1,skip,count)
        table+=b"".join(f"local{i}\0".encode() for i in range(count))+words(first,0 if task==1 else 1 if task>=4 else 3,task)
        if task==1:
            continue
        code.append([22,1,1,0])
        if task==5:
            code.extend([[3,2,2,2],[2,1,2,0],[3,2,2,3]])
            for local_slot in (4,5):
                code.extend([[2,1,2,0],[5,1,0,139],[3,2,2,local_slot]])
            code.append([25,2,1,0])
        else:
            for i in range(2,3 if task==4 else 5):
                code.append([3,2,2,i+skip-1])
            for i in range(5,count+2):
                code.extend([[2,1,2,0],[3,2,2,i]])
            code.append([25,2,1,0])
        if task==4:
            if retry or observer in (642,643,646,647):
                for sample in range(3 if retry else 1):
                    if sample:
                        code.append([25,2,1,0])
                    for key in (20,19,19):
                        code.extend([[2,1,1,key],ref(2),[5,1,0,18],[3,1,1,0]])
            code.extend([ref(2),[5,1,0,213],[3,1,1,0]])
        elif task==2 and observer:
            pos=len(code)
            code.extend([[22,1,1,pos+6],[2,1,2,bits(1.)],[21,1,2,0],[1,1,1,pos+1],
                         [25,1,1,0],[20,2,1,pos+12],ref(2),[2,1,2,bits(1.)],[14,1,2,0],
                         [1,2,1,pos+11],[20,2,1,pos+11],[27,1,1,0]])
            for i in (3,4,5):
                code.extend([[2,1,1,1],ref(i),[5,1,0,18],[3,1,1,0]])
        elif task==2:
            for i in (2,3,4):
                code.extend([ref(i),[5,1,0,213],[3,1,1,0]])
        elif task==3:
            if observer:
                code.extend([ref(2),[5,1,0,163],[3,1,1,0]])
            if observer in (633,634,635,640,641):
                for key,x in ((32,1.),(35,0.)):
                    code.extend([[2,1,1,key],ref(2),[30,0,0,1],[30,0,0,1],[5,1,2,18],
                                 [3,1,1,0],[2,1,2,bits(x)],[5,1,2,19]])
                for key in (32,35):
                    code.extend([[2,1,1,key],ref(2),[5,1,0,18],[3,1,1,0]])
            if observer in (634,635,640,641):
                # Only the first shared worker owns the new construction site.
                code.extend([ref(4),[2,1,2,bits(1.)],[14,1,2,0]])
                skip=len(code)
                code.append([1,2,1,0])
                code.extend([[2,1,1,1],[2,1,1,0]])
                for value in (676.,34.,728.):
                    code.extend([[2,1,2,bits(value)],[23,1,3,0]])
                code.extend([[5,1,0,24],[3,2,2,5]])
                def target(slot):
                    code.extend([[2,1,2,0],[2,1,7,bits(float(slot))],[32,2,7,0],[3,1,1,0]])
                target(6)
                code.extend([[2,1,2,0],ref(5),[5,1,0,20],[2,1,1,3],[5,1,0,478],[33,2,2,0]])
                target(7)
                code.extend([[2,1,1,2],[2,1,1,42],ref(5),[5,1,0,20],[5,1,0,24],[33,2,2,0]])
                code.extend([[2,1,1,1],ref(7),[30,0,0,1],[30,0,0,1],[5,1,2,18],[3,1,1,0],
                             [2,1,2,bits(.3)],[5,1,2,19],ref(7),ref(6),[2,1,6,0],[5,1,0,34],[3,1,4,0]])
                def site():
                    code.extend([[2,1,1,1],ref(7),[5,1,0,18],[3,1,1,0],
                                 ref(7),[5,1,0,485],[5,1,0,249],[3,1,1,0],
                                 ref(7),[5,1,0,163],[3,1,1,0]])
                if observer>=640:
                    code.extend([ref(7),[3,2,2,1]])
                site()
                if observer>=635:
                    code.extend([ref(2),[2,1,1,248],ref(7),[2,1,4,0],[5,1,0,72]])
                def polls(first):
                    if retry:
                        # LE exits on the first poll. Replacing just this
                        # comparison with GE allows the two retries.
                        at=len(code)
                        code.extend([ref(8),[2,1,2,bits(1.)],[4,1,2,0],[3,2,2,8],ref(2),
                                     [5,1,0,61],[2,1,2,bits(20.)],[21,1,2,0],[13,1,1,0],
                                     ref(8),[2,1,2,bits(3.)],[16 if three_polls else 17,1,2,0],[13,1,1,0],[1,1,1,at]])
                        return
                    for tick in range(10):
                        if tick:
                            code.append([25,2,1,0])
                        code.extend([ref(2),[5,1,0,61],[3,1,1,0]])
                        if first:
                            site()
                polls(True)
                if observer>=640:
                    finish=len(code)
                    code.append([20,2,1,0])
                code[skip][3]=len(code)
                if observer>=640:
                    code.extend([ref(2),[5,1,0,20],ref(1),[5,1,0,20],[5,1,0,22],[3,1,1,0]])
                    if observer==641:
                        code.extend([ref(2),[2,1,1,75],ref(2),[2,1,4,0],[5,1,0,72]])
                    polls(False)
                    code[finish][3]=len(code)
            # Distinct numeric arguments select distinct queries. Both
            # invocations must retain their own marker through the yield.
            for number,service in ((1,213),(2,214)):
                code.extend([ref(4),[2,1,2,bits(float(number))],[14,1,2,0],[1,2,1,len(code)+7],
                             ref(2),[5,1,0,service],[3,1,1,0]])
            code.extend([ref(3),[5,1,0,20],*([[3,1,3,0]]*3)])
        code.extend([[25,1,1,0],[20,2,1,len(code)+3],[27,1,1,0],[0,0,0,0]])
        code[first][3]=len(code)-2
    body=b"".join(words(*op,i+1) for i,op in enumerate(code))
    tail=words(0,0)+bytes(4096)+words(len(names)+1,2,0)+b"Null variable\0"
    tail+=b"".join(words(2,0)+name for name in names)
    return head+words(len(code))+body+words(1,1,len(tasks))+table+tail,len(code)

CASES=((569,"none",0),(570,"second",2),(571,"first",1))


def file_link(record,slot,*,distance=None):
    # The independent creature file numbers its targets by slot.
    require(slot in (0,1,2) and len(record)>=65,"unknown companion link")
    require(distance is None or (slot==2 and distance in (350,137)),"unknown home distance")
    stored=0x7f7fffff if distance is None else bits(float(distance))
    suffix=words(1,slot,1,stored) if slot else words(0,0xffffffff,0,0)
    require(record[-65:-33]==words(0,bits(1.),0)+suffix+words(0),"different creature link")


def world_link(world,cells,slot,*,home=None):
    # A world reference can point backwards or introduce an inline
    # object. Match its ID against the placement, not the script handle.
    require(slot in (0,1,2) and len(cells)==3,"unknown world link")
    ids=[]
    for i,cell in enumerate(cells,1):
        key=words(*cell)
        tag=words(50,0,0xff00+i)
        # The third coordinate pair is the home. Only the first two
        # copies still identify the placement after a separate SYS216.
        moved=i==3 and home is not None
        if moved:
            require(slot==2 and len(home)==2 and world.count(words(*home))==1,"ambiguous home")
        require(len(cell)==2 and world.count(key)==(2 if moved else 3) and world.count(tag)==1,
                "ambiguous saved object")
        point=world.index(key)
        base=world.index(tag)-158
        require(point>=21 and point<=base<=point+2048 and word(world,point-17)==105 and
                world[point+18:point+26]==key and
                (world[base+683:base+695]==words(*home,0) if moved else world[base+683:base+691]==key),
                "different identity anchor")
        ids.append(word(world,point-21))
        if i<3:
            require(world[base+739:base+747]==words(0,0),"unexpected reverse link")
    require(all(ids) and len(set(ids))==3,"invalid saved object IDs")
    expected=words(1,ids[slot-1]) if slot else words(0,0)
    require(world[base+739:base+747]==expected,"different world link")


def verify(engine,level,camera,terrain,observed):
    rows,initial=calibrate(engine,observed)
    _,fields=expected(10,initial)
    records_by_case=[]
    summary=[]
    for number,variant,slot in CASES:
        raw,count=program(link=variant)
        linked=bool(slot)
        executed=518 if linked else 515
        require(count+51==executed,"different worker program")
        ticks,frames,world,records=control(engine,observed,number,raw,executed,highest_task=4)
        with tempfile.TemporaryDirectory() as work:
            clock=Path(work)/"opening.tsv"
            clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
        bindings=[3,5,7,3,2,5,4]
        target=2*slot+1
        ops=sum(map(len,frames.values()))
        require(state["completed"] and state["instructions"]==executed and ticks>=17 and
                state["dispatch_update"]==17 and state["yields"]==19 and
                state["async_starts"]==[2,3,3] and state["queued_tasks"]==0 and
                stack_events(state)==frames and ops==(336 if linked else 334) and
                frames[16][-7:]==[("POP",i) for i in bindings] and
                frames[17][-13:]==[("POP",i) for i in [3,5,7,2,4,6,*bindings]] and
                state.get("placement105_links",[])==([[7,target]] if linked else []),
                "different arguments, schedule, link or release")
        if linked:
            require(frames[16][87:89]==[("POP",target),("POP",7)],"different SYS473 words")
        cells=state["placement105_cells"]
        world_link(world,cells,slot)
        for i,(record,cell,live) in enumerate(zip(records,cells,fields,strict=True),1):
            active=i==3 and linked
            file_link(record,slot if active else 0)
            closed=companion(record,((0,),(21,22)),linked=active)
            if active:
                # The t16 reads precede later changes in the closed files.
                # Compare the two observations without predicting a rate.
                require(0<closed[0]<live[0] and live[1]<closed[1]<bits(1.) and closed[2]==live[2],
                        "different closed peer values")
            else:
                require(closed==live,"unrelated companion changed")
            if i<3:
                require(world_record(world,cell,i)==closed,"different first or second companion")
            else:
                check_peer(world,cell,closed)
        records_by_case.append(records)
        summary.append([number,ops,executed,ticks,slot])
    none,second,first=records_by_case
    require(none[:2]==second[:2]==first[:2] and
            second[2][:-49]==first[2][:-49] and second[2][-48:]==first[2][-48:],
            "link choice changed another field")
    return dict(profile="ci",case_operations_instructions_ticks_target_slot=summary,
                closed_link_verified=True,later_growth_verified=False,worker_bodies_verified=False)


def verify_observers(engine,level,camera,terrain,observed):
    rows,_=calibrate(engine,observed)
    results=[]
    for number,executed,count_events in ((627,618,366),(633,666,402)):
        raw,count=program(link="second",home=581,worker=588,observer=number)
        folder=observed/f"sync{number}/ci"
        with (folder/"marker.chl").open("rb") as stream:
            require(stream.read(len(raw)+1)==raw,"different observer source")
        ticks,frames,_,_=control(engine,observed,number,raw,executed,highest_task=5)
        with tempfile.TemporaryDirectory() as work:
            clock=Path(work)/"opening.tsv"
            clock.write_text("".join(f"{i}\t{v}\n" for i,v in enumerate(rows)),encoding="ascii")
            state=run(engine,"ci",raw,"probe-scene","auto",level,camera,terrain,"--ci-opening",clock,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace")
        require(state["completed"] and state["instructions"]==executed and ticks>=23 and
                state["dispatch_update"]==23 and state["async_starts"]==[2,3,3,4] and
                state["queued_tasks"]==0 and state["wait_updates"]==[6] and stack_events(state)==frames and
                sum(map(len,frames.values()))==count_events and frames[17][:2]==[("POP",3),("PUSH",0,6)] and
                frames[23]==[op for i in (3,5,7) for op in (("POP",i),("POP",1),("PUSH",bits(1.),2))]+
                [("POP",i) for i in (3,5,7)],"different observer clock or releases")
        for key,value in ((32,bits(1.)),(35,0)):
            desired=[[3,value],[5,value]] if number==633 else []
            require(state.get(f"placement105_property{key}",[])==desired,"different member settings")
        results.append([number,count_events,executed,ticks])
    return dict(profile="ci",case_operations_instructions_ticks=results,
                waiting_group_verified=True,campaign_wake_verified=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--observers",action="store_true")
    args=vars(parser.parse_args())
    check=verify_observers if args.pop("observers") else verify
    print(json.dumps(check(**args)))
