from datetime import date, timedelta
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from wearlog.guidance import aerobic_finding, daily_finding, review_dates

END = date(2025, 6, 14)
DATES = review_dates(END, 7, END + timedelta(days=1))


def test_completed_days_only():
    assert review_dates(END, 7, END) == DATES[:-1]
    assert review_dates(END, 7, END - timedelta(days=7)) == []


def test_missing_days_and_recorded_zero():
    data = {(d, "steps"): 6250 for d in DATES[:4]}
    assert daily_finding(data, "steps", DATES).title == "先补足记录"
    data[DATES[4], "steps"] = 0
    finding = daily_finding(data, "steps", DATES)
    assert "5,000.0 步" in finding.detail and "5 天记录" in finding.detail
    assert "0 步" in finding.action


@pytest.mark.parametrize(("value","band"), [(4999,"低于 5,000"),(5000,"5,000 至不足 7,500"),
                                          (7500,"7,500 至不足 10,000"),(10000,"至少 10,000")])
def test_step_bands(value, band):
    finding = daily_finding({(d,"steps"):value for d in DATES}, "steps", DATES)
    assert band in finding.detail


def test_sleep_mean_and_short_days_are_separate():
    data = {(d,"sleep_hours"):7.0 for d in DATES}
    assert "均达到" in daily_finding(data, "sleep_hours", DATES).title
    data[DATES[0],"sleep_hours"] = 6
    assert "低于" in daily_finding(data, "sleep_hours", DATES).title
    data[DATES[1],"sleep_hours"] = 8
    result = daily_finding(data, "sleep_hours", DATES)
    assert "部分日期较短" in result.title and "1/7 天" in result.detail


@pytest.mark.parametrize(("moderate","vigorous","expected"), [
    (None,0,"需要"),(20,None,"需要"),(0,0,"低于"),(89,30,"低于"),(90,30,"达到"),
    (0,75,"达到"),(150,0,"达到"),(9000,2000,"核对")])
def test_aerobic_equivalence(moderate, vigorous, expected):
    assert expected in aerobic_finding(moderate, vigorous).title


def test_evidence_page_in_demo_and_new_upload(monkeypatch):
    from io import BytesIO
    import streamlit as st

    upload = BytesIO(b"date,steps,exercise_min\n2025-06-14,5000,200\n")
    upload.name, upload.file_id = "days.csv", "test-advice"
    monkeypatch.setattr(st, "file_uploader", lambda *args, **kwargs: upload)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py")).run()
    assert not app.exception and "分析与建议" in [t.label for t in app.tabs]
    prefix = "2025-06-14_Asia/Shanghai"
    app.number_input(key="advice_mod_"+prefix).set_value(90)
    app.number_input(key="advice_vig_"+prefix).set_value(30).run()
    assert any("达到每周参考下限" in m.value for m in app.markdown)
    app.radio(key="mode").set_value("导入数据").run()
    assert not app.checkbox(key="advice_scope").value
    app.checkbox(key="advice_scope").check().run()
    assert not app.exception and app.number_input(key="advice_mod_"+prefix).value is None
    assert any("需要活动强度信息" in m.value for m in app.markdown)
