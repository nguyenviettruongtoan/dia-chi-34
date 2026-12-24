"""Old administrative units with search names, and where each one went in 2025."""
from __future__ import annotations

import json
from collections import defaultdict
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd

from .text import strip_accents

DATA = Path(__file__).with_name("data")
PROVINCE_ALIASES = {
    "Thành phố Hồ Chí Minh": ["hcm", "saigon", "sg", "hcmc"], "Thành phố Hà Nội": ["hn", "hanoi"],
    "Tỉnh Bà Rịa - Vũng Tàu": ["brvt", "vungtau", "bariavt"], "Thành phố Đà Nẵng": ["dn", "dng"],
    "Tỉnh Thừa Thiên Huế": ["hue", "tthue", "tth"], "Thành phố Hải Phòng": ["hp"], "Thành phố Cần Thơ": ["ct"],
    "Tỉnh Bình Dương": ["bd"], "Tỉnh Đắk Lắk": ["daklak", "dlak", "daclac"], "Tỉnh Đắk Nông": ["daknong", "dacnong"],
    "Tỉnh Thanh Hóa": ["thoa"], "Tỉnh Nghệ An": ["na"], "Tỉnh Quảng Ninh": ["qn"],
}


def compact(text) -> str:
    return "".join(c for c in strip_accents(str(text)) if c.isalnum())


class Names:
    """Unique search names and, for every row, which names may refer to it."""

    def __init__(self, options: list[list[str]]):
        self.names = sorted({name for row in options for name in row})
        index = {name: i for i, name in enumerate(self.names)}
        width = max(map(len, options))
        self.rows = np.array([[index[n] for n in row] + [index[row[0]]] * (width - len(row)) for row in options])
        self.numeric = np.array([n.isdigit() for n in self.names])


class Gazetteer:
    def __init__(self, folder: Path = DATA):
        self.units = pd.read_csv(folder / "units.csv.gz", dtype=str, keep_default_na=False)
        mapping = pd.read_csv(folder / "mapping.csv.gz", dtype={"new_code": str}, keep_default_na=False)
        self.targets: dict[str, list[dict]] = defaultdict(list)
        for row in mapping.itertuples():
            self.targets[row.key].append({"ward": row.new_ward, "province": row.new_province,
                                          "code": row.new_code, "default": bool(row.is_default)})
        if set(self.targets) != set(self.units.key):
            raise ValueError("Unit list and mapping do not match")

    @staticmethod
    def _aliases(value: str) -> list[str]:
        types = ("phuong", "xa", "thitran", "quan", "huyen", "thixa", "thanhpho")
        names = json.loads(value) if value else []
        full = [n for n in names if n.startswith(types)]
        # Aliases come in pairs, with and without the type word; keep the short form.
        return [n for n in names if n not in full] or full

    @cached_property
    def wards(self) -> Names:
        return Names([[compact(w or d)] + self._aliases(a)
                      for w, d, a in zip(self.units.ward_short, self.units.district_short, self.units.ward_alias)])

    @cached_property
    def districts(self) -> Names:
        return Names([[compact(d)] + self._aliases(a) for d, a in zip(self.units.district_short, self.units.district_alias)])

    @cached_property
    def provinces(self) -> Names:
        return Names([[compact(s)] + PROVINCE_ALIASES.get(p, []) for p, s in zip(self.units.province, self.units.province_short)])
