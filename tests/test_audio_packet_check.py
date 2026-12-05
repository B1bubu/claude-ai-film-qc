import audio_packet_check as apc


def test_full_coverage_no_missing():
    pts = [i * 0.1 for i in range(60)]  # 0..5.9 s
    result = apc.bin_packets(pts, duration=6.0, bin_size=0.5)
    assert result["num_bins"] == 12
    assert result["missing_bins"] == []


def test_gap_in_middle():
    pts = [i * 0.1 for i in range(20)] + [4.0 + i * 0.1 for i in range(20)]
    result = apc.bin_packets(pts, duration=6.0, bin_size=0.5)
    # Bins 4..7 cover 2.0-4.0 s and have no packets.
    assert result["missing_bins"] == [4, 5, 6, 7]


def test_audio_stops_early():
    pts = [i * 0.1 for i in range(20)]  # only 0..1.9 s of a 6 s file
    result = apc.bin_packets(pts, duration=6.0, bin_size=0.5)
    assert result["missing_bins"] == [4, 5, 6, 7, 8, 9, 10, 11]


def test_no_packets_all_missing():
    result = apc.bin_packets([], duration=2.0, bin_size=0.5)
    assert result["missing_bins"] == [0, 1, 2, 3]


def test_trailing_partial_bin_ignored():
    # Duration 6.05 s: the last 0.05 s sliver must not create a false bin.
    pts = [i * 0.1 for i in range(60)]
    result = apc.bin_packets(pts, duration=6.05, bin_size=0.5)
    assert result["num_bins"] == 12
    assert result["missing_bins"] == []


def test_zero_duration():
    result = apc.bin_packets([0.0], duration=0.0, bin_size=0.5)
    assert result["num_bins"] == 0
    assert result["missing_bins"] == []
