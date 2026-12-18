"""Convert a local BW 1.20 INTRO.bik to a new, optional Theora file for display."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess

from . import session, slots


FILE = "intro.ogv"
SOURCE_SIZE = 16223756
SOURCE_SHA256 = "0ecfe5bc17c55a43199af1b8c203aded318ffe452d27fba4a7a97ef0595d8fa9"
# One silent Theora stream at 640x360, 24/1 fps, 1601 complete frames.
# Pin the verified bitexact encoding so reimport never needs a media tool.
LIMIT = 21417455
SHA256 = "4984a5db2a39902de6c8a0d214692a2e1e5695f678b2102b27442a5f766dd7ea"


def validate(data: bytes) -> bytes:
    """Accept only the verified complete display file."""
    if type(data) is not bytes or len(data) != LIMIT or sha256(data).hexdigest() != SHA256:
        raise ValueError("unverified BW intro.ogv")
    return data


def _encode(ffmpeg, raw):
    # Keyframes throughout keep static pictures explicit. Interframe encoding
    # would replace some of them with zero-length Theora repeat packets.
    flags = ["-threads", "1", "-fflags", "+bitexact", "-flags:v", "+bitexact"]
    command = [
        ffmpeg, "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1",
        "-filter_complex_threads", "1", *flags, "-protocol_whitelist", "pipe",
        "-f", "bink", "-i", "pipe:0", "-map", "0:v:0", "-an", "-sn", "-dn",
        "-map_metadata", "-1", "-map_chapters", "-1", "-c:v", "libtheora",
        "-q:v", "9", "-pix_fmt", "yuv420p", "-g", "1", *flags, "-serial_offset", "1",
        "-fs", str(LIMIT + 65536), "-f", "ogv", "pipe:1",
    ]
    try:
        run = subprocess.run(command, input=raw, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=120)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("BW intro conversion timed out") from exc
    if run.returncode:
        raise ValueError("BW intro conversion failed, check ffmpeg Bink and libtheora support")
    return validate(run.stdout)


def import_intro(source, dest, *, ffmpeg):
    """Read the selected file once. Publish the verified conversion without replacing files."""
    source = slots.direct(Path(source))
    dest = Path(dest)
    dest = slots.direct(dest.parent) / dest.name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(17, "destination already exists", dest)
    if ffmpeg is None or not Path(ffmpeg).is_absolute():
        raise ValueError("specify a trusted absolute ffmpeg path")
    ffmpeg = slots.direct(Path(ffmpeg))
    if not ffmpeg.is_file() or ffmpeg.samefile(source):
        raise ValueError("choose a separate ffmpeg executable")
    raw = slots.read(source, SOURCE_SIZE)
    if len(raw) != SOURCE_SIZE or sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("unverified BW 1.20 INTRO.bik")
    session._write(dest, _encode(ffmpeg, raw), new=True)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local BW 1.20 INTRO.bik")
    parser.add_argument("dest", type=Path, help="new intro.ogv in the private world")
    parser.add_argument("--ffmpeg", type=Path, required=True, help="absolute path to trusted ffmpeg")
    args = parser.parse_args(argv)
    try:
        print(import_intro(**vars(args)))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
