from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

METRICS = {
    "steps": ("每日步数", "步"),
    "sleep_hours": ("睡眠时长", "小时"),
    "resting_hr": ("静息心率", "次/分"),
    "exercise_min": ("运动时间", "分钟"),
}


@dataclass(frozen=True)
class Sample:
    metric: str
    source: str
    value: float
    day: Optional[date] = None  # CSV already represents a local calendar day.
    start: Optional[datetime] = None
    end: Optional[datetime] = None


@dataclass
class Batch:
    samples: list = field(default_factory=list)
    audit: Counter = field(default_factory=Counter)
