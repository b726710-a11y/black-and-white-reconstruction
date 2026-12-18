"""Synthetic CI companion clock, pair and refusal checks without private inputs."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tools.ci_opening_probe import FACTOR, advance, f32
from tools.property_probe import bits


HARNESS = r"""
#include "engine/companion_strength.hpp"
#include <cassert>
#include <iostream>

using namespace chl;
using namespace chl::entry;
struct Cell {
    Word type,bits;
    bool operator==(const Cell&) const = default;
};

int main(int argc,char** argv) {
    assert(argc==3);
    const std::string mode(argv[1]);
    const Word prior=std::stoul(argv[2]);
    CompanionStrength x;
    if (mode!="missing") {
        try {
            x.bind(std::cin);
        } catch (const std::runtime_error&) {
            assert(!x.ready());
            std::cout << "rejected";
            return 0;
        }
    }
    const Word id=91,unit=std::bit_cast<Word>(1.f);
    const Instruction get{5,1,2,18,0},set{5,1,2,19,0};
    std::vector<Cell> stack{{1,18},{4,id},{1,18},{4,id}};
    const auto original=stack;
    x.capture(id,prior);
    if (mode=="missing" || mode=="wrong") {
        assert(!x.current(id));
        x.begin_pair(id);
        assert(std::string_view(x.property(id,get,stack))=="companion_strength_draw_unverified");
        assert(stack==original);
        std::cout << "pending";
        return 0;
    }
    assert(x.current(id) && !x.current(id+1));
    const Word sample=*x.current(id);
    assert(x.property(id+1,get,stack) && stack==original);
    assert(x.property(id,get,stack) && stack==original);
    assert(x.property(id,set,stack) && stack==original);
    if (mode=="single") {
        stack.resize(2);
        assert(!x.property(id,Instruction{5,1,0,18,0},stack));
        assert(stack.size()==1 && stack[0].type==2 && stack[0].bits==sample);
    } else {
        x.begin_pair(id);
        stack[3].bits=id+1;
        const auto bad=stack;
        assert(x.property(id,get,stack) && stack==bad);
        stack=original;
        assert(!x.property(id,get,stack));
        assert(stack.size()==3 && stack[0]==original[0] && stack[1]==original[1]);
        assert(stack[2].type==2 && stack[2].bits==sample);
        const auto unchanged=stack;
        assert(x.property(id,set,stack) && stack==unchanged && x.current(id)==sample);
        stack[2].bits=unit;
        assert(!x.property(id,set,stack) && stack.empty() && x.current(id)==unit);
    }
    x.begin_pair(id);
    stack=original;
    assert(x.property(id,get,stack) && stack==original);
    std::cout << sample;
}
"""


def calibration(prior):
    before = prior
    for _ in range(1508):
        before = advance(before)
    return f"14\t{prior}\t{before}\t{bits(.58)}\n", before


class CompanionStrengthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.binary = Path(tmp.name) / "strength"
        compiler = shutil.which("g++-14") or "g++"
        subprocess.run([compiler, "-std=c++20", "-I", Path(__file__).resolve().parents[1],
                        "-x", "c++", "-", "-o", cls.binary],
                       input=HARNESS, text=True, check=True, timeout=18)

    def simulate(self, row, prior, mode="pair"):
        return subprocess.run([self.binary, mode, str(prior)], input=row, text=True,
                              check=True, stdout=subprocess.PIPE, timeout=3).stdout

    def test_two_draws_and_unit_write(self):
        for prior in (13, advance(13), 0xFFFFFFFF):
            row, before = calibration(prior)
            second = advance(advance(before))
            delta = f32(f32((second % 65535) * f32(.2)) * FACTOR)
            expected = bits(f32(f32(f32(.58) + delta) - f32(.1)))
            for mode in ("pair", "single"):
                self.assertEqual(self.simulate(row, prior, mode), str(expected))

    def test_unavailable_clock_leaves_call_pending(self):
        self.assertEqual(self.simulate("", 1, "missing"), "pending")
        self.assertEqual(self.simulate(calibration(2)[0], 1, "wrong"), "pending")

    def test_malformed_or_unsupported_clock(self):
        row, before = calibration(13)
        for bad in ("", row[:-1], row * 2, "0" + row, row.replace("14\t", "15\t", 1),
                    row.replace("\t13\t", "\t4294967296\t"),
                    row.replace(str(before), str(advance(before))),
                    row.replace(str(bits(.58)), str(bits(.59)))):
            with self.subTest(row=bad):
                self.assertEqual(self.simulate(bad, 13), "rejected")
