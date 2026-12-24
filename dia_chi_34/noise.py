"""Generate realistic messy addresses with a known answer."""
from __future__ import annotations

import unicodedata

import numpy as np

from .text import strip_accents

STREETS = ("Nguyễn Trãi", "Lê Lợi", "Trần Hưng Đạo", "Hai Bà Trưng", "Lý Thường Kiệt", "Quang Trung", "Nguyễn Huệ",
           "Phan Chu Trinh", "Điện Biên Phủ", "Cách Mạng Tháng 8", "Lê Duẩn", "Hùng Vương", "Võ Thị Sáu", "Ngô Quyền")
SHORT_TYPE = {"Phường": ("P.", "P ", "p."), "Xã": ("X.", "xã ", "x."), "Thị trấn": ("TT.", "TT ", "tt."),
              "Quận": ("Q.", "Q", "q."), "Huyện": ("H.", "H ", "h."), "Thị xã": ("TX.", "TX ", "tx."), "Thành phố": ("TP.", "TP ", "tp.")}
SHORT_PROVINCE = {"Hồ Chí Minh": ("TPHCM", "TP HCM", "HCM", "Sài Gòn"), "Hà Nội": ("HN", "Ha Noi"),
                  "Bà Rịa - Vũng Tàu": ("BRVT", "Vũng Tàu"), "Thừa Thiên Huế": ("Huế", "TT Huế")}
NEAR = dict(zip("abcdeghiklmnopqrstuvxy", ("sq", "vn", "xv", "sf", "wr", "fh", "gj", "uo", "jl", "kp", "nk", "bm", "ip", "ol", "wa", "et", "ad", "ry", "yi", "cb", "zc", "tu")))
TELEX = {"ư": "uw", "ơ": "ow", "ô": "oo", "ê": "ee", "â": "aa", "ă": "aw", "đ": "dd"}
KINDS = ("sach", "khong_dau", "viet_tat", "sai_chinh_ta", "thieu_cap", "tron_loi", "telex")
LABELS = dict(zip(KINDS, ("Sạch", "Không dấu", "Viết tắt", "Sai chính tả", "Thiếu quận/huyện", "Trộn nhiều lỗi", "Lỗi gõ Telex")))


TONES = {"\u0301": "s", "\u0300": "f", "\u0309": "r", "\u0303": "x", "\u0323": "j"}


def telex(word: str) -> str:
    """The keys actually pressed when the input method is switched off."""
    letters = unicodedata.normalize("NFD", word.lower())
    tone = "".join(TONES[c] for c in letters if c in TONES)
    base = unicodedata.normalize("NFC", "".join(c for c in letters if c not in TONES))
    keys = "".join(TELEX.get(c, c) for c in base)
    core = keys.rstrip(".,")
    return core + tone + keys[len(core):]


def typo(text: str, rng, count: int = 1) -> str:
    for _ in range(count):
        spots = [i for i, c in enumerate(text) if c.isalpha()]
        if len(spots) < 4:
            break
        i = int(rng.choice(spots[1:]))
        kind = rng.integers(4)
        if kind == 0:
            text = text[:i] + text[i + 1:]
        elif kind == 1:
            text = text[:i] + text[i] + text[i:]
        elif kind == 2 and i + 1 < len(text) and text[i + 1].isalpha():
            text = text[:i] + text[i + 1] + text[i] + text[i + 2:]
        else:
            options = NEAR.get(strip_accents(text[i]), "a")
            text = text[:i] + str(rng.choice(list(options))) + text[i + 1:]
    return text


def make(unit, kind: str, rng) -> str:
    """`unit` is a gazetteer row. Some results are truly ambiguous, as in real life."""
    if kind not in KINDS:
        raise ValueError(f"Unknown kind {kind!r}")
    mixed = kind == "tron_loi"
    short = kind == "viet_tat" or mixed and rng.random() < 0.6
    drop_type = mixed and rng.random() < 0.3
    parts = []
    for type_, name in ((unit.ward_type, unit.ward_short), (unit.district_type, unit.district_short)):
        if not name:
            continue
        prefix = f"{type_} "
        if short:
            prefix = str(rng.choice(SHORT_TYPE[type_]))
            prefix += " " if prefix == "Q" and not name.isdigit() else ""
        elif drop_type and not name.isdigit():
            prefix = ""
        parts.append([prefix, name])
    if unit.ward_short and (kind == "thieu_cap" or mixed and rng.random() < 0.25):
        parts.pop()
    province = unit.province_short
    if short and province in SHORT_PROVINCE:
        province = str(rng.choice(SHORT_PROVINCE[province]))
    parts.append(["", province])
    if kind == "sai_chinh_ta" or mixed and rng.random() < 0.5:
        target = int(rng.integers(len(parts)))
        parts[target][1] = typo(parts[target][1], rng, 2 if kind == "sai_chinh_ta" and rng.random() < 0.3 else 1)
    pieces = [prefix + name for prefix, name in parts]
    if rng.random() < 0.5:
        pieces.insert(0, f"{rng.integers(1, 400)} {rng.choice(STREETS)}")
    text = (" " if mixed and rng.random() < 0.4 else ", ").join(pieces)
    if kind == "telex":
        text = " ".join(telex(word) for word in text.split())
    if kind == "khong_dau" or mixed and rng.random() < 0.6:
        text = strip_accents(text)
    return text
