"""The kernel package's speed-test: sums with known results, that find a processor which makes mistakes."""
import re
import select
import subprocess
import time

import pytest

from conftest import RELEASE

KINDS = ("int", "float", "neon", "memory")


@pytest.fixture(scope="module")
def program(kernel_tree):
    return ["qemu-arm", "-L", "/usr/arm-linux-gnueabihf", str(kernel_tree / "usr/lib/gs-kernel" / RELEASE / "speed-test")]


def sums_of(program):
    return subprocess.run(program + ["sums"], capture_output=True, text=True, check=True, timeout=60).stdout


@pytest.fixture(scope="module")
def sums(program):
    return sums_of(program).split()


def start(program, *words):
    return subprocess.Popen(program + ["run", *words], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)


def line(p, seconds=60):
    assert select.select([p.stdout], [], [], seconds)[0], "it said nothing"
    return p.stdout.readline().strip()


def test_sums_are_the_same_every_time(program, sums):
    again = sums_of(program)
    assert again.split() == sums and re.fullmatch(r"[0-9a-f]{8}( [0-9a-f]{8}){3}\n", again)
    assert len(set(sums)) == 4 and "00000000" not in sums


def test_the_right_sums_go_on_and_a_closed_input_ends_it(program, sums):
    p = start(program, *sums)
    try:
        assert [line(p), line(p)] == ["round 1", "round 2"]
        assert p.poll() is None
        p.stdin.close()
        begun = time.monotonic()
        assert p.wait(5) == 0 and time.monotonic() - begun < 5
    finally:
        p.kill()


@pytest.mark.parametrize("n", range(4))
def test_one_wrong_sum_is_found(program, sums, n):
    wrong = list(sums)
    wrong[n] = wrong[n][:-1] + ("0" if wrong[n][-1] != "0" else "1")
    p = start(program, *wrong)
    try:
        assert re.fullmatch(r"wrong [0-3] " + KINDS[n], line(p))
        assert p.wait(10) == 1
    finally:
        p.kill()


@pytest.mark.parametrize("words", [[], ["run"], ["run", "1", "2", "3"], ["run", "x", "y", "z", "0"], ["what"]])
def test_anything_else_is_refused(program, words):
    assert subprocess.run(program + words, stdin=subprocess.DEVNULL, capture_output=True, timeout=30).returncode == 2
