"""Conditional logit over candidates, with a conformal rule for how many to return."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from .match import FEATURES, Matcher
from .text import tokens

MODEL = Path(__file__).with_name("data") / "model.json"
MAX_LENGTH = 300


def softmax(z: np.ndarray) -> np.ndarray:
    e = np.exp(z - z.max())
    return e / e.sum()


def fit(groups: list[np.ndarray], answers: list[int], penalty: float = 1e-3) -> np.ndarray:
    """Maximise the likelihood of picking the right candidate; concave, so the optimum is unique."""
    if not groups or len(groups) != len(answers):
        raise ValueError("Need one answer per group")
    x = np.vstack(groups)
    starts = np.cumsum([0] + [len(g) for g in groups[:-1]])
    owner = np.repeat(np.arange(len(groups)), [len(g) for g in groups])
    right = starts + np.asarray(answers)

    def loss(w):
        z = x @ w
        top = np.maximum.reduceat(z, starts)
        e = np.exp(z - top[owner])
        total = np.add.reduceat(e, starts)
        p = e / total[owner]
        value = (np.log(total) + top - z[right]).mean() + penalty * w @ w
        return value, (x.T @ p - x[right].sum(axis=0)) / len(groups) + 2 * penalty * w

    result = minimize(loss, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B")
    return result.x


def conformal_threshold(relative: np.ndarray, alpha: float) -> float:
    """`relative` is P(truth) / P(best candidate) on calibration addresses.

    Keeping every candidate whose ratio reaches the threshold covers the truth with
    probability >= 1 - alpha for addresses like the calibration ones. Near ties always stay together.
    """
    if not 0 < alpha < 1:
        raise ValueError("alpha must be between 0 and 1")
    p = np.sort(np.asarray(relative, float))
    k = int(np.floor(alpha * (len(p) + 1)))
    return float(p[k - 1]) if k >= 1 else 0.0


@dataclass
class Result:
    status: str                      # "chac_chan", "can_chon" or "khong_ro"
    choices: list[dict] = field(default_factory=list)   # new wards, best first
    old: list[dict] = field(default_factory=list)       # plausible old units


class Converter:
    def __init__(self, model: Path | dict = MODEL, matcher: Matcher | None = None):
        config = model if isinstance(model, dict) else json.loads(Path(model).read_text())
        if list(config["features"]) != list(FEATURES):
            raise ValueError("Model was trained with different features")
        self.weights = np.array([config["features"][name] for name in FEATURES])
        self.threshold = config["threshold"]
        self.matcher = matcher or Matcher()

    def rank(self, text: str) -> tuple[np.ndarray, np.ndarray]:
        found = self.matcher(text)
        if not len(found.rows):
            return found.rows, np.array([])
        p = softmax(found.features @ self.weights)
        order = np.argsort(-p, kind="stable")
        return found.rows[order], p[order]

    def convert(self, text: str, max_choices: int = 8) -> Result:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Địa chỉ trống")
        if len(text) > MAX_LENGTH:
            raise ValueError(f"Địa chỉ dài quá {MAX_LENGTH} ký tự")
        rows, p = self.rank(text)
        keep = np.flatnonzero(p >= self.threshold * p[0]) if len(p) else np.array([], int)
        gazetteer = self.matcher.gazetteer
        old, new = [], {}
        for i in keep:
            unit = gazetteer.units.iloc[rows[i]]
            old.append({"address": ", ".join(x for x in (unit.ward, unit.district, unit.province) if x), "probability": float(p[i])})
            targets = gazetteer.targets[unit.key]
            for target in targets:
                entry = new.setdefault(target["code"], {"ward": target["ward"], "province": target["province"],
                                                        "code": target["code"], "probability": 0.0, "from": [], "split": False})
                # A split ward gives no evidence about which part, so its probability is shared equally.
                entry["probability"] += float(p[i]) / len(targets)
                entry["from"].append(old[-1]["address"])
                entry["split"] |= len(targets) > 1
        choices = sorted(new.values(), key=lambda c: -c["probability"])
        # Nothing in the text looks like a commune: do not pretend to know one.
        if not self._has_ward(text, rows[:1]) or len(choices) > max_choices:
            return Result("khong_ro", choices[:max_choices], old)
        # One option left but weak evidence for it: ask for a check instead of claiming certainty.
        certain = len(choices) == 1 and choices[0]["probability"] >= 0.5
        return Result("chac_chan" if certain else "can_chon", choices, old)

    def _has_ward(self, text: str, rows) -> bool:
        if not len(rows):
            return False
        found = self.matcher(text)
        row = int(np.flatnonzero(found.rows == rows[0])[0])
        return bool(found.features[row, FEATURES.index("ward_similarity")] >= 0.6)
