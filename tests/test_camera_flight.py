"""BW camera interpolation on generated, stationary-endpoint paths."""
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DRIVER = r"""
#include "camera_follow.hpp"
#include <iostream>
int main(int argc,char**) {
    using namespace chl::entry;
    if (argc>1) {
        CameraFollow view{};
        view.replacements=2;
        using Point=CameraFollow::Pose::value_type;
        Point start{},end{std::bit_cast<chl::Word>(20.f),0,0};
        std::array<std::optional<Point>,2> cut{start,end};
        if (!view.set_path(0,1,end,start,40) || !view.set_path(1,1,start,end,20)) return 4;
        if (view.sea_path(1,10,start,3,cut) || !view.sea_path(0,10,end,3,cut)) return 5;
        if (view.sea_path(1,19,start,5,cut)) return 6;
        for (int i=11;i<=39;++i) {
            view.departure[0].sample_us(i,80000);
            if (i==20 && !view.sea_path(1,20,start,5,cut)) return 7;
            if (i>20) view.departure[1].sample_us(i,80000);
        }
        std::array<float,3> velocity{};
        const auto before=view.departure[0].sample(39,0,&velocity);
        const auto focus=view.departure[1].sample(39,1);
        if (!before || !focus || velocity[0]<=0 || *focus==end) return 8;
        if (view.sea_path(0,38,start,3,cut) || !view.sea_path(0,39,start,3,cut)) return 9;
        const auto& redirect=view.departure[0].paths[0].value();
        if (redirect.start!=*before || redirect.velocity!=velocity ||
            view.departure[1].sample(39,1)!=focus || view.sea_path(0,40,start,3,cut)) return 10;
        return 0;
    }
    CameraFlight flight;
    chl::Word elapsed;
    CameraFlight::Path path;
    while (std::cin >> flight.duration >> elapsed) {
        for (auto& x : path.start) std::cin >> x;
        for (auto& x : path.end) std::cin >> x;
        if (!std::cin) return 2;
        flight.paths[1] = path;
        flight.binary_seconds=true;
        flight.samples[1] = std::bit_cast<chl::Word>(float(elapsed)/1000.f);
        auto value = flight.sample(1, 1);
        if (!value) return 3;
        for (auto x : *value) std::cout << x << ' ';
        std::cout << '\n';
    }
}
"""


def bits(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]


def single(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]


@unittest.skipUnless(shutil.which("g++"), "C++20 compiler required")
class FlightRounding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.binary = Path(work.name) / "flight"
        subprocess.run(["g++", "-std=c++20", "-ffp-contract=off", "-I", ROOT / "engine",
                        "-x", "c++", "-", "-o", cls.binary], input=DRIVER.encode(),
                       check=True, timeout=20)

    def samples(self, duration, times, path=(0., 1., -4., 1., 0., -4.)):
        path = " ".join(str(bits(x)) for x in path)
        data = "".join(f"{duration} {t} {path}\n" for t in times)
        out = subprocess.run([self.binary], input=data, text=True, capture_output=True,
                             timeout=5, check=True)
        return [list(map(int, row.split())) for row in out.stdout.splitlines()]

    def test_delayed_focus_and_continuous_redirect(self):
        subprocess.run([self.binary, "cut"], timeout=5, check=True)

    def test_float_seconds_in_both_directions(self):
        for duration in (2000, 24000):
            times = [0, duration // 2, duration, *range(13, duration, 137)]
            from tools.camera_flight_probe import trajectory
            forward = trajectory(duration // 1000, 0., 1.)
            back = trajectory(duration // 1000, 1., 0.)
            expected = []
            for t in times:
                seconds = single(t / 1000)
                expected.append([bits(forward(seconds)), bits(back(seconds)), bits(-4.)])
            self.assertEqual(self.samples(duration, times), expected)

    def test_derivatives_and_endpoints(self):
        from tools.camera_flight_probe import derivatives
        self.assertEqual(list(map(bits, derivatives(2))), [0x403ffffd, 0xc0bffffd, 0x408ffffe])
        self.assertEqual(list(map(bits, derivatives(24))), [0x3caaaaab, 0xbb638e39, 0x39638e39])
        self.assertEqual(self.samples(2000, [1000])[0][0], 0x3f2ffffe)
        end = (0.00006, -0.00006, -0.)
        path = (3000., -3000., 30., *end)
        self.assertEqual(self.samples(2000, [2000, 2001], path), [list(map(bits, end))] * 2)

    def test_estimator_accepts_only_consistent_x(self):
        from tools.camera_flight_probe import infer_x, trajectory
        position = trajectory(24, 10., 930.)
        for t in (0., single(.17421), single(9.81234), single(19.1215), 24.):
            x = position(t)
            observed, radius = infer_x(x, 10., 930., 24)
            self.assertLessEqual(abs(radius), 64)
            self.assertEqual(position(observed), x)
        for x in (-1., float("nan"), 931.):
            with self.assertRaises(ValueError):
                infer_x(x, 10., 930., 24)
