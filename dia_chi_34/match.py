"""Fuzzy span matching: find where each unit name appears in the text and describe the evidence."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from rapidfuzz import fuzz, process

from .gazetteer import Gazetteer, compact
from .text import TYPE_WORDS, is_type, tokens

MAX_SPAN = 5
TOP_SPANS = 3
CANDIDATES = 40
FEATURES = (
    "ward_similarity", "ward_exact", "ward_type_agrees", "ward_type_differs", "ward_accents", "ward_missing",
    "district_similarity", "district_exact", "district_type_agrees", "district_type_differs", "district_accents",
    "district_missing", "province_similarity", "province_exact", "province_missing", "order", "unused_text", "ward_length",
)


@dataclass
class Matches:
    rows: np.ndarray       # candidate unit rows
    features: np.ndarray   # candidates x FEATURES


class Matcher:
    def __init__(self, gazetteer: Gazetteer | None = None):
        self.gazetteer = gazetteer or Gazetteer()
        g = self.gazetteer
        self.levels = (g.wards, g.districts, g.provinces)
        self.ward_type = np.array([compact(t) for t in g.units.ward_type])
        self.district_type = np.array([compact(t) for t in g.units.district_type])
        self.ward_accents = g.units.ward_short.str.lower().str.replace(" ", "").to_numpy()
        self.district_accents = g.units.district_short.str.lower().str.replace(" ", "").to_numpy()

    def __call__(self, text: str) -> Matches:
        plain, accented = tokens(text)
        plain, accented = plain[-30:], accented[-30:]
        spans = [(i, j) for i in range(len(plain)) for j in range(i + 1, min(i + MAX_SPAN, len(plain)) + 1)]
        types = [is_type(p, a) for p, a in zip(plain, accented)]
        # Names such as "Sơn Kim 2" end with a number; a type word alone is never a name.
        spans = [(i, j) for i, j in spans if not (j - i == 1 and types[i])
                 and not (j - i > 1 and any(p.isdigit() for p in plain[i:j - 1]))]
        if not spans:
            return Matches(np.array([], int), np.empty((0, len(FEATURES))))
        words = ["".join(plain[i:j]) for i, j in spans]
        before = [plain[i - 1] if i and types[i - 1] else "" for i, _ in spans]
        typed = np.array([bool(b) for b in before])
        numeric = np.array([w.isdigit() for w in words])
        tables = []
        for level, names in enumerate(self.levels):
            score = process.cdist(words, names.names, scorer=fuzz.ratio, score_cutoff=65, dtype=np.float32) / 100
            # A number is a unit name only right after its type ("quận 1"), and must match exactly.
            score[numeric[:, None] != names.numeric[None, :]] = 0
            score[(numeric & ~typed)] = 0
            score[numeric[:, None] & (score < 1)] = 0
            if level < 2:
                small = {"phuong", "xa", "thitran"}
                wrong = np.array([b in small for b in before]) if level == 1 else np.array([bool(b) and b not in small for b in before])
                score[wrong] *= 0.7
            tables.append(score)
        best = [table.max(axis=0) for table in tables]
        unit = [b[n.rows].max(axis=1) for b, n in zip(best, self.levels)]
        # The second ranking keeps units whose district is not written at all.
        coarse = [1.2 * unit[0] + unit[1] + 0.8 * unit[2], unit[0] + 0.8 * unit[2]]
        rows = np.unique(np.concatenate([np.argpartition(-c, CANDIDATES)[:CANDIDATES] for c in coarse]))
        features = np.array([self._describe(r, tables, spans, before, plain, accented) for r in rows])
        return Matches(rows, features)

    def _spans(self, level, row, table):
        names = self.levels[level].rows[row]
        values = table[:, names]
        flat = np.argsort(-values.max(axis=1), kind="stable")[:TOP_SPANS]
        return [(int(s), float(values[s].max())) for s in flat if values[s].max() > 0] + [(-1, 0.0)]

    def _describe(self, row, tables, spans, before, plain, accented):
        types = (self.ward_type[row], self.district_type[row], "")
        options = [self._spans(level, row, table) for level, table in enumerate(tables)]
        best, choice = -np.inf, None
        for w, sw in options[0]:
            for d, sd in options[1]:
                if w >= 0 and d >= 0 and self._overlap(spans[w], spans[d]):
                    continue
                for p, sp in options[2]:
                    if p >= 0 and any(o >= 0 and self._overlap(spans[p], spans[o]) for o in (w, d)):
                        continue
                    present = [spans[s][0] for s in (w, d, p) if s >= 0]
                    value = (1.2 * sw + sd + 0.8 * sp + 0.1 * (present == sorted(present))
                             + 0.15 * (w >= 0 and before[w] == types[0]) + 0.15 * (d >= 0 and before[d] == types[1]))
                    if value > best:
                        best, choice = value, ((w, sw), (d, sd), (p, sp), present == sorted(present))
        (w, sw), (d, sd), (p, sp), order = choice
        used = sum(spans[s][1] - spans[s][0] for s in (w, d, p) if s >= 0)
        # Text before the ward is usually the street, so only later leftovers count.
        start = min((spans[s][0] for s in (w, d, p) if s >= 0), default=0)
        left = sum(t not in TYPE_WORDS for t in plain[start:]) - used

        def evidence(s, similarity, expected, name):
            if s < 0:
                return 0.0, 0.0, 0.0, 0.0, 0.0, 1.0
            i, j = spans[s]
            written = "".join(accented[i:j])
            accents = 0.0
            if not written.isascii():
                accents = fuzz.ratio(written, name) / 100 - similarity
            return similarity, float(similarity == 1), float(before[s] == expected), float(bool(before[s]) and before[s] != expected), accents, 0.0

        ward = evidence(w, sw, types[0], self.ward_accents[row])
        district = evidence(d, sd, types[1], self.district_accents[row])
        return (*ward, *district, sp, float(sp == 1), float(p < 0), float(order), min(left, 6) / 6,
                len(self.levels[0].names[self.levels[0].rows[row][0]]) / 15 * sw)

    @staticmethod
    def _overlap(a, b):
        return a[0] < b[1] and b[0] < a[1]
