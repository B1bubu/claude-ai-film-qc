import scene_cut_check as scc


def test_compare_exact_match():
    result = scc.compare_expected([3.0, 6.5], [3.0, 6.5], tolerance=0.5)
    assert result["missing"] == []
    assert result["extra"] == []
    assert len(result["matched"]) == 2


def test_compare_within_tolerance():
    result = scc.compare_expected([3.2], [3.0], tolerance=0.5)
    assert result["missing"] == []
    assert result["matched"][0]["delta"] == 0.2


def test_compare_missing_cut():
    result = scc.compare_expected([3.0], [3.0, 6.0], tolerance=0.5)
    assert result["missing"] == [6.0]


def test_compare_extra_cut():
    result = scc.compare_expected([3.0, 4.5], [3.0], tolerance=0.5)
    assert result["extra"] == [4.5]


def test_compare_no_detected():
    result = scc.compare_expected([], [3.0], tolerance=0.5)
    assert result["missing"] == [3.0]
    assert result["extra"] == []
