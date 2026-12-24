"""Train on one set of communes, calibrate on a second, test on a third."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .match import FEATURES, Matcher
from .model import MODEL, Converter, conformal_threshold, fit, softmax
from .noise import KINDS, make

ALPHA = 0.005
MAX_THRESHOLD = 0.5   # always keep units at least half as likely as the best one
SEEN = [k for k in KINDS if k != "telex"]   # Telex errors are never seen in training or calibration


def examples(matcher, pool, kinds, count, rng):
    units = matcher.gazetteer.units
    for kind in kinds:
        for row in rng.choice(pool, count, replace=False):
            text = make(units.iloc[row], kind, rng)
            yield kind, int(row), text, matcher(text)


def library():
    """The comparison package, or None when it is not installed."""
    try:
        from vietnamadminunits import ParseMode, parse_address
    except ImportError:
        return None

    def parse(text):
        try:
            unit = parse_address(text, mode=ParseMode.LEGACY, keep_street=True, level=3)
        except Exception:
            return None
        return f"{unit.province_key}_{unit.district_key}_{unit.ward_key}" if unit.ward_key else None
    return parse


def run(output: Path, count: int = 400, seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    matcher = Matcher()
    units = matcher.gazetteer.units
    order = rng.permutation(len(units))
    train, calibrate, test = np.split(order, [int(0.6 * len(order)), int(0.8 * len(order))])
    groups, answers = [], []
    for _, row, _, found in examples(matcher, train, SEEN, count, rng):
        where = np.flatnonzero(found.rows == row)
        if len(where):
            groups.append(found.features)
            answers.append(int(where[0]))
    weights = fit(groups, answers)
    truth = []
    for _, row, _, found in examples(matcher, calibrate, SEEN, count, rng):
        p = softmax(found.features @ weights)
        # Calibrate only on addresses that do not match exactly; exact ones are easy and would hide the hard cases.
        best = found.features[p.argmax()]
        if not (best[FEATURES.index("ward_exact")] and best[FEATURES.index("district_exact")]):
            truth.append(p[found.rows == row].sum() / p.max())   # zero when the true unit was not even a candidate
    config = {"features": dict(zip(FEATURES, weights.round(5).tolist())),
              "threshold": min(conformal_threshold(np.array(truth), ALPHA), MAX_THRESHOLD), "alpha": ALPHA}
    MODEL.write_text(json.dumps(config, indent=1) + "\n")

    converter, compare = Converter(config, matcher), library()
    metrics = {"train": len(groups), "calibration": len(truth), "test_per_kind": count, "alpha": ALPHA,
               "threshold": config["threshold"], "units": len(units),
               "split_units": sum(len(t) > 1 for t in matcher.gazetteer.targets.values()), "kinds": {}}
    seconds, saved = 0.0, []
    for kind in KINDS:
        record = {name: [] for name in ("top1", "covered", "size", "single", "single_wrong", "library", "library_wrong", "seen_target")}
        for _, row, text, _ in examples(matcher, test, [kind], count, rng):
            key = units.key[row]
            start = time.perf_counter()
            result = converter.convert(text)
            seconds += time.perf_counter() - start
            rows, p = converter.rank(text)
            kept = rows[p >= config["threshold"] * p.max()]
            target = {t["code"] for t in matcher.gazetteer.targets[key]}
            single = result.status == "chac_chan"
            saved.append({"kind": kind, "address": text, "old_key": key, "new_codes": "|".join(sorted(target)),
                          "status": result.status, "answer_codes": "|".join(c["code"] for c in result.choices)})
            record["top1"].append(len(rows) > 0 and rows[0] == row)
            record["covered"].append(row in kept)
            record["size"].append(len(result.choices))
            record["single"].append(single)
            record["single_wrong"].append(single and target != {result.choices[0]["code"]})
            record["seen_target"].append(target <= {c["code"] for c in result.choices})
            if compare:
                answer = compare(text)
                record["library"].append(answer == key)
                record["library_wrong"].append(answer is not None and answer != key)
        metrics["kinds"][kind] = {name: round(float(np.mean(v)), 4) for name, v in record.items() if v}
        print(kind, metrics["kinds"][kind])
    metrics["ms_per_address"] = round(1000 * seconds / (count * len(KINDS)), 1)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(saved).to_csv(output / "benchmark.csv", index=False)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=1) + "\n")
    return metrics
