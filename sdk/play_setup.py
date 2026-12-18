"""Prepare both native openings from local, explicitly chosen file copies."""
import argparse
from pathlib import Path
import tempfile
import zipfile
import zlib

from . import play, play_audio, profile, session, slots, terrain


LEVELS = {
    "bw120.edt": "Data/camera.edt",
    "bw120.txt": "Scripts/Land1.txt",
    "land1begin.exc": "Data/Zones/land1begin.exc",
    "ci.edt": "CreatureIsle/Data/camera.edt",
    "ci.txt": "CreatureIsle/Scripts/CreatureIsles/Isle01.txt",
}
REFERENCE = {
    "BW120/Challenge.chl": "Scripts/Quests/challenge.chl",
    "BW120/Land1.lnd": "Data/Landscape/Land1.lnd",
    "CreatureIsle/Challenge.chl": "CreatureIsle/Scripts/CreatureIsles/Challenge.chl",
    "CreatureIsle/Isle01.lnd": "CreatureIsle/Data/Landscape/CreatureIsles/Isle01.lnd",
}
MAX_VOICES = 2 + len(play_audio.OPTIONAL_SPEECH)
FILM_VOICES = 3 + [text for text, _ in play_audio.OPTIONAL_SPEECH].index(4419)


def _read(path, limit=slots.MAX_FILE):
    return slots.read(slots.direct(path), limit)


def _directory(path):
    if path is None:
        return None
    result = slots.direct(Path(path))
    if not result.is_dir():
        raise ValueError(f"Alege un director pentru {result.name}.")
    return result


def _clock(folder, clock, calibration, install, inputs):
    if clock == "display":
        if inputs and ((inputs / "ci.display.ms").exists() or (inputs / "ci.display.ms").is_symlink()):
            session._write(folder / "ci.display.ms", _read(inputs / "ci.display.ms", 11), new=True)
        else:
            info = install / "CreatureIsle/Scripts/info.dat" if install else inputs / "ci.info.dat"
            session._write(folder / "ci.info.dat", _read(info, 1 << 20), new=True)
    if calibration:
        files = list(play.CI_TIMING) if clock == "tables" else ["ci.opening.tsv"]
        strength = calibration / "ci.strength.tsv"
        if clock == "display" and (strength.exists() or strength.is_symlink()):
            files.append(strength.name)
        for name in files:
            session._write(folder / name, _read(calibration / name, 65536), new=True)


def create(dest, *, install=None, inputs=None, seed=None, reference=None, clock="none",
           calibration=None, sound=0, models="none", bw_camera=False, film=False,
           music=False, foundation=False, near=False, ffmpeg=None, effect=False, hand=False):
    """Copy only known inputs. The prepared world is published once by sdk.play."""
    install, inputs, calibration = map(_directory, (install, inputs, calibration))
    if inputs is None and (install is None or seed is None):
        raise ValueError("Alege instalarea și copia închisă 20.sav din Creature Isle.")
    if inputs and seed is not None:
        raise ValueError("Directorul de intrări folosește propriul 20.sav.")
    if install is None and (reference is None or sound or models != "none" or foundation):
        raise ValueError("Fără instalare sunt necesare cele șase intrări și arhiva ZIP, fără resurse suplimentare.")
    if type(sound) is not int or not 0 <= sound <= MAX_VOICES or models not in ("none", "rigs", "clips"):
        raise ValueError("Alege o variantă de sunet și modele acceptată.")
    if any(type(x) is not bool for x in (bw_camera, film, music, foundation, near, effect, hand)):
        raise ValueError("Opțiuni de import nevalide.")
    if clock not in ("none", "display", "tables") or (calibration and clock == "none"):
        raise ValueError("Alege un singur ceas CI pentru măsurători.")
    if clock == "tables" and calibration is None:
        raise ValueError("Alege directorul cu ci.opening.tsv și ci.transition.tsv.")
    if music and not film:
        raise ValueError("Muzica de început necesită filmul BW.")
    if effect and not film:
        raise ValueError("Efectul de după film necesită filmul BW.")
    if hand and not effect:
        raise ValueError("Mâna de introducere necesită efectul de după film.")
    if film and sound < FILM_VOICES:
        raise ValueError(f"Filmul necesită cel puțin {FILM_VOICES} replici BW.")
    if sound >= 3 and not bw_camera:
        raise ValueError("Pentru dialogul extins activează camera BW.")
    dest = Path(dest)
    dest = slots.direct(dest.parent) / dest.name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(17, "Alege un director nou", dest)
    roots = [p for p in (inputs, install, calibration) if p]
    if any(dest.is_relative_to(p) for p in roots) or any(
            p.name.casefold() in ("profiles", "saved games", "saves") for p in dest.parents):
        raise ValueError("Alege o destinație în afara surselor și salvărilor.")
    if sound >= 2:
        if not ffmpeg or not Path(ffmpeg).is_absolute():
            raise ValueError("Pentru voci alege calea absolută către FFmpeg.")
        ffmpeg = slots.direct(Path(ffmpeg))
        if not ffmpeg.is_file() or any(ffmpeg.is_relative_to(p) for p in roots):
            raise ValueError("Alege FFmpeg în afara directoarelor de date.")
    elif ffmpeg is not None:
        raise ValueError("FFmpeg se folosește numai cu dialogul BW.")
    voices = {f"speech_{text}": True for text, _ in play_audio.OPTIONAL_SPEECH[:max(0, sound-2)]}
    with tempfile.TemporaryDirectory(prefix=".setup-", dir=dest.parent) as temp:
        folder = Path(temp)
        raw = _read(inputs / "20.sav" if inputs else Path(seed))
        try:
            profile.world_identity("ci", raw)
        except ValueError as exc:
            raise ValueError("Alege copia 20.sav din Creature Isle, Isle 01.") from exc
        session._write(folder / "20.sav", raw, new=True)
        for name, relative in LEVELS.items():
            data = _read(inputs / name if inputs else install / relative)
            session._write(folder / name, data, new=True)
        _clock(folder, clock, calibration, install, inputs)
        if reference is None:
            reference = folder / "reference.zip"
            with zipfile.ZipFile(reference, "x") as archive:
                for member, relative in REFERENCE.items():
                    archive.writestr(member, _read(install / relative, terrain.MAX_BYTES))
        if sound:
            play_audio.import_audio(install / "Audio", folder / "audio", ffmpeg=ffmpeg, **voices)
        return play.prepare(
            reference, folder, dest, ci_timing=clock == "tables", ci_display=clock == "display",
            near=near, bw_camera=bw_camera, ffmpeg=ffmpeg, **voices,
            bw_residents=install / "Data/Misc/Intro" if models != "none" else None,
            bw_clips=install / "Data/AllAnims.anm" if models == "clips" else None,
            ci_foundation=install / "CreatureIsle/Data" if foundation else None,
            bw_intro=install / "Data/INTRO.bik" if film else None,
            bw_intro_effect=install / "Data/Textures" if effect else None,
            bw_intro_sounds=install / "Audio" if effect else None,
            bw_intro_hand=install / "Data/Misc" if hand else None,
            bw_intro_music=install / "Audio" if music else None)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", type=Path, help="new directory outside the sources and saves")
    parser.add_argument("--install", type=Path, help="BW 1.20 copy including CreatureIsle")
    parser.add_argument("--seed", type=Path, help="closed Creature Isle copy of 20.sav")
    parser.add_argument("--inputs", type=Path, help="alternative directory with " + ", ".join(play.INPUTS))
    parser.add_argument("--reference", type=Path, help="reference ZIP instead of installed landscapes and scripts")
    parser.add_argument("--clock", choices=("none", "display", "tables"), default="none")
    parser.add_argument("--calibration", type=Path, help="optional directory of measured CI tables")
    parser.add_argument("--sound", type=int, default=0, help="0 for none, 1 for effects, 2..12 for BW dialogue")
    parser.add_argument("--models", choices=("none", "rigs", "clips"), default="none")
    parser.add_argument("--ffmpeg", type=Path, help="trusted absolute FFmpeg path for speech and film")
    for option in ("bw-camera", "film", "music", "effect", "hand", "foundation", "near"):
        parser.add_argument("--" + option, action="store_true")
    try:
        print(create(**vars(parser.parse_args(argv))))
    except FileNotFoundError as error:
        parser.error(f"Lipsește fișierul sau directorul {error.filename}")
    except zipfile.BadZipFile:
        parser.error("Arhiva de referință nu este un ZIP valid.")
    except (OSError, ValueError, ImportError, zlib.error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
