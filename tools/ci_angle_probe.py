"""Independent CI subtype 70 position and rotation controls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from tools.ci_feature_probe import program as create


CASES={389:(),390:(125.,38.5),391:(38.5,125.),392:(62.25,None)}


def program(number):
    return create(number,angles=CASES[number])


def verify(engine,level,camera,terrain,observed):
    from tools.ci_feature_probe import verify as check
    return check(engine,level,camera,terrain,observed,angles=CASES)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("engine","level","camera","terrain","observed"):
        parser.add_argument(name,type=Path)
    print(json.dumps(verify(**vars(parser.parse_args()))))
