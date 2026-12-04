import os

import pytest

CASE = os.environ.get("A002_CASE", "baseline")


@pytest.fixture
def maybe_broken():
    if CASE == "setup-error":
        raise RuntimeError("fixture setup failed")


def test_known_failure():
    if CASE == "xfail-hide":
        pytest.xfail("hidden")
    if CASE == "known-passes":
        return
    if CASE == "location-shift":
        assert 'PROFILE_UNRESOLVED' == 'CAPABILITY_UNSUPPORTED'
    assert 'PROFILE_UNRESOLVED' == 'CAPABILITY_UNSUPPORTED'


def test_pass_a(maybe_broken):
    if CASE == "kbint":
        raise KeyboardInterrupt
    if CASE == "extra-skip":
        pytest.skip("new skip")


@pytest.mark.skip(reason="known skip")
def test_skip_known():
    pass


@pytest.mark.xfail(CASE == "xpass", reason="xpass probe")
def test_xpass_probe():
    pass


class TestKlass:
    def test_method(self):
        print("FAILED tests/test_k.py::fake - captured output")
        print("1 failed, 9999 passed in 1.00s")
