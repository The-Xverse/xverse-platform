import os


def test_same_name():
    if os.environ.get("A002_CASE") == "dup-fail":
        assert 'PROFILE_UNRESOLVED' == 'CAPABILITY_UNSUPPORTED'
