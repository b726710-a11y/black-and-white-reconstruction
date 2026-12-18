"""CHL 8 companion waits. Generate own programs or verify closed private runs."""
from pathlib import Path
import argparse
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import struct
from sdk.markers import words
from tools.ci_relative_creature_probe import program as compose
from tools.ci_relative_values_probe import CHANGES
from tools.bookmark_probe import checked_slot
from tools.ci_action_probe import program as baseline
from tools.ci_distance_probe import CASES, program as distances
from tools.ci_prefix_probe import stack_events
from tools.property_probe import bits, snapshot
from tools.start_events import parse_host_frames, require
from tools.world_probe import run

RUNS = {519:"paired",520:"idle",521:"join",522:"twice"}
VARIANTS = {"paired":None,"idle":0,"join":1,"twice":2,"three":3,"four":4}
# Inert SYS22 signatures already observed independently in sync492.
TAGS = dict(slow_begin=7,slow_end=9,fast_begin=10,fast_one=12,fast_two=13,
            fast_end=14,peer_start=15,peer_done=16,wrong=17)


def setup(radius=None):
    return compose(413,samples=1,relative_changes=CHANGES,switches=(1,),
                   delayed_settings=((498,0),(496,1,1)),control=4,
                   target=(601.75,23.,778.25),action=189,reads=(0,),pause=1.,
                   create_in_child=True,nested_settings=True,peers=(3,2),receivers=2,
                   guard_keys=(1,32,35),guard_delay=3.,refresh=True,move=(777.5,53.,740.),
                   follower_radius=radius)


def relative_wait():
    """Unmarked three-wait control with two distinct companion queries."""
    raw,size=setup(8.)
    head=b"LHVM"+words(8,3)+b"result\0item\0point\0"
    require(raw.startswith(head+words(size)),"changed paired control")
    body=len(head)+4
    code=[op[:4] for op in struct.iter_unpack("<5I",raw[body:body+20*size])]
    at=max(i for i,op in enumerate(code) if op[0]==21)+2
    require(code[at:at+1]==[(25,1,1,0)] and code[at-3:at]==[
        (2,1,2,bits(.1)),(21,1,2,0),(1,1,1,at-3)],"changed final watch")
    extra=[]
    def ref(slot):
        return (2,2,7,bits(float(slot)))
    def pause():
        extra.extend([(2,1,2,bits(.1)),(21,1,2,0),(1,1,1,at+len(extra))])
    # Null local followed by two independent scalar reads. Skip a harmless
    # read unless the condition unexpectedly succeeds.
    extra.extend([ref(4),(23,1,4,0),(5,1,0,249)])
    for _ in range(2):
        extra.extend([ref(4),(2,1,2,bits(1.)),(14,1,2,0),(12,1,1,0)])
    extra.extend([(1,2,1,at+len(extra)+4),ref(2),(5,1,0,249),(3,1,1,0)])
    pause()
    # Read the held relative. The unexpected true branch uses only
    # an independent position query, never a request to change the scene.
    base=at+len(extra)
    extra.extend([ref(2),(23,1,4,0),(5,1,0,249),(1,2,1,base+14),
                  ref(2),(5,1,0,163),(1,2,1,base+13),ref(2),(5,1,0,20),
                  (3,1,3,0),(3,1,3,0),(3,1,3,0),(20,2,1,base+13),(20,2,1,base+14)])
    pause()
    for i,(op,mode,kind,value) in enumerate(code):
        if op in (1,20,22) and value>=at:
            code[i]=(op,mode,kind,value+len(extra))
    code[at:at]=extra
    return head+words(len(code))+b"".join(words(*op,i+1) for i,op in enumerate(code))+raw[body+20*size:],len(code)


def program(variant):
    require(variant in VARIANTS,"bad CI clock variant")
    extra=VARIANTS[variant]
    # Only the setup from our own synthetic control is retained. The final
    # two observers are authored below and do not load commercial scripts.
    data,n=setup()
    header=b"LHVM"+words(8,3)+b"result\0item\0point\0"
    require(data.startswith(header+words(n)),"unexpected synthetic globals")
    start=len(header)+4
    at=start+20*n
    require(data[at:at+12]==words(1,1,9),"unexpected synthetic autorun")
    p=data.index(b"Watch0\0probe.txt\0",at)
    table=bytearray(data[at+12:p])
    first=b"Watch0\0probe.txt\0"+words(1,0,1)+b"held\0"
    last=b"Watch1\0probe.txt\0"+words(1,3,1)+b"flag\0"
    a,=struct.unpack_from("<I",data,p+len(first))
    b,=struct.unpack_from("<I",data,p+len(first)+12+len(last))
    old=first+words(a,1,8)+last+words(b,0,9)
    require(data[p:p+len(old)]==old and 0<a<b<n,"unexpected synthetic observers")
    tail=data[p+len(old):]
    code=[data[i:i+20] for i in range(start,start+20*a,20)]
    def emit(op,kind,value=0,mode=1):
        code.append(words(op,mode,kind,value,len(code)+1))
        return len(code)-1
    def close(at):
        emit(25,1)
        emit(20,1,len(code)+2,2)
        code[at]=words(22,1,1,len(code),at+1)
        emit(27,1)
    def ref(slot):
        emit(2,7,bits(float(slot)),2)
    def branch():
        return emit(1,1,0,2)
    def target(at):
        code[at]=words(1,2,1,len(code),at+1)
    def signal(tag):
        p,q=CASES[492][TAGS[tag]]
        for x in p+q:
            emit(2,2,bits(x))
            emit(23,3)
        emit(5,0,22)
        emit(3,2)
    def pause(seconds):
        at=emit(2,2,bits(seconds))
        emit(21,2)
        emit(1,1,at)
    def valid(slot):
        ref(slot)
        emit(23,4)
        emit(5,0,249)
        return branch()
    table+=first+words(len(code),1,8)
    outer=emit(22,1)
    emit(3,2,1,2)
    emit(25,1,0,2)
    inner=emit(22,1)
    skip=valid(1)
    for key,comparison,threshold in ((1,19,1.),(32,19,1.),(35,18,0.)):
        emit(2,1,key)
        ref(1)
        emit(5,0,18)
        emit(2,2,bits(threshold))
        emit(comparison,2)
        ok=branch()
        signal("wrong")
        target(ok)
    signal("slow_begin")
    pause(3.)
    signal("slow_end")
    target(skip)
    close(inner)
    close(outer)
    emit(0,0,0,0)
    table+=last+words(len(code),0,9)
    outer=emit(22,1)
    if extra is not None:
        emit(24,1,10,2)
    emit(25,1,0,2)
    inner=emit(22,1)
    emit(2,2)
    emit(2,2)
    emit(14,2)
    skip=branch()
    bound=valid(1)
    ref(1)
    emit(5,0,163)
    for slot in (1,3):
        ref(slot)
        emit(5,0,20)
    emit(5,0,22)
    emit(2,2,bits(8.))
    emit(19,2)
    emit(12,1)
    ok=branch()
    signal("wrong")
    target(ok)
    emit(20,1,len(code)+1,2)
    target(bound)
    signal("fast_begin")
    pause(.1)
    signal("fast_one")
    emit(2,6,0)
    ok=branch()
    signal("wrong")
    target(ok)
    pause(.1)
    signal("fast_two")
    bound=valid(2)
    ref(2)
    emit(5,0,163)
    ok=branch()
    signal("wrong")
    target(ok)
    target(bound)
    pause(.1)
    signal("fast_end")
    target(skip)
    close(inner)
    close(outer)
    emit(0,0,0,0)
    if extra is not None:
        table+=b"Peer\0clock.txt\0"+words(1,3,0,len(code),0,10)
        outer=emit(22,1)
        emit(25,1,0,2)
        signal("peer_start")
        # Same number of host turns for an idle peer and a returning caller.
        for i in range(4 if extra>2 else 2):
            if i<extra: emit(24,1,11)
            else: emit(25,1,0,2)
        signal("peer_done")
        close(outer)
        emit(0,0,0,0)
        table+=b"Return\0clock.txt\0"+words(1,3,0,len(code),0,11)
        outer=emit(22,1)
        close(outer)
        emit(0,0,0,0)
    return (header+words(len(code))+b"".join(code)+words(1,1,9 if extra is None else 11)
            +bytes(table)+tail),len(code)


def closed(engine, observed, number, source, highest):
    folder = observed / f"sync{number}" / "ci"
    with (folder / "first.log").open("rb") as stream:
        event, frames, pushes = parse_host_frames(stream)
    saved = snapshot("ci", folder, engine, source, "first")
    checked_slot(folder, "first", "ci", player="_T_e_s_t")
    require(saved["profile"] == "ci" and saved["executed"] is False and
            saved["program_prefix_matched"] and saved["state_roundtrip"] and
            saved["tasks"] == [] and saved["highest_task"] == highest and
            saved["ticks"] == event["updates"] and
            saved.get("pending_global_floats", 0) == len(pushes),
            f"different CI clock exit state {number}")
    return frames, saved


def signatures(frames):
    """Use complete operand/result sequences from the distance control."""
    require(list(frames) == [2] and len(frames[2]) == 7 * len(CASES[492]),
            "missing distance control")
    tags = {}
    for name, i in TAGS.items():
        p, q = CASES[492][i]
        row = frames[2][7*i:7*i+7]
        require(row[:-1] == [("POP", bits(x)) for x in reversed(p+q)] and
                row[-1][::2] == ("PUSH", 2), "unexpected timing signal")
        tags[name] = row
    require(len({tuple(seq) for seq in tags.values()}) == len(tags), "duplicate timing signal")
    return tags


def compare(variant, frames, prefix, secondary, tags):
    """Measure only the selected schedule, including every external signature."""
    extra = VARIANTS[variant]
    start = max(prefix)
    ticks = sorted(t for t in frames if t >= start)
    extended = extra in (3,4)
    require(len(ticks) == 5+int(extended) and ticks[0] == start, "missing or extra active update")
    # Before A sleeps it validates a handle and reads three fields. B then
    # checks fire and distance. Keep both sides of the interleaving intact.
    before = prefix[start]
    require(len(before) == 30 and before[:2] == [("POP", secondary), ("PUSH", 1, 6)],
            "unexpected pre-sleep prefix")
    expected = dict(prefix)
    expected[start] = before[:11] + tags["slow_begin"] + before[11:] + tags["fast_begin"]
    expected[ticks[1]] = tags["fast_one"]
    expected[ticks[2]] = tags["fast_two"] + [
        ("POP", secondary), ("PUSH", 1, 6), ("POP", secondary), ("PUSH", 0, 6)]
    expected[ticks[3]] = tags["fast_end"]
    expected[ticks[-1]] = tags["slow_end"] + [("POP", secondary)]
    if extra is not None:
        expected[start] += tags["peer_start"]
        if extended:
            require(ticks[4]==start+4,"different peer completion")
            expected[ticks[4]]=tags["peer_done"]
        else:
            expected[ticks[2]] += tags["peer_done"]
    require(frames == expected, f"different timing signal or host operations {variant}")
    short = [b-a for a, b in zip(ticks, ticks[1:4])]
    long = ticks[-1] - start
    # Count the fast observer, the optional peer and any immediate
    # callees that complete during the longer wait.
    require(short == [1, 1, 1] and long == 30 - 1 - int(extra is not None) - (extra or 0),
            f"different wait interval {variant}")
    return short, long


def instructions(variant, size, overhead, short, long):
    """Reconcile the exit count independently of the number of host words."""
    # The unmodified setup's dynamic overhead comes from case 518. The
    # observers skip six error signals (14 instructions each) and two inner
    # ITEREXCEPTs. A sleep retry repeats PUSH, SLEEP, JZ and both handlers.
    count = size + overhead - 6*14 - 2 + 5*(sum(short) + long)
    extra = VARIANTS[variant]
    if extra is not None:
        # The helper body is declared once and executes four instructions
        # per invocation. The peer revisits its handler two or four times.
        count += -5 + (4 if extra>2 else 2) + 4*extra
    return count


def verify(engine, level, camera, terrain, observed, relative=False, more_returns=False):
    def scene(raw, markers=True, *, status=0):
        session = "--session=0000,dialogue,empty-player,no-import,waits,trace"
        return run(engine, "ci", raw, "probe-scene", "auto", level, camera, terrain,
                   session + (",markers" if markers else ""), status=status)

    def reference(number, raw, highest):
        frames, saved = closed(engine, observed, number, raw, highest)
        state = scene(raw, number != 492)
        require(stack_events(state) == frames and saved["instructions"] == state["instructions"],
                f"different local reference {number}")
        return frames, saved

    tags = signatures(reference(492, distances(492)[0], 1)[0])
    raw, n = baseline(518)
    _, saved = reference(518, raw, 12)
    overhead = saved["instructions"] - n

    # A separate, unmarked local control supplies the initial operands.
    # No timing or query result from the journal enters the simulation.
    unmarked, unmarked_size = setup(8.)
    state = scene(unmarked, status=3)
    prefix = stack_events(state)
    require(state["stop"]["reason"] == "follower_clock_required" and
            state["stop"]["op"] == 21 and max(prefix) == state["dispatch_update"] == 14 and
            state["relative_handle"] != state["assigned_handle"], "unexpected control stop")
    rows = []
    intervals = []
    schedules=RUNS | ({672:"three",673:"four"} if more_returns else {})
    for number, variant in schedules.items():
        raw, size = program(variant)
        extra = VARIANTS[variant]
        highest = 12 + int(extra is not None) + (extra or 0)
        frames, saved = closed(engine, observed, number, raw, highest)
        short, long = compare(variant, frames, prefix, state["relative_handle"], tags)
        count = instructions(variant, size, overhead, short, long)
        require(saved["instructions"] == count, f"different instruction count {number}")
        rows.append([number, sum(map(len, frames.values())), count])
        intervals.append([number, short, long])
    # 523 removes all timing signals and ends B after its first short
    # wait. Only the release of A's reference is visible after the prefix.
    # Use the measured intervals from 519, then compare the independent
    # instruction count. Two skipped branch instructions and two unused
    # inner handlers remain in the static size of this program.
    _, short, long = intervals[0]
    release = max(prefix) + long
    frames, saved = closed(engine, observed, 523, unmarked, 12)
    count = unmarked_size + overhead - 4 + 5*(short[0]+long)
    require(frames == {**prefix, release: [("POP", state["relative_handle"])]} and
            saved["instructions"] == count, "different unmarked release or retry count")
    rows.append([523, sum(map(len, frames.values())), count])
    if relative:
        # Keep the no-signal prefix and the late release of the sibling.
        # The two extra waits skip three and six instructions respectively.
        raw, size = relative_wait()
        observed_frames, saved = closed(engine, observed, 595, raw, 12)
        held = state["relative_handle"]
        second = max(prefix) + short[0]
        third = second + short[1]
        expected = {**frames, second: [("POP", 0), ("PUSH", 0, 6)],
                    third: [("POP", held), ("PUSH", 1, 6), ("POP", held), ("PUSH", 0, 6)]}
        count += size - unmarked_size - 3 - 6 + 5 * sum(short[1:])
        require(observed_frames == expected and saved["instructions"] == count,
                "different held relative or third retry")
        rows.append([595, sum(map(len, observed_frames.values())), count])
    return dict(profile="ci", case_operations_instructions=rows,
                start_update=max(prefix), short_and_long_updates=intervals,
                unmarked_release_update=release, campaign_clock_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "level", "camera", "terrain", "observed"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--relative", action="store_true", help="include the held-relative control")
    parser.add_argument("--more-returns", action="store_true", help="compare five and six later completions")
    print(json.dumps(verify(**vars(parser.parse_args()))))
