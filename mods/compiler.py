"""Generate new, plain map text. All commands are authored here, paths are fixed."""
import math
from .model import plain
from .terrain import landscape_path


def point(item, dx=0, dz=0):
    return f'"{item.x+dx:.2f},{item.z+dz:.2f}"'


def town_lines(town, index, player):
    opts = town.options
    tribe = opts["tribe"]
    pos = point(town)
    yield f'CREATE_TOWN({index}, {pos}, "{player}", 0, "{tribe}")'
    if index==0:
        yield 'SET_TOWN_BELIEF(0, "PLAYER_ONE", 0.900000)'
    yield f'CREATE_TOWN_CENTRE({index}, {pos}, "{tribe}_ABODE_TOWN_CENTRE", 1200, 1000, 0)'
    yield (f'CREATE_ABODE({index}, {point(town,22,0)}, "{tribe}_ABODE_STORAGE_PIT", '
           f'200, 1000, {opts["food"]}, {opts["wood"]})')
    roles = ("FARMER", "HOUSEWIFE", "FORESTER", "HOUSEWIFE", "SHEPHERD", "HOUSEWIFE")
    for h in range((opts["people"]+1)//2):
        angle = math.pi*(h+1)*2/9
        dx, dz = round(34*math.cos(angle)), round(34*math.sin(angle))
        home = point(town,dx,dz)
        style = "ABDEF"[h%5]
        yaw = round(1000*angle)
        yield f'CREATE_ABODE({index}, {home}, "{tribe}_ABODE_{style}", {yaw}, 1000, 0, 0)'
        for member in range(2*h, min(2*h+2,opts["people"])):
            start = point(town, round(.7*dx)+member%2, round(.7*dz))
            role = roles[member%len(roles)]
            yield f'CREATE_VILLAGER_POS({home}, {start}, "{tribe}_{role}", {19+member})'
    yield f'CREATE_NEW_TOWN_SPELL({index}, "{opts["power"]}")'


def render(project, terrain=None):
    project.ready(terrain)
    temple, = project.select("temple")
    towns = project.select("home")+project.select("village")
    terrain_name = landscape_path(project.land).replace("/", "\\")
    lines = [
        f'START_GAME_MESSAGE("{plain(project.title).strip()}", 0)',
        f'ADD_GAME_MESSAGE_LINE("By {plain(project.author).strip()}", 0)',
        "VERSION(2.300000)", "SET_LAND_NUMBER(0)",
        f'LOAD_LANDSCAPE(".\\{terrain_name}")',
        f'START_CAMERA_POS({point(towns[0])})',
        "SET_TOWN_INFLUENCE_MULTIPLIER(0.500000)",
        "SET_PLAYER_INFLUENCE_MULTIPLIER(3.000000)",
        "SET_NIGHTTIME(1700.000000, 0.080000, 0.070000)",
        f'CREATE_CITADEL({point(temple)}, 0, "PLAYER_ONE", 1200, 1000)',
    ]
    for index,town in enumerate(towns):
        lines.extend(town_lines(town, index, "PLAYER_ONE" if index==0 else "NEUTRAL"))
    for item in project.select("field"):
        closest = min(range(len(towns)),key=lambda i: item.distance(towns[i]))
        lines.append(f'CREATE_NEW_TOWN_FIELD({closest}, {point(item)}, 0, 0)')
    for index,item in enumerate(project.select("forest"),1):
        lines.append(f'CREATE_FOREST({index}, {point(item)})')
        count = item.options["trees"]
        for i in range(count):
            angle = 2.39996323*i + index
            radius = math.sqrt((i+.5)/count)*24
            pos = point(item, radius*math.cos(angle), radius*math.sin(angle))
            height = .84 + (i*37%55)/100
            lines.append(f'CREATE_NEW_TREE({index}, {pos}, {item.options["species"]}, 1, '
                         f'{angle%math.tau:.5f}, {height:.3f}, {height:.3f})')
    return ("\r\n".join(lines)+"\r\n").encode("ascii")
