import difflib
from typing import Iterable


def compute_diff(old: str, new: str) -> str:
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    diff = difflib.unified_diff(old_lines, new_lines, fromfile="old", tofile="new")
    return "".join(diff)


def next_version(versions: Iterable[str]) -> str:
    nums = []
    for v in versions:
        if v.startswith("v") and v[1:].isdigit():
            nums.append(int(v[1:]))
    if not nums:
        return "v0"
    return f"v{max(nums) + 1}"
