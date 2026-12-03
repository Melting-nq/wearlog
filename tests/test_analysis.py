from datetime import date, timedelta

from wearlog.analysis import summarize, goal_feedback

END = date(2025, 5, 15)


def series(values):
    return {(END-timedelta(days=len(values)-1-i),"steps"): v for i,v in enumerate(values) if v is not None}


def test_sparse_and_zero():
    result = summarize(series([0,None,6]),"steps",END,7)
    assert (result.average,result.count,result.slope,result.difference) == (3,2,None,None)
    assert "1 天达到" in goal_feedback(result, 6)


def test_gap_preserves_time_distance_and_matched_offsets():
    r = summarize(series([10,20,30,40,50,60,70, 12,None,32,42,52,None,72]),"steps",END,7)
    assert (r.count,r.prior_count,r.pairs,r.difference,r.slope) == (5,7,5,2,10)


def test_empty():
    r = summarize({}, "steps", END, 30)
    assert r.average is None and "没有有效记录" in goal_feedback(r, 10)


def test_activity_neighbors_use_only_complete_prior_days():
    from wearlog.analysis import activity_neighbors
    data = {}
    for offset, x in [(0, 4), (1, 4), (7, 4), (8, 3), (9, 1), (10, 5)]:
        day = END - timedelta(days=offset)
        data[day, "steps"] = x * 1000
        data[day, "exercise_min"] = x * 10
    data[END-timedelta(days=11), "steps"] = 4000
    hits, _ = activity_neighbors(data, END, 7)
    assert [day for day, _ in hits] == [END-timedelta(days=i) for i in (7,8,10)]
    assert hits[0][1] == 0
    assert not activity_neighbors({}, END, 7)[0]
