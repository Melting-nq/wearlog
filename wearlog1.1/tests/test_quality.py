from datetime import date
from io import BytesIO
from zoneinfo import ZoneInfo

from wearlog.ingest import read_csv, read_xml
from wearlog.quality import daily_values, sources


def xml(records, metric, unit=""):
    rows = [f'<Record type="{metric}" unit="{unit}" sourceName="{s}" value="{v}" startDate="{a}" endDate="{b}"/>' for s,v,a,b in records]
    return read_xml(BytesIO(("<HealthData>" + "".join(rows) + "</HealthData>").encode()))


def test_multiple_sources_duplicates_and_overlap():
    times = ["2025-01-01 10:%02d:00 +0800" % n for n in (0, 5, 10, 15)]
    a,b,c,d = times
    batch = xml([("表",20,a,c),("表",20,a,c),("表",30,b,d),("手机",80,a,d)],
                "HKQuantityTypeIdentifierStepCount", "count")
    assert sources(batch)["steps"] == ["表","手机"]
    days, audit = daily_values(batch, {"steps":"表"}, ZoneInfo("Asia/Shanghai"))
    assert list(days.values()) == [20]
    assert sorted(audit.values()) == [1,1,1]


def test_sleep_dst_midnight_and_nap():
    def record(kind, a, b):
        return ("表","HKCategoryValueSleepAnalysis" + kind,a,b)
    rows = [record("Asleep","2025-03-08 23:00:00 -0500","2025-03-09 07:00:00 -0400"),
            record("AsleepCore","2025-03-09 01:00:00 -0500","2025-03-09 03:00:00 -0400"),
            record("Asleep","2025-03-09 12:00:00 -0400","2025-03-09 12:30:00 -0400"),
            record("InBed","2025-03-09 20:00:00 -0400","2025-03-09 22:00:00 -0400")]
    days, audit = daily_values(xml(rows,"HKCategoryTypeIdentifierSleepAnalysis"),
                               {"sleep_hours":"表"}, ZoneInfo("America/New_York"))
    assert days == {(date(2025,3,8),"sleep_hours"):1, (date(2025,3,9),"sleep_hours"):6.5}
    assert sum(audit.values()) == 2


def test_conflicting_csv():
    batch = read_csv(BytesIO(b'date,steps\n2025-01-01,12\n2025-01-01,15'))
    days, audit = daily_values(batch, {"steps":"CSV"}, ZoneInfo("UTC"))
    assert not days and sum(audit.values()) == 1


def test_resting_hr_and_exercise_midnight():
    a,b = "2025-01-01 23:50:00 +0000","2025-01-02 00:10:00 +0000"
    batch = xml([("表",16,a,b)],"HKQuantityTypeIdentifierAppleExerciseTime","min")
    data, _ = daily_values(batch,{"exercise_min":"表"}, ZoneInfo("UTC"))
    assert sorted(data.values()) == [8,8]
    batch = xml([("表",60,a,a),("表",68,b,b)],"HKQuantityTypeIdentifierRestingHeartRate","count/min")
    data, _ = daily_values(batch,{"resting_hr":"表"}, ZoneInfo("Asia/Shanghai"))
    assert data == {(date(2025,1,2),"resting_hr"):64}


def test_bad_units_ignore_unrelated_and_bad_times():
    a,b = "2025-01-01 23:50:00 +0000","2025-01-02 00:10:00 +0000"
    batch = xml([("表",16,a,b)],"HKQuantityTypeIdentifierStepCount","km")
    assert not batch.samples and batch.audit["单位不匹配"] == 1
    batch = xml([("表",16,b,a)],"HKQuantityTypeIdentifierStepCount","count")
    assert not batch.samples and batch.audit["异常 XML 记录"] == 1
