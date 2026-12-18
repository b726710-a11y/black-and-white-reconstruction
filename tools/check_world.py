"""Offline acceptance checks using only synthetic level, pose, world and task data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sdk.markers import PROFILES, words
from sdk.profile import WORLDS
from tools.check_level import level_bytes
from tools import world_probe, dispatch_probe, bindings_probe
from tools.start_events import require
from tools.property_probe import bits


def world(profile, *, boost=0., other=1., duplicate=False, missing=False):
    revision,name=WORLDS[profile]
    raw=bytearray(4)
    for value in (f"$Revision: {revision} $",name):
        raw+=words(len(value)+1)+value.encode("ascii")+b"\0"
    for x,z in [(640.5,640.25),(1320.5,700.75)]:
        raw+=words(int(x*6553.6),int(z*6553.6))+bytes(6)+words(0x821 if profile=="bw120" else 0x86d)
    # Reverse declaration order, with unrelated data between fields.
    for i in ([0] if missing else [0,0 if duplicate else 7]):
        row=bytearray(1476)
        for offset in (0,72,144,216,288,372,444,516,588,660,868,1076,1148,1220,1292,1364):
            struct.pack_into("<I",row,offset,17)
        struct.pack_into("<f",row,244,boost if i==7 else 0.)
        struct.pack_into("<f",row,400,1.25 if i==7 else other)
        struct.pack_into("<I",row,1460,i)
        raw+=b"test"+row
    return bytes(raw)


def sleeper(profile,program,timer):
    data,size=program
    prefix=data if profile=="bw120" else data[:-17]
    slots=words(0) if profile=="bw120" else words(1,2,0)+b"slot\0"
    task=words(1,143,0,0,0,1,timer,1,1)+bytes([0,0,255,255])
    return (prefix+words(0,0,0)+slots+words(1,0)+task+
            words(0,10,10,1,size-2,34,0,1,1,272))


def editor(profile):
    base=profile=="bw120"
    groups,total=(35,556) if base else (37,597)
    data=bytearray(150536 if base else 161200)
    data[:14]=b"LiOnHeAdEDITOR"
    data[40:52]=words(8+groups*452+total*76,2,groups)
    at=52
    for i,n in enumerate((2,total-2)):
        data[at+36:at+40]=words(n)
        at+=452
        for j in range(n):
            data[at+48:at+60]=words(bits(float(i+1)),bits(float(j)),bits(12.5))
            at+=76
    return data


def landscape():
    # One page with a size field and one indexed block at the origin.
    data=bytearray(1052+20+2520)
    data[:5]=words(2)+b"\1"
    data[1036:1040]=words(2520)
    data[1048:1052]=words(1)
    data[1068:1072]=words(4)
    start=1072
    data[start+2312:start+2316]=words(1)
    for u,v,h in ((0,0,10),(0,1,18),(1,0,12),(1,1,25)):
        data[start+8*(u*17+v)+4]=h
    data[start+6]=128
    return data


def exclusion(count,flags=(0,0),priority=36):
    points=words(*(bits(float(i)) for i in range(count*3)))
    state=words(1,1,*flags,bits(45.),bits(123.),count)+points
    header=b"LiOnHeAdcameraexc".ljust(40,b"\0")
    return header+words(len(state)+12,1,0,0)+state[8:]+words(0,priority),state


def check(engine,profile,work):
    plain=PROFILES[profile][0]-7
    level=work/"locuri țară.txt"
    level.write_bytes(level_bytes(profile))
    pose=work/"poziție camera.bin"
    saved=work/"stare completă.sav"
    script=work/"Script copie.sav"
    checks=[]

    def execute(op,source,*args,stop=None):
        state=world_probe.run(engine,profile,source,op,*args,status=3 if stop else 0)
        if stop:
            require(state["stop"]["reason"]==stop,"different execution barrier")
        checks.append(state)
        return state

    def reject(op,source,*args,cause):
        p=subprocess.run([engine,op,profile,*args],input=source,capture_output=True,timeout=6)
        require(p.returncode==2 and not p.stdout and cause.encode() in p.stderr,
                "unexpected rejection "+cause+" "+p.stderr[-140:].decode("utf8","replace"))
        checks.append(cause)

    pair=world_probe.program(profile,level,"town")
    fresh=pair[0]
    saved.write_bytes(world(profile))
    full=execute("probe-world",fresh,"auto",level,saved)
    expected=list(map(bits,(1.25,1.,1.5,1.,1.5,1.,2.25,1.,2.25,1.,.25,1.)))
    require(full["desire_reads"]==expected and full["instructions"]==1173 and
            full["wait_updates"]==[238],"fresh world, timing or set semantics")
    require(full["boost_changes"]==[[7,6,bits(x)] for x in (.25,1.,-1.)],"wrong ID or order")
    execute("probe-level",fresh,"auto",level,stop="desire_base_required")
    execute("probe-world",world_probe.program(profile,level,"slots")[0],"auto",level,saved,
            stop="desire_update_required")
    applied=execute("probe-world",world_probe.program(profile,level,"apply")[0],"auto",level,saved)
    require([row[2] for row in applied["boost_changes"]]==list(map(bits,(-1.,-1.,-.2,-.5,.75,.375))),
            "wrong boost order")
    saved.write_bytes(world(profile,boost=1.))
    script.write_bytes(sleeper(profile,pair,35))
    resumed=execute("probe-world",fresh,"1",level,saved,script)
    require(resumed["instructions"]==901 and resumed["wake_updates"]==207 and
            resumed["desire_reads"]==expected[-4:] and resumed["town_desires"]==full["town_desires"],
            "cold resume differs")
    script.write_bytes(sleeper(profile,pair,242))
    execute("probe-world",fresh,"1",level,saved,script,stop="wake_timer")
    wrong=script.read_bytes()
    script.write_bytes(b"X"+wrong[1:])
    reject("probe-world",fresh,"1",level,saved,script,cause="prefix")
    original=world(profile)
    for data,cause in [
        (original[:-1],"town_tables"),(world(profile,duplicate=True),"town_record"),
        (world(profile,missing=True),"town_tables"),(world(profile,boost=float("nan")),"town_value"),
        (world(profile,other=2.),"town_value"),(world("bw120" if plain else "ci"),"world_header"),
        (original.replace(words(0x86d if plain else 0x821),words(0),1),"town_locations")
    ]:
        saved.write_bytes(data)
        reject("probe-world",fresh,"auto",level,saved,cause=cause)
        require(saved.read_bytes()==data,"input world modified")
    raw=world_probe.program(profile,level,"camera")[0]
    execute("probe-level",raw,"auto",level,"--session=0000,dialogue",stop="camera_initial_required")
    initial=[32.,64.,96.,10.,20.,30.]
    pose.write_bytes(struct.pack("<6f",*initial))
    result=execute("probe-camera",raw,"auto",pose)
    pair1=list(world_probe.POSITION+world_probe.FOCUS)
    pair2=list(world_probe.POSITION_2+world_probe.FOCUS_2)
    require(result["camera_reads"]==list(map(bits,initial*2+pair1*2+pair2))
            and result["camera_pending"]==[0,0] and result["instructions"]==86,"deferred camera state")
    pose.write_bytes(bytes(25))
    reject("probe-camera",raw,"auto",pose,cause="two camera vectors")
    pose.write_bytes(struct.pack("<f",float("inf"))+bytes(20))
    reject("probe-camera",raw,"auto",pose,cause="Invalid initial")
    dispatch=dispatch_probe.program(profile)[0]
    result=execute("probe-entry",dispatch,"auto")
    require(result["async_starts"]==[2,3] and result["instructions"]==115 and
            result["queued_tasks"]==0 and result["dispatch_update"]==3 and
            result["x_words"]==[bits(x)-n for x,n in zip((510.,511.,512.,520.,530.,513.,523.),
                                                        (0,3,1,0,0,2,2))],"dispatch order")
    bad=dispatch.replace(words(2,plain,2,bits(20.)),words(2,plain,2,bits(19.)),1)
    execute("probe-entry",bad,"auto",stop="zone_radius")
    result=execute("probe-entry",dispatch_probe.arguments(profile)[0],"auto")
    require(result["instructions"]==461 and result["valid_reads"]==[0]+[1]*11 and
            result["async_starts"]==[2]*11 and len(result["position_words"])==33,"argument frames")
    guarded=dispatch_probe.guarded(profile)[0]
    result=execute("probe-entry",guarded,"auto")
    require(result["instructions"]==499 and result["guard_retries"]==2 and
            result["async_starts"]==[2]*11+[3,4] and result["dispatch_update"]==4 and
            result["valid_reads"]==[0]*3+[1]*12 and not result["queued_tasks"],"guard scheduling")
    wrong=guarded.replace(words(23,plain,4,0),words(23,plain,3,0),1)
    execute("probe-entry",wrong,"auto",stop="valid_object_required")
    # One extra reserved entry is only accepted for the observed finished CHL 8 shape.
    if plain:
        args=dispatch_probe.arguments(profile)[0]
        pair=args[:-17]+words(0,0,0,2,2,0)+b"Null variable\0"+words(2,0)+b"slot\0"
        script.write_bytes(pair+words(0,42,0,12,2,461))
        p=subprocess.run([engine,"rebuild-save",profile,script],input=args,timeout=6,
                         check=True,capture_output=True)
        require(p.stdout==script.read_bytes(),"reserved pair round trip")
        checks.append("reserved_pair")
        script.write_bytes(script.read_bytes().replace(b"Null variable",b"Null variablX"))
        reject("inspect-save",args,script,cause="saved_globals")
    camera=work/"repere scenă.edt"
    ground=work/"teren local.lnd"
    scene="--session=0000,dialogue"
    args=("auto",level,camera,ground,scene)
    total=597 if plain else 556
    src=bindings_probe.program(profile,bookmarks=(1,2,total-1),focus_only=True)[0]
    camera.write_bytes(editor(profile))
    ground.write_bytes(landscape())
    result=execute("probe-scene",src,*args)
    coords=[1.,1.,12.5,2.,0.,12.5,2.,float(total-3),12.5]
    require(result["focus_count"]==total and result["focus_words"]==list(map(
        bits,coords+coords[6:]+coords[3:6]+coords[:3])),"focus block traversal")
    bad=bindings_probe.program(profile,bookmarks=(total,),focus_only=True)[0]
    execute("probe-scene",bad,*args,stop="focus_index")
    for start,val,cause in ((40,0,"camera_block"),(48,2,"camera_groups"),
                            (88,0xffffffff,"camera_rows"),(552,0x7fc00000,"camera_focus")):
        data=editor(profile)
        data[start:start+4]=words(val)
        camera.write_bytes(data)
        reject("probe-scene",src,*args,cause=cause)
    for data in (editor(profile)[:-1],editor("bw120" if plain else "ci")):
        camera.write_bytes(data)
        reject("probe-scene",src,*args,cause="camera_bytes")
    camera.write_bytes(editor(profile))
    for start,val,cause in ((1036,11,"terrain_stride"),(1068,0xffffffff,"terrain_page_size"),
                            (4,2,"terrain_directory"),(1072+2324,32,"terrain_origin")):
        data=landscape()
        data[start:start+4]=words(val)
        ground.write_bytes(data)
        reject("probe-scene",src,*args,cause=cause)
    ground.write_bytes(landscape()[:-1])
    reject("probe-scene",src,*args,cause="terrain_blocks")
    ground.write_bytes(landscape())
    if plain:
        ref=bindings_probe.program(profile)[0]
        observation=execute("probe-entry",ref,"auto")
        require(observation["object_globals"]==[[1,2],[2,3],[3,1]] and
                observation["valid_reads"]==[1]*6,"offset globals")
        for idx in (0.,1.5,4.,float("nan")):
            invalid=ref.replace(words(2,1,7,bits(3.)),words(2,1,7,bits(idx)),1)
            execute("probe-entry",invalid,"auto",stop="reference_index")
        invalid=ref.replace(words(32,2,7,0),words(32,2,7,1),1)
        execute("probe-entry",invalid,"auto",stop="reference_context")
        empty=bindings_probe.program(profile,player=True)[0]
        execute("probe-scene",empty,*args,stop="unbound_sys")
        result=execute("probe-scene",empty,*args[:-1],scene+",empty-player")
        require(result["valid_reads"]==[0]*6 and result["position_words"]==[0]*18,"empty player")
        other=empty.replace(words(2,1,2,bits(1.)),words(2,1,2,bits(2.)),1)
        execute("probe-scene",other,*args[:-1],scene+",empty-player",stop="unverified_player")
        from tools import profile_probe
        missing=scene+",empty-player,no-import"
        for alternate,point in [(False,[614.25,18.75,745.5]),(True,[645.,13.,765.])]:
            control,total=profile_probe.program(profile,alternate)
            execute("probe-scene",control,*args[:-1],scene+",empty-player",stop="unbound_sys")
            state=execute("probe-scene",control,*args[:-1],missing)
            require(state["missing_import_at"]==list(map(bits,point)) and state["valid_reads"]==[0]*6
                    and state["empty_player_reads"]==6 and state["instructions"]==total==45,
                    "empty profile request or post-request lookups")
        reject("probe-scene",control,*args[:-1],scene+",no-import",cause="session flags")
        bad=control.replace(words(2,1,2,bits(645.)),words(2,1,2,bits(-1.)),1)
        execute("probe-scene",bad,*args[:-1],missing,stop="import_coordinates")
    else:
        samples=((0.,26.,0.),(5.125,2.,4.88),(0.,19.,0.))
        placed=bindings_probe.program(profile,(49,53,52),sample_points=samples)[0]
        result=execute("probe-scene",placed,*args)
        rise=struct.unpack("<f",struct.pack("<f",.67))[0]
        require(result["grounded_subtypes"]==[49,53,52] and result["flock_handles"]==[4] and
                result["position_words"][1::3]==[bits(10*rise),bits(3809/256*rise),bits(10*rise)]*2,
                "height rounding, split or duplicate reads")
        execute("probe-level",placed,"auto",level,scene,stop="unsupported_object")
        invalid=bindings_probe.program(profile,(50,))[0]
        execute("probe-scene",invalid,*args,stop="unsupported_object")
        reject("probe-scene",placed,*args[:-1],scene+",empty-player",cause="session flags")
        def search(offset,stop=None):
            data=bindings_probe.program(profile,searches=((704.25+offset,0.,686.5),),locate=False)[0]
            return execute("probe-scene",data,*args,stop=stop)
        require(search(1.5)["abode_towns"]==[7],"isolated abode")
        search(1.51,"unverified_abode_extent")
        timers=bindings_probe.program(profile,timers=True)[0]
        require(execute("probe-scene",timers,*args)["timer_reads"]==[0]*6+[0,bits(.1)]*3,
                "unexpected zero-timer age")
        later=timers.replace(words(2,0,2,0),words(2,0,2,bits(1.)),1)
        execute("probe-scene",later,*args,stop="unsupported_duration")
        calc=bindings_probe.program(profile,arithmetic=True)[0]
        result=execute("probe-scene",calc,*args)
        require(result["position_words"][1::3]==list(map(bits,(24.5,21.5,16.,8.,48.,3.))),
                "vector or scalar order")
        divisor=calc.rfind(words(2,0,2,bits(4.)))
        execute("probe-scene",calc[:divisor+12]+words(0)+calc[divisor+16:],*args,stop="division_by_zero")
        import tools.mobile_probe as mobile
        candidate=b'CREATE_MOBILE_STATIC("980.00,1200.00", 52, 0.000000, 0.000000, 5.000000, 0.000000, 1.000000)\n'
        base=level.read_bytes()
        level.write_bytes(base+candidate)
        trace=work/"request.json"
        stop=dict(op=5,operand=51,reason="unsupported_search_type")
        stack=[[1,8],[1,52],[3,bits(980.5)],[3,bits(2.)],[3,bits(1200.)],[2,bits(30.)],[6,0]]
        trace.write_text(json.dumps(dict(profile="bw120",completed=False,stop=stop,stack=stack)))
        query,n=mobile.program(level,trace)
        near=execute("probe-scene",query,*args)
        hits=[1,2,3,4,0,5,6,0,7,8,0,9,0,10]
        require(near["mobile_handles"]==hits and near["instructions"]==n and
                near["position_words"]==[v for h in hits for v in
                    ([bits(980.),0,bits(1200.)] if h else [0,0,0])],"mobile lookup or handle mismatch")
        for pair in ("00","01","10","11"):
            controls,n=mobile.program(level,trace,pair)
            policy=execute("probe-scene",controls,*args)
            first,last=map(int,pair)
            require(policy["mobile_settings"]==[first,last] and
                    policy["mobile_commands"]==[[169,1,first],[168,2,last]] and
                    policy["instructions"]==n,"mobile policy or alias order")
        miss=controls.replace(words(2,0,2,bits(980.5)),words(2,0,2,bits(1015.)),1)
        execute("probe-scene",miss,*args,stop="mobile_required")
        invalid=controls.replace(words(2,0,6,1),words(2,0,1,1),1)
        execute("probe-scene",invalid,*args,stop="mobile_setting")
        edge=query.replace(words(2,0,2,bits(980.5)),words(2,0,2,bits(1010.)),1)
        execute("probe-scene",edge,*args,stop="mobile_edge")
        execute("probe-level",query,"auto",level,scene,stop="unsupported_search_type")
        center=words(98*65536,120*65536)
        def image(flag):
            return world(profile)+center+bytes(4)+bytes((3,flag))+words(0x75d)+center+words(0,0x2d0)
        from tools import bookmark_probe
        from tools import zone_probe
        alpha=work/"Near.exc"
        beta=work/"Remote.exc"
        a,near_state=exclusion(20)
        b,far_state=exclusion(23,(1,1),40)
        alpha.write_bytes(a)
        beta.write_bytes(b)
        zones,n=zone_probe.program(profile,["near.EXC","Remote.exc","NEAR.exc"])
        execute("probe-scene",zones,*args,stop="zone_input_required")
        for order in [(alpha,beta),(beta,alpha)]:
            result=execute("probe-zone",zones,*args[:-1],*order,scene)
            require(result["zone_words"]==list(struct.unpack("<67I",near_state))
                    and result["zone_counts"]==[20,23,20] and result["instructions"]==n,
                    "zone replacement or explicit inputs differ")
        require(alpha.read_bytes()==a and beta.read_bytes()==b,"zone input changed")
        partial=execute("probe-zone",zones,*args[:-1],alpha,scene,stop="zone_input_required")
        require(partial["zone_counts"]==[20],"failed command replaced a previous zone")
        reject("probe-zone",zones,*args[:-1],alpha,alpha,scene,cause="zone_duplicate")
        for key in [b"../a.exc",b"ne/r.exc",b"near.exe",b"near:exc",b"ne\0r.exc"]:
            bad=zones.replace(b"near.EXC",key)
            execute("probe-zone",bad,*args[:-1],alpha,beta,scene,stop="zone_name")
        for off in (7,0xffffffff):
            bad=zones.replace(words(2,0,1,6,3),words(2,0,1,off,3),1)
            execute("probe-zone",bad,*args[:-1],alpha,beta,scene,stop="zone_name")
        bad=zones.replace(words(2,0,1,6,3),words(2,0,2,6,3),1)
        execute("probe-zone",bad,*args[:-1],alpha,beta,scene,stop="zone_operand")
        for at,val,cause in ((0,0,"zone_header"),(40,0,"zone_block"),(44,0,"zone_version"),
                             (56,2,"zone_flag"),(68,bits(501.),"zone_component"),
                             (72,1025,"zone_points"),(72,21,"zone_size"),
                             (76,bits(float("nan")),"zone_component"),(80,bits(-1.),"zone_component"),
                             (len(a)-8,1,"zone_objects"),(len(a)-4,24,"zone_stride")):
            alpha.write_bytes(a[:at]+words(val)+a[at+4:])
            reject("probe-zone",zones,*args[:-1],alpha,beta,scene,cause=cause)
        alpha.write_bytes(a[:-1])
        reject("probe-zone",zones,*args[:-1],alpha,beta,scene,cause="zone_block")
        alpha.write_bytes(a+bytes(12372))
        reject("probe-zone",zones,*args[:-1],alpha,beta,scene,cause="zone_bytes")
        alpha.write_bytes(a)
        read_only,_=bookmark_probe.program(profile,())
        record=words(1)+far_state+words(0,40,447)
        saved.write_bytes(image(144)+record)
        restored=execute("probe-scene",read_only,*args[:-1],saved,scene)
        require(restored["zone_restored"] and restored["zone_counts"]==[] and
                restored["zone_words"]==list(struct.unpack("<76I",far_state)),
                "saved active zone was lost or recomputed")
        for candidate_zone,cause in ((record*2,"zone_ambiguous"),(words(0,40,447)*65,"zone_candidates"),
                                    (record[:12]+words(5)+record[16:],"zone_flag")):
            saved.write_bytes(image(144)+candidate_zone)
            reject("probe-scene",read_only,*args[:-1],saved,scene,cause=cause)
        saved.write_bytes(image(129)+record)
        reject("probe-scene",read_only,*args[:-1],saved,scene,cause="mobile_flags")
        def inspect():
            raw=saved.read_bytes()
            proc=subprocess.run([engine,"inspect-scene",profile,level,saved],input=b"",
                                capture_output=True,check=True,timeout=6)
            report=json.loads(proc.stdout)
            require(report["profile"]==profile and not report["executed"] and not report["world_loaded"]
                    and not report["mobile_checked"] and saved.read_bytes()==raw,"world inspection scope")
            checks.append(report)
            return report
        require(inspect()["zone_words"]==restored["zone_words"],"zone depends on mobile object")
        saved.write_bytes(world(profile)+record[:-1])
        require(not inspect()["zone_words"],"invented zone from truncated input")
        saved.write_bytes(world("ci")+record)
        reject("inspect-scene",b"",level,saved,cause="world_header")
        from tools import flock_probe
        for reverse in [False,True]:
            control,total=flock_probe.program(profile,reverse)
            settings=[2,1,1] if reverse else [1,2,2]
            got=execute("probe-scene",control,*args)
            require(got["flock_commands"]==[[i+1,x,x+2,0] for i,x in enumerate(settings)]
                    and got["flock_settings"]==got["flock_commands"]
                    and got["instructions"]==total==39,"flock command fields")
        for kind,num,cause in [(1,0,"flock_properties"),(2,bits(1.),"flock_setting")]:
            broken=control.replace(words(2,0,2,0,12),words(2,0,kind,num,12),1)
            execute("probe-scene",broken,*args,stop=cause)
        def group(x):
            point=words(x,1000,bits(12.5))
            return (point+bytes(2)+words(0xffffffff,1007,0,0xffffffff,0xffffffff)+bytes(24)+
                    words(3+(1<<16))+bytes(12)+point*2+words(43,0,0,0))
        saved.write_bytes(world(profile)+group(100)+group(25))
        require(inspect()["empty_flocks"]==[[x,1000,bits(12.5),1,3,0] for x in (100,25)],
                "saved field order or identity")
        for broken,cause in ((group(10)*2,"flock_duplicate"),(group(10)[:-1],"flock_record"),
                             (group(10)[:58]+words(0)+group(10)[62:],"flock_setting"),
                             (group(10)[:74]+group(20)[74:],"flock_position")):
            saved.write_bytes(world(profile)+broken)
            reject("inspect-scene",b"",level,saved,cause=cause)
        from tools import resident_probe
        keys=[[3,16],[3,8],[1,8],[2,8]]
        for variant,values in [(False,[8.,.7,.9,1.]),(True,[6.,1.,.75,.875])]:
            control,total=resident_probe.program(profile,variant)
            got=execute("probe-scene",control,*args)
            expected=[key+[bits(value)] for key,value in zip(keys,values)]
            require(got["resident_writes"]==expected and got["resident_reads"]==expected*2
                    and got["instructions"]==total==102 and got["discarded_initial_reads"]==keys,
                    "property writes, immediate observations or next update")
        for replacement in [words(3,1,2,1),words(3,0,1,1),words(23,0,2,0)]:
            consumed=control.replace(words(3,0,1,0,38),replacement+words(38),1)
            execute("probe-scene",consumed,*args,stop="resident_initial_required")
        for value in (float("inf"),5.,6.5):
            broken=control.replace(words(2,0,2,bits(6.)),words(2,0,2,bits(value)),1)
            execute("probe-scene",broken,*args,stop="resident_property_range")
        from tools import day_probe
        prefix=[bits(8.),bits(12.),bits(16.),bits(20.)+4,bits(6.5),bits(7.3)-1]
        for variant in (False,True):
            control,total=day_probe.program(profile,variant)
            got=execute("probe-scene",control,*args)
            tail=[bits(12.)+v for v in (0,0,521,1042)] if variant else [bits(7.3)-1]*4
            require(got["day_reads"]==prefix+tail and got["day_running"]==int(variant)
                    and got["instructions"]==total==46,"time conversion or tick order")
        for value in (-1.,24.,float("nan")):
            broken=control.replace(words(2,0,2,bits(8.)),words(2,0,2,bits(value)),1)
            execute("probe-scene",broken,*args,stop="day_hour")
        missing=control.replace(words(5,0,0,112),words(5,0,0,113),1)
        execute("probe-scene",missing,*args,stop="day_initial_required")
        for enabled in (0,1):
            clock=words(bits(1.),bits(1.),bits(12.),bits(1700.),bits(.07),bits(.083),bits(enabled),18,0,1)
            saved.write_bytes(world(profile)+clock)
            got=inspect()
            require(got["day_internal"]==got["day_reading"]==bits(12.) and
                    got["day_running"]==enabled,"saved day setting")
        for raw,cause in ((clock*2,"day_duplicate"),(clock[:8]+words(bits(25.))+clock[12:],"day_hour"),
                          (clock[:24]+words(bits(.5))+clock[28:],"day_rate")):
            saved.write_bytes(world(profile)+raw)
            reject("inspect-scene",b"",level,saved,cause=cause)
        def tail(visible):
            return (bytes(11*41)+words(0xffffffff,0,visible)+words(bits(1.))*8+bytes(24)+
                    words(bits(20.),bits(3.),bits(10.))+bytes(32)+words(256)*5+bytes(57))
        for order,visible in [((14,15),0),((15,14),1)]:
            request,n=bookmark_probe.program(profile,order)
            actual=execute("probe-scene",request,*args)
            require(actual["instructions"]==n==44 and actual["bookmark_commands"]==list(order)
                    and actual["bookmark_queries"]==[14,15]*5 and actual["bookmark_visible"]==visible
                    and actual["bookmark_results"]==[1]*10,
                    "bookmark order or visibility")
            data=image(144)+tail(visible)
            saved.write_bytes(data)
            restored=execute("probe-scene",read_only,*args[:-1],saved,scene)
            require(restored["bookmark_visible"]==restored["restored_bookmark_visible"]==visible and
                    not restored["bookmark_commands"] and restored["bookmark_queries"]==[14,15] and
                    saved.read_bytes()==data,"query changed saved visibility")
        for off in (-1,-127,-640):
            changed=bytearray(data)
            changed[off]^=128
            saved.write_bytes(changed)
            require("bookmark_visible" not in execute("probe-scene",read_only,*args[:-1],saved,scene),
                    "invented visibility for unknown trailer")
        saved.write_bytes(image(128)+tail(2))
        reject("probe-scene",read_only,*args[:-1],saved,scene,cause="bookmark_visible")
        execute("probe-level",request,"auto",level,scene,stop="unbound_sys")
        for kind,key,reason in ((2,14,"bookmark_operand"),(1,13,"unverified_special")):
            wrong=request.replace(words(2,0,1,14),words(2,0,kind,key),1)
            execute("probe-scene",wrong,*args,stop=reason)
        wrong=request.replace(words(2,0,1,15,9),words(2,0,1,16,9),1)
        execute("probe-scene",wrong,*args,stop="unverified_special")
        for flag,expected in ((128,[1,1]),(144,[1,0]),(160,[0,1]),(176,[0,0])):
            saved.write_bytes(image(flag))
            state=execute("probe-scene",query,*args[:-1],saved,scene)
            require(state["mobile_settings"]==expected and state["restored_mobile_byte"]==flag
                    and not state["mobile_commands"] and saved.read_bytes()==image(flag),
                    "independent mobile setting recovery")
        for data,cause in ((image(128)[:-1],"mobile_record"),(image(129),"mobile_flags"),
                           (image(128)+center,"mobile_coordinates"),(world(profile),"mobile_coordinates"),
                           (world("ci"),"world_header")):
            saved.write_bytes(data)
            reject("probe-scene",query,*args[:-1],saved,scene,cause=cause)
            require(saved.read_bytes()==data,"modified rejected input")
        level.write_bytes(base+candidate*2)
        execute("probe-scene",query,*args,stop="mobile_unique_required")
        level.write_bytes(base+candidate.replace(b"1.000000)",b"2.000000)"))
        execute("probe-scene",query,*args,stop="mobile_transform")
        level.write_bytes(base+candidate[:-5])
        reject("probe-scene",query,*args,cause="level_line")
        level.write_bytes(base)
        execute("probe-scene",query,*args,stop="mobile_unique_required")
    require(camera.read_bytes()==editor(profile) and ground.read_bytes()==landscape(),"modified scene input")
    digest=sha256(json.dumps(checks,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return dict(profile=profile,probes=len(checks),sha256=digest)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        print(json.dumps([check(args.engine.resolve(),pr,Path(work)) for pr in PROFILES]))
