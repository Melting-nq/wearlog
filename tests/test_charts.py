from datetime import date

from wearlog.analysis import summarize
from wearlog.charts import trend


def test_gap_and_reference_lines():
    end = date(2025, 6, 10)
    period = summarize({(end,"sleep_hours"):7}, "sleep_hours", end, 7)
    fig = trend(period, "sleep_hours", 8)
    assert list(fig.data[0].y) == [None]*6 + [7]
    assert fig.data[0].connectgaps is False
    assert [line.y0 for line in fig.layout.shapes] == [7, 8]
