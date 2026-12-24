"""Convert a table of addresses."""
from __future__ import annotations

import io

import pandas as pd

from .model import Converter

MAX_ROWS = 2000
STATUS = {"chac_chan": "Chắc chắn", "can_chon": "Cần chọn", "khong_ro": "Không rõ"}


def read_table(data: bytes) -> pd.DataFrame:
    try:
        table = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, encoding="utf-8-sig")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise ValueError("Không đọc được file. Hãy lưu dạng CSV UTF-8.") from error
    if table.empty:
        raise ValueError("File không có dòng nào")
    return table


def convert_table(converter: Converter, table: pd.DataFrame, column: str = "dia_chi") -> list[dict]:
    if column not in table:
        raise ValueError(f"Không có cột {column!r}. Các cột trong file: {', '.join(table.columns)}")
    if len(table) > MAX_ROWS:
        raise ValueError(f"Mỗi lần xử lý tối đa {MAX_ROWS} dòng")
    rows = []
    for text in table[column]:
        try:
            result = converter.convert(text)
            rows.append({"input": text, "status": result.status, "choices": [f"{c['ward']}, {c['province']}" for c in result.choices],
                         "old": [o["address"] for o in result.old]})
        except ValueError as error:
            rows.append({"input": text, "status": "khong_ro", "choices": [], "old": [str(error)]})
    return rows


def to_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame({
        "dia_chi": [r["input"] for r in rows],
        "trang_thai": [STATUS[r["status"]] for r in rows],
        "dia_chi_moi": [r["choices"][0] if r["status"] == "chac_chan" else "" for r in rows],
        "cac_kha_nang": [" | ".join(r["choices"]) for r in rows]})
