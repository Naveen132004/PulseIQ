"""An isolation forest over one person's own days: the machine learning opinion, method M.

It learns from that person's earlier days only, without labels, and asks how easily a day can be
told apart from them (Liu, Ting and Zhou, 2008). It looks at all readings together, so it can notice
an unusual combination in which no single reading is far out. It can't know why a day is different,
or whether that matters, so it is shown as a second opinion and never raises an alert.

Pure and deterministic: the random choices come from a fixed seed.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from app.intelligence.engine import Series
from app.services import baselines

VERSION = "forest-1"
# Each feature is the distance from the person's usual that day, so the scales can be compared.
FEATURES = ("resting_heart_rate", "hrv_sdnn", "respiratory_rate", "spo2", "sleep", "steps")
LEARN_FROM_DAYS = 90
MIN_DAYS = 21  # earlier days with enough readings before the forest says anything
MIN_FEATURES = 3
FARTHEST = 8.0  # a distance beyond this says nothing more, and would hide the other features
TREES = 100
SAMPLE = 64
SEED = 20270101
# Both must hold. 0.6 is the usual reading of "stands out" for this score, where 0.5 is ordinary.
MIN_SCORE = 0.6
OWN_DAYS_BELOW = 0.95  # and higher than 95% of the days it learned from

Row = tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Part:
    """How much of a day's score goes away when this reading is put back to usual."""

    metric: str
    distance: float  # in robust standard deviations from the person's median
    share: float


@dataclass(frozen=True, slots=True)
class Opinion:
    day: date
    score: float
    needed: float  # the score from which a day counts as unusual for this person
    unusual: bool
    learned_from: int
    parts: tuple[Part, ...]


@dataclass(frozen=True, slots=True)
class _Node:
    size: int
    feature: int = -1
    cut: float = 0.0
    low: "_Node | None" = None
    high: "_Node | None" = None


def _expected_path(size: int) -> float:
    """Average depth of an unsuccessful search, which makes trees of any size comparable."""
    if size <= 1:
        return 0.0
    if size == 2:
        return 1.0
    return 2 * (math.log(size - 1) + 0.5772156649) - 2 * (size - 1) / size


def _grow(rows: Sequence[Row], depth: int, rng: random.Random) -> _Node:
    if depth == 0 or len(rows) <= 1:
        return _Node(len(rows))
    spans = [(min(column), max(column)) for column in zip(*rows, strict=True)]
    useful = [index for index, (low, high) in enumerate(spans) if high > low]
    if not useful:
        return _Node(len(rows))
    feature = rng.choice(useful)
    cut = rng.uniform(*spans[feature])
    low = [row for row in rows if row[feature] < cut]
    high = [row for row in rows if row[feature] >= cut]
    return _Node(len(rows), feature, cut, _grow(low, depth - 1, rng), _grow(high, depth - 1, rng))


def _path(node: _Node, row: Row) -> float:
    depth = 0
    while node.low is not None and node.high is not None:
        node = node.low if row[node.feature] < node.cut else node.high
        depth += 1
    return depth + _expected_path(node.size)


class Forest:
    def __init__(self, rows: Sequence[Row]) -> None:
        rng = random.Random(SEED)  # noqa: S311 - repeatable on purpose, not security
        sample = min(SAMPLE, len(rows))
        depth = math.ceil(math.log2(sample))
        self._trees = [_grow(rng.sample(rows, sample), depth, rng) for _ in range(TREES)]
        self._usual_path = _expected_path(sample)
        own = sorted(self.score(row) for row in rows)
        self.needed = max(MIN_SCORE, own[min(int(OWN_DAYS_BELOW * len(own)), len(own) - 1)])
        self.learned_from = len(rows)

    def score(self, row: Row) -> float:
        """From 0 to 1. Around 0.5 is ordinary; closer to 1 is easy to tell apart."""
        mean = sum(_path(tree, row) for tree in self._trees) / len(self._trees)
        return float(2 ** (-mean / self._usual_path))


def distances(series: Series, day: date) -> Row | None:
    """How far each reading was from usual that day. A missing one counts as usual, which can only
    make a day look more ordinary. Returns None when too few readings could be compared."""
    found: list[float | None] = []
    for metric in FEATURES:
        points = series.get(metric, {})
        point = points.get(day)
        usual = None
        if point and point.ok:
            usual = baselines.baseline([(when, d.value) for when, d in points.items() if d.ok], day)
        if point is None or usual is None:
            found.append(None)
            continue
        away = (point.value - usual.median) / ((usual.high - usual.median) / baselines.WIDTH)
        found.append(min(max(away, -FARTHEST), FARTHEST))
    if sum(value is not None for value in found) < MIN_FEATURES:
        return None
    return tuple(value or 0.0 for value in found)


class Watcher:
    """Judges days of one person, learning again at the start of every week.

    A week's forest has seen only days before that week, so no day is judged by a forest that
    learned from it or from later days.
    """

    def __init__(self, series: Series) -> None:
        self._series = series
        self._rows: dict[date, Row | None] = {}
        self._forests: dict[date, Forest | None] = {}
        self._opinions: dict[date, Opinion | None] = {}

    def _row(self, day: date) -> Row | None:
        if day not in self._rows:
            self._rows[day] = distances(self._series, day)
        return self._rows[day]

    def learned(self, day: date) -> int:
        """Earlier days the forest for this day can learn from."""
        return len(self._earlier(self._week(day)))

    def _week(self, day: date) -> date:
        return day - timedelta(days=day.weekday())

    def _earlier(self, week: date) -> list[Row]:
        days = (week - timedelta(days=back) for back in range(1, LEARN_FROM_DAYS + 1))
        return [row for day in days if (row := self._row(day)) is not None]

    def _forest(self, week: date) -> Forest | None:
        if week not in self._forests:
            rows = self._earlier(week)
            self._forests[week] = Forest(rows) if len(rows) >= MIN_DAYS else None
        return self._forests[week]

    def judge(self, day: date) -> Opinion | None:
        """None when there is too little data, which is not the same as an ordinary day."""
        if day not in self._opinions:
            self._opinions[day] = self._judge(day)
        return self._opinions[day]

    def _judge(self, day: date) -> Opinion | None:
        row = self._row(day)
        forest = self._forest(self._week(day)) if row else None
        if row is None or forest is None:
            return None
        score = forest.score(row)
        unusual = score >= forest.needed
        parts = []
        for index, metric in enumerate(FEATURES):
            if row[index]:
                usual = (*row[:index], 0.0, *row[index + 1 :])
                parts.append((metric, row[index], max(score - forest.score(usual), 0.0)))
        whole = sum(drop for _, _, drop in parts)
        shares = [
            Part(metric, round(away, 2), round(drop / whole, 2))
            for metric, away, drop in sorted(parts, key=lambda part: -part[2])
            if whole and drop / whole >= 0.05
        ]
        return Opinion(
            day, round(score, 3), round(forest.needed, 3), unusual, forest.learned_from,
            tuple(shares),
        )  # fmt: skip
