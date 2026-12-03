from datetime import date

import pytest

from slim_xml import slim_file
from wearlog.ingest import read_xml

DATA = b'''<HealthData>
<Record type="other"/>
<Record type="HKQuantityTypeIdentifierStepCount" unit="count" value="10" sourceName="A &amp; B" startDate="2025-01-01 10:00:00 +0800" endDate="2025-01-01 10:02:00 +0800"/>
<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="A" value="HKCategoryValueSleepAnalysisAsleep" startDate="2025-01-01 23:00:00 +0800" endDate="2025-01-02 07:00:00 +0800"><MetadataEntry key="unused"/></Record>
</HealthData>'''


def test_reimport(tmp_path):
    src, dest = tmp_path/"export.xml", tmp_path/"slim.xml"
    src.write_bytes(DATA)
    assert slim_file(src, dest) == 2
    with src.open("rb") as original, dest.open("rb") as reduced:
        assert read_xml(original).samples == read_xml(reduced).samples
    assert b"MetadataEntry" not in dest.read_bytes()
    with pytest.raises(FileExistsError):
        slim_file(src, src)
    assert src.read_bytes() == DATA


def test_cutoff_and_invalid_xml(tmp_path):
    src, dest = tmp_path/"export.xml", tmp_path/"recent.xml"
    src.write_bytes(DATA)
    assert slim_file(src, dest, date(2025,1,2)) == 1
    assert b"2025-01-01 23:00" in dest.read_bytes()
    src.write_bytes(DATA[:-1])
    other = tmp_path/"bad.xml"
    with pytest.raises(ValueError):
        slim_file(src, other)
    assert not other.exists()
