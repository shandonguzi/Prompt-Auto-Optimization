from __future__ import annotations

import csv
import json
import os
from typing import Any, Iterable, Mapping

from autoprompt_opt.dataio.schema import DataRow

REQUIRED_FIELDS = {"Q", "A"}


def _parse_meta(value: str | None) -> dict | None:
    if not value:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


def _normalize_context(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []

    messages: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role", "")).strip()
        content = str(item.get("content", "")).strip()
        if not role or not content:
            continue
        messages.append({"role": role, "content": content})
    return messages


def _parse_context(value: Any) -> list[dict[str, str]]:
    if value is None:
        return []
    if isinstance(value, float):
        # NaN in xlsx appears as float
        if value != value:
            return []
    if isinstance(value, list):
        return _normalize_context(value)

    text = str(value).strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return []
    return _normalize_context(parsed)


def _render_template(template: str, values: dict[str, str]) -> str:
    text = template
    for key, value in values.items():
        text = text.replace(f"{{{{{key}}}}}", value)
    return text


def _validate_fields(columns: Iterable[str]) -> None:
    col_set = set(columns)
    if REQUIRED_FIELDS.issubset(col_set):
        return
    raise ValueError("Dataset must contain fields: Q, A (optional: context, id, tags, meta)")


def _build_row(
    row: Mapping[str, Any],
    *,
    user_prompt_template: str,
) -> DataRow:
    q = str(row.get("Q", "")).strip()
    a = str(row.get("A", "")).strip()
    context = _parse_context(row.get("context"))

    render_values = {
        "Q": q,
        "A": a,
        "context": json.dumps(context, ensure_ascii=False),
    }
    user_prompt = _render_template(user_prompt_template, render_values).strip()
    if not user_prompt:
        user_prompt = q

    return DataRow(
        system_prompt="",
        user_prompt=user_prompt,
        answer=a,
        context=context,
        id=(str(row.get("id")).strip() if row.get("id") is not None else None) or None,
        tags=(str(row.get("tags")).strip() if row.get("tags") is not None else None) or None,
        meta=_parse_meta(row.get("meta")),
    )


def read_dataset(
    path: str,
    fmt: str | None = None,
    sheet_name: str | None = None,
    user_prompt_template: str = "{{Q}}",
) -> list[DataRow]:
    if fmt is None:
        fmt = os.path.splitext(path)[1].lstrip(".").lower()

    if fmt == "csv":
        return _read_csv(path, user_prompt_template=user_prompt_template)
    if fmt in {"xlsx", "xls"}:
        return _read_xlsx(path, sheet_name, user_prompt_template=user_prompt_template)
    raise ValueError(f"Unsupported format: {fmt}")


def _read_csv(
    path: str,
    *,
    user_prompt_template: str,
) -> list[DataRow]:
    rows: list[DataRow] = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        _validate_fields(reader.fieldnames or [])
        for row in reader:
            rows.append(_build_row(row, user_prompt_template=user_prompt_template))
    return rows


def _read_xlsx(
    path: str,
    sheet_name: str | None,
    *,
    user_prompt_template: str,
) -> list[DataRow]:
    try:
        import pandas as pd
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("pandas is required to read xlsx files") from exc

    df = pd.read_excel(path, sheet_name=sheet_name or 0)
    _validate_fields(df.columns)
    rows: list[DataRow] = []
    for _, row in df.iterrows():
        rows.append(_build_row(row, user_prompt_template=user_prompt_template))
    return rows
