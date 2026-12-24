"""Normalisation shared by the gazetteer and user input."""
from __future__ import annotations

import re
import unicodedata

TYPES = {
    "p": "phuong", "f": "phuong", "ph": "phuong", "phg": "phuong", "x": "xa", "tt": "thitran",
    "q": "quan", "h": "huyen", "tx": "thixa", "tp": "thanhpho", "t": "tinh",
}
TYPE_WORDS = {"phuong", "xa", "thitran", "quan", "huyen", "thixa", "thanhpho", "tinh"}
ACCENTED_TYPES = {"phường", "xã", "quận", "huyện", "tỉnh"}
PAIRS = {("thi", "tran"): "thitran", ("thi", "xa"): "thixa", ("thanh", "pho"): "thanhpho"}


def is_type(plain: str, accented: str) -> bool:
    """"Phường" is a type, but "Phượng" in "Phượng Sơn" is part of a name."""
    return plain in TYPE_WORDS and (accented.isascii() or accented in ACCENTED_TYPES or plain in PAIRS.values())


def strip_accents(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower()).replace("đ", "d")
    return "".join(c for c in text if not unicodedata.combining(c))


TELEX = re.compile(r"aa|ee|oo|dd|aw|ow|uw")


def untelex(text: str) -> str:
    """Undo raw Telex typing such as "phuwowngf" when the text shows signs of it."""
    if not text.isascii() or not TELEX.search(text.lower()):
        return text
    text = re.sub(r"([aeod])\1", r"\1", text.lower())
    text = re.sub(r"([aou])w", r"\1", text)
    return re.sub(r"(?<=[a-z]{2})[sfrxj]\b", "", text)


def tokens(text: str) -> tuple[list[str], list[str]]:
    """Plain tokens (type words expanded) and the same tokens with their accents."""
    text = unicodedata.normalize("NFC", untelex(text).lower())
    accented = re.findall(r"[^\W\d_]+|\d+", text)
    plain, kept = [], []
    i = 0
    while i < len(accented):
        raw = strip_accents(accented[i])
        following = strip_accents(accented[i + 1]) if i + 1 < len(accented) else ""
        if (raw, following) in PAIRS:
            plain.append(PAIRS[raw, following])
            kept.append(accented[i] + accented[i + 1])
            i += 2
            continue
        if raw.isdigit():
            raw = str(int(raw))
        elif raw in TYPES and following:
            raw = TYPES[raw]
        else:
            # "tphcm", "phuongbenthanh": separate a type glued to its name.
            for prefix in ("thanhpho", "thitran", "thixa", "phuong", "huyen", "quan", "tinh", "tp"):
                if raw.startswith(prefix) and len(raw) >= len(prefix) + 3:
                    plain.append(TYPES.get(prefix, prefix))
                    kept.append("")
                    raw = raw[len(prefix):]
                    break
        plain.append(raw)
        kept.append(accented[i])
        i += 1
    return plain, kept
