"""Import the verified BW 1.20 opening cues from private SAD banks into a new audio directory."""
import argparse
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import tempfile

from . import session, slots


# Only these two layouts and cue assignments have been checked. The caller
# supplies the Audio folder. No names stored inside a bank become paths.
SCRIPT = "SFX/Script/Scriptsfx.sad"
VILLAGERS = "Dialogue/villagers.sad"
BANK_HASHES = {
    SCRIPT: "eebb252df812e89af087f23b83f233dcd18adad16231dc24d9f00acd6fefbf05",
    VILLAGERS: "7713c83d46adb70c968b20a90178a0165c545dc3a9108142b30acabd1e884444",
}
RECORD_SIZE = 640
RATE = 22050
PCM = struct.pack("<HHIIHH", 1, 1, RATE, RATE * 2, 2, 16)
MP2 = struct.pack("<HHIIHH", 0x50, 1, RATE, 8000, 417, 0)
WAVE_LIMIT = 16 << 20
# BW script 185, in request order. Each text has an independently
# verified, one-based sample number in the villagers bank.
OPTIONAL_SPEECH = (
    (4414, 60), (4413, 59), (4417, 63), (4415, 61), (4416, 62),
    (4418, 64), (4419, 65), (4420, 66), (4421, 67), (4422, 68),
)


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _bank(source, name, wanted):
    data = slots.read(slots.direct(source / name), 40 << 20)
    _require(sha256(data).hexdigest() == BANK_HASHES[name], f"unverified BW 1.20 bank {name}")
    _require(data[:8] == b"LiOnHeAd", "invalid SAD signature")
    cursor = 8
    sections = []
    for tag in (b"LHFileSegmentBankInfo", b"LHAudioWaveData", b"LHAudioBankSampleTable"):
        _require(cursor + 36 <= len(data), "truncated SAD section header")
        label, size = struct.unpack_from("<32sI", data, cursor)
        cursor += 36
        _require(label == tag.ljust(32, b"\0") and 0 < size <= len(data) - cursor, "invalid SAD section")
        sections.append(memoryview(data)[cursor:cursor+size])
        cursor += size
    info, waves, table = sections
    _require(cursor == len(data) and len(info) == 532 and not any(info[8:12]), "unsupported SAD bank")
    _require(len(table) >= 4, "missing sample count")
    count, ambient = struct.unpack_from("<HH", table)
    _require(not ambient and len(table) == 4 + RECORD_SIZE * count, "invalid sample table")

    # The playback API uses one-based sample numbers. Some unrequested
    # effects reuse an earlier wave. Require the exact same span for aliases.
    end = 0
    result = {}
    for number in range(1, count + 1):
        row = 4 + (number - 1) * RECORD_SIZE
        sample, wave, size, offset = struct.unpack_from("<4I", table, row + 260)
        _require(sample == number and 1 <= wave <= number, "unexpected SAD sample number")
        _require(44 <= size <= len(waves) - offset, "sample outside wave section")
        if wave == number:
            _require(offset == end, "noncontiguous SAD wave data")
            end += size
        else:
            prior = 4 + (wave - 1) * RECORD_SIZE
            _require(struct.unpack_from("<3I", table, prior + 264) == (wave, size, offset),
                     "inconsistent SAD wave alias")
        if number in wanted:
            _require(wave == sample and struct.unpack_from("<I", table, row + 632)[0] == 1,
                     "requested sample is disabled or aliased")
            result[number] = _wave(waves[offset:offset+size], table[row+292:row+308], name == VILLAGERS)
    _require(end == len(waves) and result.keys() == set(wanted), "missing requested sample or excess wave data")
    return result


def _wave(raw, listed_format, speech):
    signature, declared, kind = struct.unpack_from("<4sI4s", raw)
    _require(signature == b"RIFF" and kind == b"WAVE" and len(raw) <= WAVE_LIMIT, "invalid RIFF wave")
    chunks = {}
    cursor = 12
    while cursor < len(raw):
        _require(cursor + 8 <= len(raw), "truncated RIFF chunk header")
        tag, size = struct.unpack_from("<4sI", raw, cursor)
        cursor += 8
        _require(tag not in chunks and 0 < size <= len(raw) - cursor, "duplicate or invalid RIFF chunk")
        chunks[tag] = raw[cursor:cursor+size]
        cursor += size
        if size % 2:
            _require(cursor < len(raw) and raw[cursor] == 0, "missing RIFF padding byte")
            cursor += 1
    order = [b"fmt ", b"fact", b"data"] if speech else [b"fmt ", b"data"]
    _require(list(chunks) in (order, order + [b"LIST"]), "unsupported RIFF layout")
    fmt, audio = chunks[b"fmt "], chunks[b"data"]
    # Some RIFF lengths omit the physical pad after an odd data chunk.
    missing = len(raw) - 8 - declared
    _require(missing == 0 or (speech and missing == 1 and len(audio) % 2), "inconsistent RIFF length")
    _require(listed_format == fmt[:16], "bank and RIFF formats disagree")
    if not speech:
        _require(fmt == PCM and not len(audio) % 2, "expected mono PCM16 at 22050 Hz")
        return bytes(audio)
    _require(len(fmt) == 40 and fmt[:16] == MP2 and struct.unpack_from("<HHIH", fmt, 16) == (22, 2, 64000, 8),
             "expected mono MPEG Layer II at 22050 Hz")
    _require(len(chunks[b"fact"]) == 4, "invalid MPEG sample count")
    return bytes(audio), struct.unpack("<I", chunks[b"fact"])[0]


def _decode_voice(decoder, audio, samples):
    # Raw MPEG audio, no container metadata or filename from a data file reaches
    # the decoder. Validate MPEG-2 Layer II, 64 kbit/s, 22050 Hz, mono per frame.
    cursor = 0
    frames = 0
    while cursor < len(audio):
        _require(cursor + 4 <= len(audio), "truncated MPEG header")
        header = struct.unpack_from(">I", audio, cursor)[0]
        _require(header & 0xFFFefcc0 == 0xFFF480c0, "unexpected MPEG frame")
        cursor += 144 * 64000 // RATE + ((header >> 9) & 1)
        frames += 1
    decoded = frames * 1152
    _require(cursor == len(audio) and 0 < samples <= decoded and decoded * 2 + 44 <= WAVE_LIMIT,
             "invalid MPEG length")
    try:
        # ffmpeg's raw MPEG audio demuxer is named mp3, including for Layer II.
        run = subprocess.run([decoder, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "pipe",
                              "-threads", "1", "-f", "mp3", "-c:a", "mp2", "-i", "pipe:0",
                              "-map", "0:a:0", "-c:a", "pcm_s16le", "-threads", "1", "-f", "s16le", "pipe:1"],
                             input=audio, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("voice decoder timed out") from exc
    _require(run.returncode == 0 and len(run.stdout) == decoded * 2, "incomplete voice decode")
    return run.stdout[:samples * 2]


def _canonical(pcm):
    _require(0 < len(pcm) <= WAVE_LIMIT - 44 and not len(pcm) % 2, "invalid PCM length")
    return (struct.pack("<4sI8sI", b"RIFF", len(pcm) + 36, b"WAVEfmt ", 16) + PCM +
            struct.pack("<4sI", b"data", len(pcm)) + pcm)


def import_audio(source, dest, *, ffmpeg=None, speech_4414=False, speech_4413=False, speech_4417=False,
                 speech_4415=False, speech_4416=False, speech_4418=False, speech_4419=False,
                 speech_4420=False, speech_4421=False, speech_4422=False):
    """Import effects and optional BW speech in the order of the opening calls."""
    enabled = (speech_4414, speech_4413, speech_4417, speech_4415, speech_4416, speech_4418,
               speech_4419, speech_4420, speech_4421, speech_4422)
    cues = [57, 58]
    required, present = "--ffmpeg", ffmpeg is not None
    for (text, sample), selected in zip(OPTIONAL_SPEECH, enabled, strict=True):
        _require(type(selected) is bool, f"expected a boolean for speech_{text}")
        _require(not selected or present, f"--speech-{text} requires {required}")
        if selected:
            cues.append(sample)
        required, present = f"--speech-{text}", selected
    source = slots.direct(Path(source))
    dest = Path(dest)
    dest = slots.direct(dest.parent) / dest.name
    _require(source.is_dir() and not dest.is_relative_to(source), "choose a new directory outside Audio")
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(17, "destination already exists", dest)
    effects = _bank(source, SCRIPT, (49, 50, 54))
    files = {f"{number}.wav": _canonical(pcm) for number, pcm in effects.items()}
    if ffmpeg is not None:
        _require(Path(ffmpeg).is_absolute(), "specify a trusted absolute ffmpeg path")
        decoder = slots.direct(Path(ffmpeg))
        _require(decoder.is_file() and not decoder.is_relative_to(source), "choose ffmpeg outside the data folder")
        voices = _bank(source, VILLAGERS, cues)
        for cue in cues:
            files[f"speech/7-{cue}.wav"] = _canonical(_decode_voice(decoder, *voices[cue]))
    with tempfile.TemporaryDirectory(prefix=".audio-", dir=dest.parent) as temp:
        stage = Path(temp) / "audio"
        stage.mkdir(mode=0o700)
        if ffmpeg is not None:
            (stage / "speech").mkdir(mode=0o700)
        for name, data in files.items():
            session._write(stage / name, data, new=True)
        slots.sync_dir(stage)
        slots.publish_directory(stage, dest)
        slots.sync_dir(dest.parent)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="private copy of the BW 1.20 Audio directory")
    parser.add_argument("dest", type=Path, help="new audio directory in the private prepared world")
    parser.add_argument("--ffmpeg", type=Path, help="absolute path to trusted ffmpeg for optional speech")
    required = "--ffmpeg"
    for text, _ in OPTIONAL_SPEECH:
        flag = f"--speech-{text}"
        parser.add_argument(flag, action="store_true", help=f"also decode BW speech {text}, requires {required}")
        required = flag
    args = parser.parse_args(argv)
    try:
        print(import_audio(**vars(args)))
    except (OSError, ValueError) as error:
        parser.error(str(error))


INTRO_CUES = {
    101: (90111, "727bc2f34829797f6f9343892ae34cd3378b1e53fab118aee6040025ca11c9ee"),
    152: (41919, "49c320b0d38245fdef7222c1ffb710adf8db0976592d6f4dfaabe872fed2a6d2"),
}


def check_intro_sound(cue, wave):
    samples, digest = INTRO_CUES[cue]
    _require(len(wave) == 44 + 2 * samples and sha256(wave).hexdigest() == digest,
             f"unverified BW intro effect {cue}")
    return wave


def intro_sounds(source):
    """Read only the two verified bank-5 cues following the BW intro movie."""
    source = slots.direct(Path(source))
    _require(source.is_dir(), "expected the BW Audio directory")
    result = _bank(source, SCRIPT, tuple(INTRO_CUES))
    return {cue: check_intro_sound(cue, _canonical(result[cue])) for cue in INTRO_CUES}


if __name__ == "__main__":
    main()
