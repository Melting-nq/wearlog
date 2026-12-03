import csv
import math
import re
from datetime import date, datetime, timedelta, timezone
from io import TextIOWrapper
from xml.etree.ElementTree import ParseError

import numpy as np
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .model import Batch, METRICS, Sample

TYPES = {
    "HKQuantityTypeIdentifierStepCount": ("steps", "count"),
    "HKQuantityTypeIdentifierRestingHeartRate": ("resting_hr", "count/min"),
    "HKQuantityTypeIdentifierAppleExerciseTime": ("exercise_min", "min"),
    "HKCategoryTypeIdentifierSleepAnalysis": ("sleep_hours", None),
}
ASLEEP = {"HKCategoryValueSleepAnalysisAsleep" + s for s in ("", "Unspecified", "Core", "Deep", "REM")}


def number(raw, metric, daily=False):
    value = float(raw)
    if not math.isfinite(value) or not 0 <= value <= 1_000_000_000 or (metric == "resting_hr" and value == 0):
        raise ValueError
    if daily and ((metric == "sleep_hours" and value > 25) or
                  (metric == "exercise_min" and value > 1500)):
        raise ValueError
    return value


def read_csv(stream):
    batch = Batch()
    wrapper = TextIOWrapper(stream, encoding="utf-8-sig", newline="")
    try:
        reader = csv.DictReader(wrapper, strict=True)
        fields = reader.fieldnames or []
        if "date" not in fields or not METRICS.keys() & set(fields) or len(fields) != len(set(fields)):
            raise ValueError("CSV 需有 date 和至少一列指标，列名不可重复。")
        for row in reader:
            try:
                day = date.fromisoformat(row["date"])
                if not 1900 <= day.year <= 2100:
                    raise ValueError
                if None in row:
                    raise ValueError
            except (ValueError, TypeError):
                batch.audit["日期或列数异常行"] += 1
                continue
            for key in METRICS:
                raw = (row.get(key) or "").strip()
                if not raw:
                    continue
                try:
                    value = number(raw, key, daily=True)
                except ValueError:
                    batch.audit["无效数值"] += 1
                    continue
                batch.samples.append(Sample(key, (row.get("source") or "").strip() or "CSV", value, day))
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("无法读取 CSV，请检查 UTF-8 编码和引号。") from exc
    finally:
        wrapper.detach()
    return batch


def utc(raw):
    stamp = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S %z")
    return stamp.astimezone(timezone.utc)


def parse_record(attrs, audit):
    spec = TYPES.get(attrs.get("type"))
    if spec is None:
        audit["其他指标"] += 1
        return
    key, unit = spec
    try:
        start, end = utc(attrs["startDate"]), utc(attrs["endDate"])
        source = attrs["sourceName"].strip()
        if not 1900 <= start.year <= end.year <= 2100 or not source or end < start or end - start > timedelta(days=7):
            raise ValueError
        # Some exporters use the same source name for multiple pieces of hardware.
        if attrs.get("device"):
            device = re.sub(r"^<*HKDevice:\s*0x[0-9a-fA-F]+,?\s*", "", attrs["device"])
            source += " · " + device.rstrip(">")
        if key == "sleep_hours":
            if attrs["value"] not in ASLEEP:
                audit["未计入的睡眠状态"] += 1
                return
            if start == end:
                raise ValueError
            value = 1.0
        else:
            if attrs.get("unit") != unit:
                audit["单位不匹配"] += 1
                return
            value = number(attrs["value"], key)
        return Sample(key, source, value, start=start, end=end)
    except (ValueError, KeyError, OverflowError):
        audit["异常 XML 记录"] += 1


def xml_records(stream):
    """Yield record attributes while releasing completed XML branches."""
    try:
        events = ElementTree.iterparse(stream, events=("start", "end"))
        _, root = next(events)
        if root.tag != "HealthData":
            raise ValueError("请选择 Apple 健康导出的 HealthData XML。")
        stack = [root]
        for event, node in events:
            if event == "start":
                stack.append(node)
                continue
            if node.tag == "Record":
                yield node.attrib
            stack.pop()
            if stack:
                stack[-1].remove(node)
            node.clear()
    except (StopIteration, ParseError, DefusedXmlException) as exc:
        raise ValueError("XML 损坏或包含不支持的实体。") from exc



def read_xml(stream):
    batch = Batch()
    for attrs in xml_records(stream):
        sample = parse_record(attrs, batch.audit)
        if sample is not None:
            batch.samples.append(sample)
    return batch


def demo():
    rng = np.random.default_rng(42)
    batch = Batch()
    for i in range(75):
        day = date(2025, 4, 1) + timedelta(days=i)
        wave = math.sin(i * 2 * math.pi / 7)
        values = (round(6100 + i*17 + 1450*wave + rng.normal(0, 760)),
                  round(7.1 + rng.normal(0, .55), 2),
                  round(63 - i*.03 + rng.normal(0, 2)),
                  round(31 + 9*wave + rng.normal(0, 5)))
        for j, (key, value) in enumerate(zip(METRICS, values)):
            if (i + 5*j) % 23:
                batch.samples.append(Sample(key, "模拟手环", value, day))
    return batch
