import numpy as np

import audio_rms_check as arc

SR = 48000


def test_rms_of_silence_is_zero():
    samples = np.zeros(SR, dtype=np.float32)
    assert arc.rms_windows(samples, SR) == [0.0, 0.0]


def test_rms_of_constant_signal():
    samples = np.full(SR, 0.5, dtype=np.float32)
    values = arc.rms_windows(samples, SR)
    assert len(values) == 2
    assert all(abs(v - 0.5) < 1e-6 for v in values)


def test_rms_windows_partial_tail_kept():
    samples = np.full(int(SR * 1.25), 0.25, dtype=np.float32)
    values = arc.rms_windows(samples, SR)
    assert len(values) == 3  # 0.5 + 0.5 + 0.25 (half-window tail is kept)


def test_rms_windows_tiny_tail_dropped():
    # AAC padding tail: 1.0 s of signal + 0.014 s of near-silence must not
    # become a third "window" that false-FAILs a clean take.
    signal = np.full(SR, 0.25, dtype=np.float32)
    tail = np.zeros(int(SR * 0.014), dtype=np.float32)
    values = arc.rms_windows(np.concatenate([signal, tail]), SR)
    assert len(values) == 2


def test_rms_empty():
    assert arc.rms_windows(np.array([], dtype=np.float32), SR) == []


def test_midband_ratio_440hz_tone_is_high():
    t = np.arange(SR) / SR
    tone = (0.5 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)
    assert arc.midband_ratio(tone, SR) > 0.9


def test_midband_ratio_100hz_tone_is_low():
    t = np.arange(SR) / SR
    tone = (0.5 * np.sin(2 * np.pi * 100 * t)).astype(np.float32)
    assert arc.midband_ratio(tone, SR) < 0.1


def test_midband_ratio_silence_is_zero():
    assert arc.midband_ratio(np.zeros(SR, dtype=np.float32), SR) == 0.0
