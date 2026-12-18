"""Cross-check CI material-derived horizontal bounds, terrain and all building height readbacks."""
from pathlib import Path
import struct
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from sdk.markers import words
from sdk.play_foundation import read
from sdk.terrain import decode
from tools.bookmark_probe import checked_slot
from tools.bw_listener_probe import height
from tools.ci_abode_probe import from_prefix,program
from tools.ci_clock_probe import closed
from tools.ci_opening_probe import f32
from tools.property_probe import bits
from tools.start_events import parse_startup_prefix,require
from tools.world_probe import run


def verify(engine,level,camera,terrain,materials,observed):
    with (observed/"sync167/ci/interrupted.log").open("rb") as stream:
        _,reference=parse_startup_prefix(stream,"ci",18)
    points={617:from_prefix(reference),624:(3100.,34.,2340.),625:(2670.,34.,2330.)}
    ground=decode(terrain.read_bytes()).cells
    def fixed(value):
        return int(f32(value*f32(65536/10)))
    offsets=[]
    with tempfile.TemporaryDirectory() as work:
        source=Path(work)/"ci.foundation"
        source.write_bytes(read(materials))
        for case in (609,610,615,616,617,624,625):
            folder=observed/f"sync{case}/ci"
            data,_=program(617,points[case]) if case in points else program(case)
            with (folder/"marker.chl").open("rb") as stream:
                require(stream.read(len(data)+1)==data,"different foundation input")
            frames,saved=closed(engine,observed,case,data,3)
            world=checked_slot(folder,"first","ci",player="_T_e_s_t")
            state=run(engine,"ci",data,"probe-scene","auto",level,camera,terrain,"--ci-foundation",source,
                      "--session=0000,dialogue,empty-player,no-import,waits,trace",status=3)
            require(saved["instructions"]=={615:395,616:426}.get(case,342) and
                    state["stop"]["reason"]=="abode_observation_required" and
                    state["dispatch_update"]=={615:20,616:21}.get(case,11),"different observation point")
            row=state["created_abodes"][0]
            position=[("PUSH",bits(v),3) for v in row["position"]]
            samples=[frames[20 if case==615 else 21][7:10]] if case in (615,616) else [
                frames[11][30:33],frames[12][7:10]]
            require(all(sample==position for sample in samples),"different 3D building position")
            marker=struct.unpack("<3f",words(*(p[1] for p in frames[11][3:6])))
            x,z=fixed(marker[0]),fixed(marker[2])
            key=words(0x999,x,z)
            at=world.find(key,35)-14
            require(at>=17 and world.find(key,at+15)<0 and world[at-17:at-13]==words(128) and
                    world[at:at+8]==words(x,z) and world[at+34:at+46]==words(bits(.3),bits(1.),0),
                    "different building identity, pose or health")
            offset,=struct.unpack_from("<f",world,at+8)
            require(bits(height(ground,x,z)+offset)==position[1][1],"different saved vertical adjustment")
            offsets.append(offset)
    require(len(set(offsets[:5]))==1 and offsets[0]<offsets[5]<offsets[6]==0,
            "missing foundation branch")
    return dict(profile="ci",cases=7,positions=4,terrain_regimes=3,other_models_verified=False)


if __name__=="__main__":
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","materials","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
