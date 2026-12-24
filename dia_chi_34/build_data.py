"""Rebuild data/units.csv.gz and data/mapping.csv.gz from the MIT-licensed vietnamadminunits package."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

DATA = Path(__file__).with_name("data")


def build(package: Path) -> None:
    source = json.loads((package / "data/converter_2025.json").read_text(encoding="utf-8"))
    with sqlite3.connect(package / "data/dataset.db") as db:
        old = pd.read_sql("select * from admin_units_legacy", db)
        new = pd.read_sql("select * from admin_units", db)
    # Numbered units are stored as "Phường 9"; keep only the number so types are handled in one place.
    for level in ("ward", "district"):
        old[level + "Short"] = old[level + "Short"].str.replace(r"^(?:Phường|Quận)\s+(?=\d+$)", "", regex=True)
    for level in ("ward", "district", "wardShort", "districtShort"):
        old[level] = old[level].str.replace(r"\s*\((?:Huyện|Thị trấn|Thị xã|Thành phố|Xã|Phường)\)$", "", regex=True)
    old["key"] = old.provinceKey + "_" + old.districtKey + "_" + old.wardKey.fillna("")
    columns = {"key": "key", "province": "province", "provinceShort": "province_short", "district": "district",
               "districtShort": "district_short", "districtType": "district_type", "ward": "ward",
               "wardShort": "ward_short", "wardType": "ward_type", "wardCode": "ward_code", "wardAlias": "ward_alias",
               "districtAlias": "district_alias"}
    old[list(columns)].rename(columns=columns).to_csv(DATA / "units.csv.gz", index=False,
                                                      compression={"method": "gzip", "mtime": 0})
    names = new.set_index(["provinceKey", "wardKey"])[["ward", "province", "wardCode"]]
    rows = []
    for province, wards in source["DICT_PROVINCE_WARD_NO_DIVIDED"].items():
        for ward, olds in wards.items():
            rows += [(key, *names.loc[(province, ward)], 1) for key in olds]
    for province, olds in source["DICT_PROVINCE_WARD_DIVIDED"].items():
        for key, targets in olds.items():
            rows += [(key, *names.loc[(province, t["newWardKey"])], int(t["isDefaultNewWard"])) for t in targets]
    mapping = pd.DataFrame(rows, columns=["key", "new_ward", "new_province", "new_code", "is_default"])
    missing = set(old.key) ^ set(mapping.key)
    if missing:
        raise ValueError(f"{len(missing)} units do not match, for example {sorted(missing)[:3]}")
    mapping.sort_values(["key", "new_code"]).to_csv(DATA / "mapping.csv.gz", index=False,
                                                    compression={"method": "gzip", "mtime": 0})


if __name__ == "__main__":
    import vietnamadminunits
    DATA.mkdir(exist_ok=True)
    build(Path(vietnamadminunits.__file__).parent)
