"""Single-pass Apple Health import for a pair of adjacent calendar windows."""
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import PurePosixPath
from typing import Optional
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

from .ingest import parse_record, xml_records
from .model import Batch


@dataclass
class ImportResult:
    batch: Batch
    first: Optional[date]
    end: Optional[date]
    scanned: int


@contextmanager
def health_stream(upload):
    upload.seek(0)
    if not upload.name.lower().endswith(".zip"):
        yield upload
        return
    try:
        with ZipFile(upload) as archive:
            xmls = [entry for entry in archive.infolist()
                    if entry.filename.lower().endswith(".xml")
                    and "__MACOSX" not in PurePosixPath(entry.filename).parts
                    and not PurePosixPath(entry.filename).name.startswith("._")]
            named = [entry for entry in xmls if PurePosixPath(entry.filename).name.lower()
                     in {"export.xml", "导出.xml", "輸出.xml", "匯出.xml"}]
            candidates = named or xmls
            if len(candidates) != 1:
                raise ValueError("无法确定 ZIP 中的健康数据文件，请解压后选择主 XML。")
            with archive.open(candidates[0]) as stream:
                yield stream
    except (BadZipFile, EOFError, RuntimeError, CompressionError) as exc:
        raise ValueError("无法读取 ZIP，请检查文件是否损坏、加密，或解压后选择 XML。") from exc


def read_window(stream, length, zone, end=None, progress=None):
    if length not in (7, 15, 30):
        raise ValueError("观察周期应为 7、15 或 30 天。")
    lookback = timedelta(days=length * 2 - 1)
    latest = end
    first = end - lookback if end else None
    by_last_day = defaultdict(list)
    batch = Batch()
    scanned = 0
    for scanned, attrs in enumerate(xml_records(stream), 1):
        if progress and scanned % 20000 == 0:
            progress(scanned)
        sample = parse_record(attrs, batch.audit)
        if sample is None:
            continue
        start_day = sample.start.astimezone(zone).date()
        last_day = start_day
        if sample.metric != "resting_hr" and sample.end > sample.start:
            # Half-open interval: midnight at the end belongs to the preceding day.
            last_day = (sample.end - timedelta(microseconds=1)).astimezone(zone).date()
        if end is None and (latest is None or last_day > latest):
            latest = last_day
            first = latest - lookback
            for old in [d for d in by_last_day if d < first]:
                batch.audit["窗口外有效记录"] += len(by_last_day.pop(old))
        if last_day < first or start_day > latest:
            batch.audit["窗口外有效记录"] += 1
        else:
            by_last_day[last_day].append(sample)
    batch.samples = [r for group in by_last_day.values() for r in group]
    return ImportResult(batch, first, latest, scanned)
