"""Prepare a private two-edition world directory from a reference ZIP and lab inputs."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
import tempfile
import zipfile
import zlib

from . import landscape, packages, play_residents, session, slots, terrain, widescreen_info
from .play_audio import INTRO_CUES, OPTIONAL_SPEECH, check_intro_sound, intro_sounds
from . import play_effect, play_foundation, play_hand, play_intro, play_intro_music


INPUTS = ("bw120.edt", "bw120.txt", "land1begin.exc", "ci.edt", "ci.txt", "20.sav")
CI_TIMING = ("ci.opening.tsv", "ci.transition.tsv")
LOCAL_AUDIO = ("49.wav", "50.wav", "54.wav", "speech/7-57.wav", "speech/7-58.wav")
SPEECH_4414 = "speech/7-60.wav"
SPEECH_4413 = "speech/7-59.wav"


def prepare(reference, inputs, dest, *, mods=(), profile="bw120", choices=None, ci_timing=False, near=False,
            ci_display=False, bw_camera=False, speech_4414=False, speech_4413=False, bw_residents=None,
            bw_clips=None, speech_4417=False, speech_4415=False, speech_4416=False,
            speech_4418=False, speech_4419=False, speech_4420=False, speech_4421=False,
            speech_4422=False, ci_foundation=None, bw_intro=None, bw_intro_music=None, ffmpeg=None,
            bw_intro_effect=None, bw_intro_sounds=None, bw_intro_hand=None):
    """Build matching C++ and display surfaces in a fresh private directory."""
    reference = slots.direct(Path(reference))
    inputs = slots.direct(Path(inputs))
    dest = Path(dest)
    dest = slots.direct(dest.parent) / dest.name
    mods = tuple(slots.direct(Path(path)) for path in mods)
    if profile not in landscape.SOURCES:
        raise ValueError("invalid terrain profile")
    if type(speech_4414) is not bool:
        raise ValueError("expected a boolean for speech_4414")
    if type(speech_4413) is not bool:
        raise ValueError("expected a boolean for speech_4413")
    if speech_4413 and not speech_4414:
        raise ValueError("--speech-4413 requires --speech-4414")
    if speech_4414 and not bw_camera:
        raise ValueError("--speech-4414 requires --bw-camera")
    later = (speech_4417, speech_4415, speech_4416, speech_4418, speech_4419,
             speech_4420, speech_4421, speech_4422)
    previous, enabled = 4413, speech_4413
    for (text, _), selected in zip(OPTIONAL_SPEECH[2:], later, strict=True):
        if type(selected) is not bool:
            raise ValueError(f"expected a boolean for speech_{text}")
        if selected and not enabled:
            raise ValueError(f"--speech-{text} requires --speech-{previous}")
        previous, enabled = text, selected
    if ci_timing and ci_display:
        raise ValueError("choose a single CI display clock")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(17, "destination already exists", dest)
    if any(dest.is_relative_to(source) for source in (inputs, *mods)):
        raise ValueError("choose a destination outside the input and mod directories")
    if bw_residents is not None:
        bw_residents = slots.direct(Path(bw_residents))
        if dest.is_relative_to(bw_residents):
            raise ValueError("choose a destination outside the BW intro directory")

    with tempfile.TemporaryDirectory(prefix=".play-", dir=dest.parent) as work:
        stage = Path(work) / "world"
        stage.mkdir(mode=0o700)
        for name in INPUTS:
            session._write(stage / name, slots.read(inputs / name, slots.MAX_FILE), new=True)
        if bw_camera:
            session._write(stage/"bw120.camera", b"frame-us-v1\n", new=True)
        if ci_timing:
            for name in CI_TIMING:
                session._write(stage / name, slots.read(inputs / name, 65536), new=True)
        if ci_display:
            if (inputs/"ci.display.ms").is_file():
                raw = slots.read(inputs/"ci.display.ms", 11)
                duration = int(raw)
                if not 0 < duration <= 0xffffffff or raw != f"{duration}\n".encode():
                    raise ValueError("invalid prepared display duration")
            else:
                info = slots.read(inputs/"ci.info.dat", 1 << 20)
                duration = widescreen_info.decode("ci", info)["transition_ms"]
            session._write(stage/"ci.display.ms", f"{duration}\n".encode(), new=True)
            if (inputs/"ci.opening.tsv").is_file():
                session._write(stage/"ci.opening.tsv", slots.read(inputs/"ci.opening.tsv", 65536), new=True)
            strength = inputs / "ci.strength.tsv"
            if strength.is_file():
                if not (stage / "ci.opening.tsv").is_file():
                    raise ValueError("CI strength needs the matching opening draws")
                row = slots.read(slots.direct(strength), 36)
                fields = row.removesuffix(b"\n").split(b"\t")
                if (not row.endswith(b"\n") or len(fields) != 4 or fields[0] != b"14"
                        or any(not v.isdigit() or len(v) > 10 or int(v) > 0xffffffff
                               or len(v) > 1 and v.startswith(b"0") for v in fields)):
                    raise ValueError("invalid CI strength calibration")
                session._write(stage / "ci.strength.tsv", row, new=True)
        # Preserve a prepared world's selected voices on terrain reimport.
        # Files in raw inputs still require explicit opt-in.
        world = all((inputs / f"{edition}.bwmesh").is_file() for edition in landscape.SOURCES)
        geometry = inputs / "ci.foundation"
        if ci_foundation is not None:
            data = play_foundation.read(ci_foundation)
            session._write(stage / geometry.name, data, new=True)
        elif world and (geometry.is_file() or geometry.is_symlink()):
            row = play_foundation.validate(slots.read(slots.direct(geometry), 32))
            session._write(stage / geometry.name, row, new=True)
        if bw_residents is not None:
            play_residents.import_residents(bw_residents, stage / "residents", bw_clips=bw_clips)
        elif world and ((inputs / "residents").exists() or (inputs / "residents").is_symlink()):
            play_residents.carry(inputs / "residents", stage / "residents", bw_clips=bw_clips)
        elif bw_clips is not None:
            raise ValueError("--bw-clips requires --bw-residents or a prepared world with BW residents")
        prepared = bw_camera and (inputs / "bw120.camera").is_file() and world
        extended = speech_4414 or (prepared and (inputs / "audio" / SPEECH_4414).is_file())
        extra = speech_4413 or (prepared and (inputs / "audio" / SPEECH_4413).is_file())
        if extra and not extended:
            raise ValueError("BW speech 4413 requires speech 4414 in the prepared world")
        dialogue = {}
        voices = ((SPEECH_4414,) if extended else ()) + ((SPEECH_4413,) if extra else ())
        requested = {}
        previous, enabled = 4413, extra
        for (text, cue), selected in zip(OPTIONAL_SPEECH[2:], later, strict=True):
            name = f"speech/7-{cue}.wav"
            source = inputs / "audio" / name
            present = selected or (prepared and (source.is_file() or source.is_symlink()))
            if present and not enabled:
                raise ValueError(f"BW speech {text} requires speech {previous} in the prepared world")
            if present:
                requested[name] = text
            previous, enabled = text, present
        voices += tuple(requested)
        for name in LOCAL_AUDIO + voices:
            source = inputs/"audio"/name
            if source.is_file():
                pcm = slots.read(slots.direct(source), 16 << 20)
                packages._sound(pcm, name)
                if bw_camera and name.startswith("speech/"):
                    dialogue[name] = struct.unpack_from("<HI", pcm, 22)
                target = stage/"audio"/name
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                session._write(target, pcm, new=True)
        if extended and any(dialogue.get(name) != (1, 22050) for name in
                            ("speech/7-57.wav", "speech/7-58.wav", SPEECH_4414)):
            raise ValueError("BW speech 4414 requires 7-57, 7-58 and 7-60 as mono 22050 Hz PCM16")
        if extra and dialogue.get(SPEECH_4413) != (1, 22050):
            raise ValueError("BW speech 4413 requires 7-59 as mono 22050 Hz PCM16")
        for name, text in requested.items():
            if dialogue.get(name) != (1, 22050):
                raise ValueError(f"BW speech {text} requires {name} as mono 22050 Hz PCM16")
        if "speech/7-58.wav" in dialogue and (
                "speech/7-57.wav" not in dialogue or any(fmt != (1, 22050) for fmt in dialogue.values())):
            raise ValueError("BW camera dialogue requires both 7-57 and 7-58 as mono 22050 Hz PCM16")

        film = inputs / play_intro.FILE
        music = inputs / "audio/music/54.wav"
        carry_film = prepared and (film.exists() or film.is_symlink())
        carry_music = prepared and (music.exists() or music.is_symlink() or music.parent.is_symlink())
        if bw_intro is not None or carry_film:
            if not bw_camera or "speech/7-65.wav" not in dialogue:
                raise ValueError("BW intro requires --bw-camera and speech through --speech-4419")
            if bw_intro is not None:
                if not ffmpeg:
                    raise ValueError("BW intro needs an absolute --ffmpeg path")
                play_intro.import_intro(bw_intro, stage / film.name, ffmpeg=ffmpeg)
            else:
                video = play_intro.validate(slots.read(slots.direct(film), play_intro.LIMIT))
                session._write(stage / film.name, video, new=True)
        if bw_intro_music is not None or carry_music:
            if not (stage / film.name).is_file():
                raise ValueError("BW intro music needs a prepared intro video")
            if bw_intro_music is not None:
                pcm = play_intro_music.intro_music(bw_intro_music, ffmpeg=ffmpeg)
            else:
                pcm = slots.read(slots.direct(music), play_intro_music.WAVE_SIZE)
            if sha256(pcm).hexdigest() != "7abb2d7e285dfd17acaa3df78478016455a6655c07ac83f6a434387ea471122e":
                raise ValueError("unverified BW intro music")
            (stage / "audio/music").mkdir(mode=0o700)
            session._write(stage / "audio/music/54.wav", pcm, new=True)

        atlas = inputs / play_effect.FILE
        if bw_intro_effect is not None or (prepared and (atlas.exists() or atlas.is_symlink())):
            if not (stage / film.name).is_file():
                raise ValueError("BW intro effect needs a prepared intro video")
            data = (play_effect.read(bw_intro_effect) if bw_intro_effect is not None
                    else play_effect.validate(slots.read(slots.direct(atlas), play_effect.SIZE)))
            session._write(stage / atlas.name, data, new=True)

        cues = {cue: inputs / "audio" / f"{cue}.wav" for cue in INTRO_CUES}
        carry_sounds = prepared and any(p.exists() or p.is_symlink() for p in cues.values())
        if bw_intro_sounds is not None or carry_sounds:
            if not (stage / atlas.name).is_file():
                raise ValueError("BW intro sounds require the post-movie trail")
            imported = intro_sounds(bw_intro_sounds) if bw_intro_sounds is not None else None
            for cue, source in cues.items():
                size = 44 + 2 * INTRO_CUES[cue][0]
                wave = imported[cue] if imported else check_intro_sound(cue, slots.read(slots.direct(source), size))
                session._write(stage / "audio" / source.name, wave, new=True)

        hand = inputs / play_hand.FILE
        if bw_intro_hand is not None or (prepared and (hand.exists() or hand.is_symlink())):
            if not all((stage / "audio" / cue.name).is_file() for cue in cues.values()):
                raise ValueError("BW intro hand needs both post-movie cues")
            model = (play_hand.read(bw_intro_hand) if bw_intro_hand is not None
                     else play_hand.validate(slots.read(slots.direct(hand), play_hand.SIZE)))
            session._write(stage / hand.name, model, new=True)

        # Freeze the ZIP once and resolve the package set once. The native
        # ground and the display must see the same data even if a mod changes.
        archive = Path(work) / "reference.zip"
        session._write(archive, slots.read(reference, 96 << 20), new=True)
        edits, collect, beacon = landscape.resolve_session(profile, mods, choices)
        if collect:
            goal = f"BW-GOAL-1\tcollect\t{collect}\n".encode("ascii")
            session._write(stage / "bw120.objective", goal, new=True)
        for edition, (version, member) in landscape.SOURCES.items():
            script = landscape._source(archive, slots.EDITIONS[edition] + "/Challenge.chl")
            if not script.startswith(struct.pack("<4sI", b"LHVM", version)):
                raise ValueError(f"{edition} requires CHL {version}")
            session._write(stage / f"{edition}.chl", script, new=True)
            ground = landscape._source(archive, member)
            if edition == profile and edits:
                ground = terrain.with_altitudes(ground, edits)
            session._write(stage / f"{edition}.lnd", ground, new=True)
            point = beacon if edition == profile else None
            mesh = landscape.from_ground(ground, edition, beacon=point)
            if point is not None:
                marker = f"BW-BEACON-1\t{point[0]}\t{point[1]}\n".encode("ascii")
                session._write(stage / "bw120.beacon", marker, new=True)
            session._write(stage / f"{edition}.bwmesh", mesh, new=True)
            if near:
                from . import play_surface
                png, digest = play_surface.prepare(ground, mesh)
                session._write(stage / f"{edition}.near.png", png, new=True)
                session._write(stage / f"{edition}.near.sha256", digest, new=True)
        slots.sync_dir(stage)
        slots.publish_directory(stage, dest)
        slots.sync_dir(dest.parent)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, metavar="REFERENCE.zip")
    parser.add_argument("inputs", type=Path, metavar="INPUT_DIR", help="lab copies of " + ", ".join(INPUTS))
    parser.add_argument("dest", type=Path, metavar="DEST", help="new directory under an existing private parent")
    parser.add_argument("--mod", type=Path, action="append", default=[],
                        help="terrain package directory or ZIP for placement and display")
    parser.add_argument("--choose", action="append", default=[], metavar="OBJECT.FIELD=PACKAGE",
                        help="pick the provider of a conflicting terrain, beacon or objective field")
    parser.add_argument("--profile", choices=tuple(landscape.SOURCES), default="bw120",
                        help="apply the terrain mod to this profile only (default bw120)")
    parser.add_argument("--ci-timing", action="store_true",
                        help="also load external lab tables " + " and ".join(CI_TIMING))
    parser.add_argument("--ci-display", action="store_true",
                        help="read ci.info.dat and use elapsed frame time in play instead of the laboratory timeline")
    parser.add_argument("--bw-camera", action="store_true",
                        help="record sub-frame timing with BW selections in a separate save slot")
    parser.add_argument("--bw-residents", type=Path, metavar="INTRO_DIR",
                        help="include the three local BW intro residents from Data/Misc/Intro")
    parser.add_argument("--bw-clips", type=Path, metavar="AllAnims.anm",
                        help="include the local BW introduction clips with new or prepared residents")
    parser.add_argument("--ci-foundation", type=Path, metavar="CI_DATA",
                        help="derive the bounds of CI building 2/42 from the local meshes")
    parser.add_argument("--bw-intro", type=Path, metavar="INTRO.bik",
                        help="prepare the local BW movie after the shore dialogue")
    parser.add_argument("--bw-intro-music", type=Path, metavar="AUDIO_DIR",
                        help="prepare the matching SYS44 music from the BW Audio directory")
    parser.add_argument("--bw-intro-effect", type=Path, metavar="TEXTURES_DIR",
                        help="include three local cells for the post-movie BW trail")
    parser.add_argument("--bw-intro-sounds", type=Path, metavar="AUDIO_DIR",
                        help="include local script cues 101 and 152 after the BW movie")
    parser.add_argument("--bw-intro-hand", type=Path, metavar="MISC_DIR",
                        help="include the local BW intro hand and both animations from Data/Misc")
    parser.add_argument("--ffmpeg", type=Path, help="absolute local decoder executable for the intro")
    parser.add_argument("--speech-4414", action="store_true",
                        help="include local speech 7-60 with --bw-camera and the opening pair")
    parser.add_argument("--speech-4413", action="store_true",
                        help="include the extra BW voice 7-59 with --speech-4414")
    for (prev, _), (text, cue) in zip(OPTIONAL_SPEECH[1:-1], OPTIONAL_SPEECH[2:], strict=True):
        parser.add_argument(f"--speech-{text}", action="store_true",
                            help=f"include BW speech 7-{cue} with --speech-{prev}")
    parser.add_argument("--near", action="store_true",
                        help="also bake near terrain materials for both editions (NumPy and Pillow)")
    args = parser.parse_args(argv)
    try:
        decisions = {}
        for entry in args.choose:
            key, _, value = entry.partition("=")
            if not key or not value or key in decisions:
                raise ValueError(f"expected a unique OBJECT.FIELD=PACKAGE, got {entry!r}")
            decisions[key] = value
        print(prepare(args.reference, args.inputs, args.dest, mods=args.mod, profile=args.profile,
                      choices=decisions, ci_timing=args.ci_timing, near=args.near, ci_display=args.ci_display,
                      bw_camera=args.bw_camera, speech_4414=args.speech_4414, speech_4413=args.speech_4413,
                      bw_residents=args.bw_residents, bw_clips=args.bw_clips,
                      ci_foundation=args.ci_foundation, bw_intro=args.bw_intro,
                      bw_intro_music=args.bw_intro_music, bw_intro_effect=args.bw_intro_effect,
                      bw_intro_sounds=args.bw_intro_sounds, bw_intro_hand=args.bw_intro_hand, ffmpeg=args.ffmpeg,
                      **{f"speech_{text}": getattr(args, f"speech_{text}")
                         for text, _ in OPTIONAL_SPEECH[2:]}))
    except (ValueError, OSError, ImportError, zipfile.BadZipFile, zlib.error) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
