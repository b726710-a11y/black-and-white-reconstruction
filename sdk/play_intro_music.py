"""Decode the BW 1.20 SYS44 track 54 from the owner's music bank."""
from hashlib import sha256
from pathlib import Path
import struct
import subprocess

from . import slots


BANK = "Music/Intro/intro.sad"
BANK_SHA256 = "7176c4af29ba959db318846be7ea1e9fb77fb4387191dd473057b51f4a8670cc"
BANK_SIZE = 3207607
FRAME_BYTES = 835
FRAME_COUNT = 3705
RATE = 22050
PCM = struct.pack("<HHIIHH", 1, 2, RATE, RATE * 4, 4, 16)
WAVE_SIZE = FRAME_COUNT * 1152 * 4 + 44


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _track(raw):
    # This bank splits one stereo MPEG-2 Layer II stream into consecutive
    # entries. Reading each entry as an independent RIFF loses continuity.
    _require(len(raw) == BANK_SIZE and raw[:8] == b"LiOnHeAd", "invalid BW music bank")
    cursor = 8
    sections = []
    for tag, size in ((b"LHFileSegmentBankInfo", 532), (b"LHAudioWaveData", FRAME_COUNT * FRAME_BYTES),
                      (b"LHAudioBankSampleTable", 4 + 640 * 177)):
        _require(struct.unpack_from("<32sI", raw, cursor) == (tag.ljust(32, b"\0"), size),
                 "invalid music bank section")
        cursor += 36
        sections.append(memoryview(raw)[cursor:cursor + size])
        cursor += size
    info, audio, table = sections
    _require(cursor == len(raw) and struct.unpack_from("<I", info, 8)[0] == 1 and
             struct.unpack_from("<HH", table) == (177, 0), "unexpected music table")
    offset = 0
    for i in range(177):
        row = 4 + i * 640
        size = (21 if i < 176 else 9) * FRAME_BYTES
        _require(struct.unpack_from("<4I", table, row + 260) == (i + 1, i + 1, size, offset) and
                 table[row + 292:row + 308] == PCM and struct.unpack_from("<I", table, row + 632)[0] == 1,
                 "invalid or reordered music segment")
        offset += size
    _require(offset == len(audio) and all(audio[i:i + 4] == b"\xff\xf4\xc0\x00"
             for i in range(0, offset, FRAME_BYTES)), "invalid MPEG-2 stereo music frame")
    return bytes(audio)


def intro_music(source, *, ffmpeg):
    """Return canonical stereo PCM16 WAV. The caller owns audio/music/54.wav."""
    source = slots.direct(Path(source))
    _require(source.is_dir() and ffmpeg is not None and Path(ffmpeg).is_absolute(),
             "expected an Audio directory and an absolute ffmpeg path")
    decoder = slots.direct(Path(ffmpeg))
    _require(decoder.is_file() and not decoder.is_relative_to(source), "choose ffmpeg outside the data folder")
    raw = slots.read(slots.direct(source / BANK), BANK_SIZE)
    _require(sha256(raw).hexdigest() == BANK_SHA256, "unsupported BW intro music bank")
    audio = _track(raw)
    try:
        # ffmpeg's raw MPEG audio demuxer is named mp3, including for Layer II.
        run = subprocess.run([decoder, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "pipe",
                              "-threads", "1", "-f", "mp3", "-c:a", "mp2", "-i", "pipe:0",
                              "-map", "0:a:0", "-c:a", "pcm_s16le", "-threads", "1", "-f", "s16le", "pipe:1"],
                             input=audio, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=6)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("intro music decoder timed out") from exc
    _require(run.returncode == 0 and len(run.stdout) == WAVE_SIZE - 44, "incomplete music decode")
    return (struct.pack("<4sI8sI", b"RIFF", WAVE_SIZE - 8, b"WAVEfmt ", 16) + PCM +
            struct.pack("<4sI", b"data", WAVE_SIZE - 44) + run.stdout)
