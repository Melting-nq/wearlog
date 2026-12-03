from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
from statistics import mean


def sources(batch):
    counts = defaultdict(Counter)
    for r in batch.samples:
        counts[r.metric][r.source] += 1
    return {key: sorted(options, key=lambda s: (-options[s], s))
            for key, options in counts.items()}


def pieces(start, end, zone):
    """Yield local dates with elapsed seconds, including 23/25-hour DST days."""
    while start < end:
        day = start.astimezone(zone).date()
        midnight = datetime.combine(day + timedelta(days=1), time.min, zone)
        stop = min(end, midnight.astimezone(timezone.utc))
        yield day, (stop - start).total_seconds()
        start = stop


def daily_values(batch, chosen, zone):
    audit = batch.audit.copy()
    groups = defaultdict(set)
    for r in batch.samples:
        if chosen.get(r.metric) != r.source:
            audit["未选来源的样本"] += 1
        elif r in groups[r.metric]:
            audit["完全重复样本"] += 1
        else:
            groups[r.metric].add(r)
    result = {}
    for key, records in groups.items():
        buckets = defaultdict(list)
        if next(iter(records)).day is not None:
            for r in records:
                buckets[r.day].append(r.value)
            for d, vals in buckets.items():
                if len(vals) == 1:
                    result[d, key] = vals[0]
                else:
                    audit["冲突的日汇总（指标日）"] += 1
            continue

        # Equal-start intervals prefer the longest. Ties prefer smaller counts.
        previous_end = None
        previous_start = None
        for r in sorted(records, key=lambda s: (s.start, s.start - s.end, s.value)):
            start, end = r.start, r.end
            if key == "resting_hr":
                buckets[start.astimezone(zone).date()].append(r.value)
                continue
            if previous_end is not None and (start < previous_end or start == previous_start):
                if key == "sleep_hours":
                    start = max(start, previous_end)
                    audit["睡眠重叠样本"] += 1
                    if start >= end:
                        continue
                else:
                    audit["舍弃的重叠计数样本"] += 1
                    continue
            previous_start, previous_end = r.start, end
            seconds = (end - start).total_seconds()
            if not seconds:
                buckets[start.astimezone(zone).date()].append(r.value)
            for day, elapsed in pieces(start, end, zone):
                value = elapsed / 3600 if key == "sleep_hours" else r.value * elapsed / seconds
                buckets[day].append(value)
        for d, vals in buckets.items():
            total = mean(vals) if key == "resting_hr" else sum(vals)
            if key == "exercise_min":
                a = datetime.combine(d, time.min, zone).timestamp()
                b = datetime.combine(d + timedelta(days=1), time.min, zone).timestamp()
                if total > (b - a) / 60:
                    audit["运动分钟超出当日长度"] += 1
                    continue
            result[d, key] = total
    return result, audit
