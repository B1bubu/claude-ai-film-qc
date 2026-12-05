import numpy as np

import frame_scan


def test_frozen_run_detected_at_24fps():
    # 48 moving diffs, then 24 low diffs (1.0 s freeze), then moving again.
    diffs = [10.0] * 48 + [0.5] * 24 + [10.0] * 24
    runs = frame_scan.find_frozen_runs(diffs, fps=24)
    assert len(runs) == 1
    assert runs[0]["start_frame"] == 48
    assert runs[0]["duration"] >= 0.5


def test_short_dip_is_not_frozen():
    # 6 low diffs at 24 fps = 0.25 s < 0.5 s threshold.
    diffs = [10.0] * 24 + [0.5] * 6 + [10.0] * 24
    assert frame_scan.find_frozen_runs(diffs, fps=24) == []


def test_frozen_run_at_end_of_stream():
    diffs = [10.0] * 24 + [0.0] * 24
    runs = frame_scan.find_frozen_runs(diffs, fps=24)
    assert len(runs) == 1
    assert runs[0]["end_frame"] == 48


def test_no_frozen_when_all_moving():
    assert frame_scan.find_frozen_runs([5.0] * 100, fps=24) == []


def test_duplicate_run_three_frames():
    # Two True flags = 3 identical frames.
    flags = [False, False, True, True, False]
    runs = frame_scan.find_duplicate_runs(flags)
    assert len(runs) == 1
    assert runs[0]["frames"] == 3


def test_duplicate_run_two_frames_is_ok():
    flags = [False, True, False, True, False]
    assert frame_scan.find_duplicate_runs(flags) == []


def test_duplicate_run_at_end():
    flags = [False] + [True] * 10
    runs = frame_scan.find_duplicate_runs(flags)
    assert len(runs) == 1
    assert runs[0]["frames"] == 11


def test_frame_diffs_identical_frames_zero():
    frame = bytes([100] * frame_scan.FRAME_BYTES)
    assert frame_scan.frame_diffs([frame, frame]) == [0.0]


def test_frame_diffs_opposite_frames_max():
    black = bytes([0] * frame_scan.FRAME_BYTES)
    white = bytes([255] * frame_scan.FRAME_BYTES)
    assert frame_scan.frame_diffs([black, white]) == [255.0]
