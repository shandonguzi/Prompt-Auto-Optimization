def format_progress(current: int, total: int, width: int = 24) -> str:
    if total <= 0:
        return "[------------------------] 0/0 (0.0%)"
    bounded = min(max(current, 0), total)
    ratio = bounded / total
    filled = int(width * ratio)
    bar = "#" * filled + "-" * (width - filled)
    return f"[{bar}] {bounded}/{total} ({ratio * 100:.1f}%)"
