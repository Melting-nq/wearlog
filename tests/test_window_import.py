from datetime import date
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from zoneinfo import ZoneInfo

import pytest
from streamlit.testing.v1 import AppTest
from pathlib import Path

from wearlog.quality import daily_values
from wearlog.window_import import health_stream, read_window


def row(metric, start, end, value, unit=""):
    return f'<Record type="{metric}" value="{value}" unit="{unit}" sourceName="表" startDate="{start}" endDate="{end}"/>'


def steps(day, value=10):
    stamp = f"2025-03-{day:02d} 13:00:00 +0000"
    return row("HKQuantityTypeIdentifierStepCount", stamp, stamp, value, "count")


def xml(*rows):
    stream = BytesIO(("<HealthData>" + "".join(rows) + "</HealthData>").encode())
    stream.name = "export.xml"
    stream.file_id = "test-file"
    return stream


def test_unordered_latest_and_prior_period():
    stream = xml(steps(1), steps(30), steps(16), steps(17), steps(24), steps(31,-5))
    result = read_window(stream, 7, ZoneInfo("UTC"))
    assert (result.first, result.end) == (date(2025,3,17), date(2025,3,30))
    assert result.scanned == 6
    assert sorted(r.start.day for r in result.batch.samples) == [17,24,30]
    assert result.batch.audit["窗口外有效记录"] == 2


def test_interval_edges_and_dst():
    # New York spring transition inside the selected 14-day window.
    def sleep(a, b):
        return row("HKCategoryTypeIdentifierSleepAnalysis", a, b, "HKCategoryValueSleepAnalysisAsleep")
    stream = xml(sleep("2025-03-01 23:00:00 -0500","2025-03-02 00:00:00 -0500"),
                 sleep("2025-03-01 23:45:00 -0500","2025-03-02 01:00:00 -0500"),
                 sleep("2025-03-08 23:00:00 -0500","2025-03-09 07:00:00 -0400"),
                 sleep("2025-03-15 23:30:00 -0400","2025-03-16 01:00:00 -0400"))
    zone = ZoneInfo("America/New_York")
    result = read_window(stream, 7, zone, date(2025,3,15))
    daily, _ = daily_values(result.batch, {"sleep_hours":"表"}, zone)
    assert len(result.batch.samples) == 3
    assert {d.day:v for (d,k),v in daily.items() if result.first <= d <= result.end} == {
        2:1,8:1,9:6,15:.5}


def archive(names):
    stream = BytesIO()
    stream.name = "健康.zip"
    stream.file_id = "test-zip"
    with ZipFile(stream, "w", ZIP_DEFLATED) as z:
        for name in names:
            z.writestr(name, xml(steps(1),steps(30)).getvalue())
    return stream


def test_zip_selection_and_ambiguity():
    with health_stream(archive(["apple_health_export/导出.xml","apple_health_export/export_cda.xml"])) as stream:
        assert read_window(stream, 15, ZoneInfo("UTC")).scanned == 2
    with pytest.raises(ValueError, match="主 XML"):
        with health_stream(archive(["one.xml","two.xml"])):
            pass


def test_import_form_rescan_and_empty_result(monkeypatch):
    import streamlit as st
    upload = archive(["apple_health_export/export.xml"])
    monkeypatch.setattr(st,"file_uploader",lambda *args,**kwargs:upload)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    app.radio(key="mode").set_value("导入数据").run()
    assert not app.exception
    submit = "FormSubmitter:xml_filter-筛选并分析"
    app.button(key=submit).click().run()
    assert not app.exception
    assert len(app.session_state.daily_result[0]) == 2
    app.radio(key="xml_length").set_value(7)
    app.button(key=submit).click().run()
    assert not app.exception
    assert len(app.session_state.daily_result[0]) == 1
    app.date_input(key="xml_end").set_value(date(2023,1,1))
    app.button(key=submit).click().run()
    assert not app.exception and app.warning
    assert not app.session_state.daily_result[0]
