from pathlib import Path
from streamlit.testing.v1 import AppTest


def test_interactions():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=30)
    assert not at.exception
    at.number_input(key="goal_value_steps").set_value(7000.).run()
    at.button[0].click().run()
    assert any("天达到" in item.value for item in at.info)
    at.selectbox[0].select("sleep_hours").run()
    assert not at.exception
    at.radio(key="span").set_value(7).run()
    assert any("有记录" in e.proto.body and "/7 天" in e.proto.body for e in at.get("html"))
    at.radio(key="mode").set_value("导入数据").run()
    assert "导入健康数据" in [v.value for v in at.title]


def test_uploaded_csv_replaces_demo_and_resets_goals(monkeypatch):
    from io import BytesIO
    import streamlit as st

    upload = BytesIO(b"date,steps\n2025-06-01,0\n2025-06-02,100\n")
    upload.file_id = "synthetic-csv"
    upload.name = "daily.csv"
    monkeypatch.setattr(st, "file_uploader", lambda *args, **kwargs: upload)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    app.session_state["goal_saved_steps"] = 1000
    app.radio(key="mode").set_value("导入数据").run()
    assert not app.exception
    assert any("有记录 2/15 天" in item.proto.body for item in app.get("html"))
    assert "goal_saved_steps" not in app.session_state
    assert len(app.session_state.daily_result[0]) == 2
