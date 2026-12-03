from dataclasses import dataclass
from datetime import timedelta
from itertools import combinations
from math import ceil
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class Period:
    dates: list
    values: list
    previous: list
    count: int
    prior_count: int
    pairs: int
    average: Optional[float]
    difference: Optional[float]
    slope: Optional[float]


def summarize(days, key, end, length):
    dates = [end - timedelta(days=i) for i in reversed(range(length))]
    values = [days.get((d, key)) for d in dates]
    previous = [days.get((d - timedelta(days=length), key)) for d in dates]
    observed = [(i, v) for i, v in enumerate(values) if v is not None]
    differences = [v-p for v, p in zip(values, previous) if v is not None and p is not None]
    threshold = ceil(length * .7)
    slope = None
    if len(observed) >= max(3, threshold):
        slope = float(np.median([(y2-y1)/(x2-x1) for (x1,y1),(x2,y2) in combinations(observed, 2)]))
    return Period(dates, values, previous, len(observed), sum(p is not None for p in previous),
                  len(differences), float(np.mean([v for _,v in observed])) if observed else None,
                  float(np.mean(differences)) if len(differences) >= threshold else None, slope)


def goal_feedback(period, target):
    values = [v for v in period.values if v is not None]
    if not values:
        return "本期没有有效记录，暂无法评价目标。"
    hits = sum(v >= target for v in values)
    text = f"已记录的 {len(values)} 天中，有 {hits} 天达到自设目标。"
    if period.count < ceil(len(period.dates)*.7):
        return text + " 记录天数较少，可先核对佩戴与同步情况。"
    if hits < len(values):
        return text + " 可回看未达标日的作息，再决定是否调整个人目标。"
    return text + " 可结合自己的感受，决定是否沿用当前目标。"


def activity_neighbors(days, end, length):
    """Three closest days in the prior period, using only recorded activity."""
    features = ("steps", "exercise_min")

    def vector(day):
        return [days.get((day, key)) for key in features]

    query = vector(end)
    if None in query:
        return [], "结束日缺少步数或运动分钟，无法检索相似日。"
    history = []
    for offset in range(length, 2 * length):
        day = end - timedelta(days=offset)
        values = vector(day)
        if None not in values:
            history.append((day, values))
    if len(history) < 3:
        return [], "上期同时记录两项活动指标的日期不足 3 天。"
    matrix = np.array([v for _, v in history], dtype=float)
    scale = matrix.std(axis=0)
    if np.any(scale == 0):
        return [], "上期有指标没有变化，无法按两项指标的波动比较。"
    distances = np.linalg.norm((matrix - query) / scale, axis=1)
    indices = np.argsort(distances, kind="stable")[:3]
    return [(history[i][0], float(distances[i])) for i in indices], f"上期共有 {len(history)} 个可比较日。"
