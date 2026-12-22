import report


def test_priced_items_are_summed():
    data = [
        {"check": "unattached_volumes", "region": "r", "items": [{"id": "v", "gb": 100}]},
        {"check": "nat_gateways", "region": "r", "items": [{"id": "n"}]},
    ]
    text, count = report.render(data)
    assert count == 2
    assert "$40.00" in text


def test_unpriced_items_say_so_and_errors_are_shown():
    data = [
        {"check": "stopped_instances", "region": "r", "items": [{"id": "i"}]},
        {"check": "snapshots", "region": "r", "error": "AccessDenied"},
    ]
    text, count = report.render(data)
    assert "disk still bills" in text
    assert "ERROR AccessDenied" in text
    assert count == 1


def test_regions_scanned_are_printed():
    data = [{"check": "snapshots", "region": "r1", "items": []},
            {"check": "s3_buckets", "region": "global", "items": []}]
    text, count = report.render(data)
    assert "scanned: global, r1" in text
    assert count == 0


def test_an_error_alone_is_not_clean():
    data = [{"check": "snapshots", "region": "r", "error": "AccessDenied"}]
    text, count = report.render(data)
    assert count == 0
    assert "1 error(s): report is incomplete" in text
    assert report.exit_code(data) == 1


def test_exit_code_is_zero_only_when_nothing_found_and_no_errors():
    clean = [{"check": "snapshots", "region": "r", "items": []}]
    found = [{"check": "snapshots", "region": "r", "items": [{"id": "s", "gb": 1}]}]
    assert report.exit_code(clean) == 0
    assert report.exit_code(found) == 1
