import time


def utc_ts() -> float:
    return time.time()


def format_ts(ts: float | None = None) -> str:
    if ts is None:
        ts = time.time()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts))
