from io import BytesIO

import pytest

from wearlog.ingest import demo, read_csv, read_xml


def test_csv_keeps_zero_and_skips_bad_cells():
    b = read_csv(BytesIO(b'date,steps,resting_hr\n2025-01-01,0,nan\nwrong,7,70'))
    assert [r.value for r in b.samples] == [0]
    assert sum(b.audit.values()) == 2


@pytest.mark.parametrize("content", [b'<bad>', b'<HealthData>', b'<!DOCTYPE HealthData [<!ENTITY x "x">]><HealthData/>'])
def test_invalid_xml(content):
    with pytest.raises(ValueError):
        read_xml(BytesIO(content))


def test_csv_schema():
    with pytest.raises(ValueError):
        read_csv(BytesIO(b'date,pulse\n'))


def test_demo_reproducible():
    assert demo() == demo()
