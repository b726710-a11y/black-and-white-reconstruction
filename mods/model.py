"""Portable, bounded scenario data. No arbitrary commands or paths are accepted."""
from dataclasses import dataclass, field, asdict
import math
import re
import unicodedata

from .terrain import LANDS, check

FORMAT = "bw-skirmish/1"
TRIBES = ("CELTIC", "NORSE", "GREEK", "AFRICAN", "INDIAN")
POWERS = ("WATER", "HEAL", "WOOD", "NATURE", "SHIELD", "TELEPORT")
RADIUS = {"temple":40, "home":50, "village":50, "forest":30, "field":20}
LIMITS = {"temple":1, "home":1, "village":7, "forest":12, "field":16}
DEFAULTS = {
    "temple": {},
    "home": dict(tribe="CELTIC", people=12, food=2400, wood=1800, power="WATER"),
    "village": dict(tribe="NORSE", people=8, food=1250, wood=800, power="HEAL"),
    "forest": dict(trees=20, species=4),
    "field": {},
}


def plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii","ignore").decode("ascii")


def valid_text(value, maximum):
    return (type(value) is str and 0 < len(value) <= maximum and bool(plain(value).strip()) and
            all(c in " .,_'!-()" or c.isalpha() or c.isdigit() for c in value) and
            re.fullmatch(r"[a-zA-Z0-9 .,_'!()\-]+", plain(value)))


def integer(n, low, high):
    return type(n) is int and low <= n <= high


@dataclass
class Piece:
    kind: str
    x: int
    z: int
    options: dict = field(default_factory=dict)

    @property
    def radius(self):
        return RADIUS[self.kind]

    def distance(self, other):
        return math.hypot(self.x-other.x, self.z-other.z)

    def validate(self):
        check(type(self.kind) is str and self.kind in DEFAULTS, "Tip de obiect necunoscut.")
        check(integer(self.x, 0, 5110) and integer(self.z, 0, 5110) and self.x%10==self.z%10==0,
              "Coordonatele trebuie să fie pe grila de 10 unități.")
        opts = self.options
        check(type(opts) is dict and opts.keys()==DEFAULTS[self.kind].keys(),
              "Proprietăți necunoscute sau lipsă.")
        if self.kind in ("home", "village"):
            check(opts["tribe"] in TRIBES and opts["power"] in POWERS, "Trib sau miracol necunoscut.")
            check(integer(opts["people"],2,16) and integer(opts["food"],0,8000)
                  and integer(opts["wood"],0,3000), "Populație sau resurse în afara limitelor.")
        if self.kind=="forest":
            check(integer(opts["trees"],3,32) and integer(opts["species"],1,9),
                  "Număr sau tip de arbori invalid.")


def piece(kind, x, z):
    return Piece(kind,x,z,DEFAULTS[kind].copy())


@dataclass
class Project:
    title: str = "Portul din zori"
    author: str = "Atelier"
    land: str = "delta"
    items: list = field(default_factory=list)
    version: str = FORMAT

    def data(self):
        return asdict(self)

    def select(self, kind):
        return [p for p in self.items if p.kind==kind]

    def validate(self):
        check(self.version == FORMAT, "Versiune de proiect incompatibilă.")
        check(valid_text(self.title,36) and valid_text(self.author,26),
              "Completează titlul și autorul cu litere, cifre și semne simple.")
        check(type(self.land) is str and self.land in LANDS, "Teren necunoscut.")
        check(type(self.items) is list and len(self.items) <= sum(LIMITS.values()), "Prea multe obiecte.")
        for p in self.items:
            p.validate()
        for kind, count in LIMITS.items():
            check(len(self.select(kind))<=count, "Prea multe obiecte de același tip.")

    def placement(self, p, grid, ignore=None):
        if sum(q.kind==p.kind and q is not ignore for q in self.items)>=LIMITS[p.kind]:
            return "Ai atins limita pentru acest tip de obiect."
        if any(q is not ignore and p.distance(q)<p.radius+q.radius for q in self.items):
            return "Obiectele se suprapun."
        if grid:
            slope=grid.slope(p.x,p.z,p.radius)
            if slope==256:
                return "Prea aproape de apă sau în afara terenului."
            if slope > (68 if p.kind=="forest" else 44):
                return "Panta este prea abruptă."
        return ""

    def ready(self, grid=None):
        self.validate()
        check(self.select("temple") and self.select("home"), "Pune un templu și satul tău pe hartă.")
        for idx,p in enumerate(self.items,1):
            error=self.placement(p, grid, p)
            check(not error, f"Obiectul {idx}. {error}")
        check(self.select("home")[0].distance(self.select("temple")[0])<=250,
              "Apropie templul la cel mult 250 de unități de satul tău.")


def from_data(obj):
    check(type(obj) is dict and set(obj)=={"version","land","title","author","items"},
          "Format de proiect necunoscut.")
    raw=obj["items"]
    check(type(raw) is list and len(raw)<=sum(LIMITS.values()), "Lista de obiecte este invalidă.")
    check(all(type(p) is dict and set(p)=={"kind","x","z","options"} for p in raw),
          "Obiect invalid.")
    project=Project(obj["title"],obj["author"],obj["land"],[Piece(**p) for p in raw],obj["version"])
    project.validate()
    return project


def starter(land, terrain):
    """Build an original small training settlement, using only placement constraints."""
    project = Project(land=land)
    centres = terrain.smooth(6)
    check(centres, "Alege un teren cu loc pentru un sat.")
    if land=="ci-arch":
        # A flat clearing can still be hidden behind the near bank at spawn.
        def obstruction(centre):
            x,z = centre
            return max(terrain.cells.get((x+u,z-v),0) for u in (-40,0,40)
                       for v in range(60,151,10)) - terrain.cells[centre]
        centres = sorted(centres,key=obstruction)
    for x,z in centres:
        project.items = [piece("home",x,z)]
        for kind, preferred in (("temple",110), ("field",90), ("forest",120), ("forest",150)):
            choices = []
            for u in range(-200,201,20):
                for v in range(-200,201,20):
                    distance = math.hypot(u,v)
                    if abs(distance-preferred)>36:
                        continue
                    p = piece(kind,x+u,z+v)
                    if not project.placement(p,terrain):
                        score = terrain.slope(p.x,p.z,p.radius)+abs(distance-preferred)
                        # The opening camera on the arch looks through the near bank.
                        if land=="ci-arch" and kind=="temple" and v<60:
                            score += 100
                        choices.append((score,p.x,p.z))
            if choices:
                _,a,b=min(choices)
                project.items.append(piece(kind,a,b))
        if project.select("temple") and project.select("field") and project.select("forest"):
            break
    for a,b in centres:
        p = piece("village",a,b)
        if not project.placement(p,terrain):
            project.items.append(p)
            break
    project.ready(terrain)
    return project
