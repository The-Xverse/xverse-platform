import os

if os.environ.get("A002_CASE") == "collect-error":
    raise ImportError("collection failed")


def test_collected():
    pass
