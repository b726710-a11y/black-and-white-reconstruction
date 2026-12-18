"""Only original stack records and throw-away profiles."""
from pathlib import Path
import tempfile
import unittest

from tools import influence_probe, property_probe, time_scope
from tools.property_probe import bits


def sample(values):
    result = []
    for raw in (0, 1):
        for dx, value in zip(influence_probe.OFFSETS, values):
            result.extend(("POP", word) for word in (bits(512.), 0, bits(512.+dx), raw, bits(1.)))
            result.append(("PUSH", bits(value), 2))
    return result


class ObservationTests(unittest.TestCase):
    def test_influence_rejects_replayed_or_different_signals(self):
        positive = sample([1., .25, 0.])
        first = sample([0.]*3)
        first.extend(("POP", word) for word in (bits(512.), 0, bits(512.), 0, 1))
        first.append(("PUSH", 18, 4))
        first.extend(("POP", word) for word in (0, 0, bits(30.), 18))
        first.append(("PUSH", 29, 4))
        frames = {2:first+positive, 3:positive}
        check = influence_probe.readings
        self.assertEqual(check(frames, {110:positive}), [bits(1.), bits(.25), 0]*2)
        for after in ({}, {110:positive,111:positive}, {110:positive[:-1]},
                      {110:sample([1., .5, 0.])}, {110:positive+[("POP", 1)]}):
            with self.assertRaises(ValueError):
                check(frames, after)
        for i, bad in ((41, ("PUSH", 0, 4)), (45, ("POP", 29)), (46, ("PUSH", 18, 4)),
                       (46, ("PUSH", 29, 2))):
            wrong = {2:frames[2].copy(), 3:positive}
            wrong[2][i] = bad
            with self.assertRaises(ValueError):
                check(wrong, {110:positive})

    def test_only_same_program_can_reopen_experiment(self):
        with tempfile.TemporaryDirectory() as work:
            for profile in ("bw120", "ci"):
                root = Path(work)/profile
                source = root/"game"/property_probe.TARGETS[profile]
                source.parent.mkdir(parents=True)
                source.write_bytes(b"untouched")
                for name, generator in (("scope", time_scope), ("influence", influence_probe)):
                    scratch = root/name
                    scratch.mkdir()
                    def setup(resume):
                        return property_probe.mount_probe(["--chdir", "/"], root, scratch, profile,
                                                          objects=name, resume=resume)
                    self.assertEqual(setup(False)[0], "--ro-bind")
                    marker = scratch/"marker.chl"
                    self.assertEqual(marker.read_bytes(), generator.program(profile)[0])
                    if name == "influence":
                        self.assertEqual(setup(True)[1], marker)
                    else:
                        with self.assertRaises(ValueError):
                            setup(True)
                    marker.write_bytes(b"other")
                    with self.assertRaises(ValueError):
                        setup(True)
                    self.assertEqual(source.read_bytes(), b"untouched")
