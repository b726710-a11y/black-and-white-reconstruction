"""Private integration for the local Fedora installation."""
from functools import lru_cache

from lab.catalog import identify, read7
from lab.verify import LAB, ROOT
from tools.inventory import stamp


@lru_cache(maxsize=1)
def verified(path, original):
    return identify(path)


def landscape(name):
    source = LAB / "patched-state.qcow2"
    before = verified(source, stamp(source.lstat()))
    raw = read7(source, "x", ROOT+name)
    if before != stamp(source.lstat()):
        raise ValueError("Imaginea s-a schimbat în timpul citirii.")
    return raw
