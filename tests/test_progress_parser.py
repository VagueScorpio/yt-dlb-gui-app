"""Unit tests for yt-dlp real-time stdout progress parser."""

from __future__ import annotations

from yt_dlp_gui.core.progress_parser import parse_yt_dlp_line


def test_parse_standard_download_progress() -> None:
    ev = parse_yt_dlp_line(
        "[download]  42.3% of   15.20MiB at    2.45MiB/s ETA 00:03"
    )
    assert ev is not None
    assert ev.percent == 42.3
    assert ev.size == "15.20MiB"
    assert ev.speed == "2.45MiB/s"
    assert ev.eta == "00:03"
    assert ev.phase == "Downloading"


def test_parse_destination_and_title_stripping() -> None:
    ev = parse_yt_dlp_line(
        "[download] Destination: /home/user/Downloads/Cool Video Title.f137.mp4"
    )
    assert ev is not None
    assert ev.detected_title == "Cool Video Title"


def test_parse_merger_and_extract_audio() -> None:
    ev_merge = parse_yt_dlp_line(
        '[Merger] Merging formats into "/home/user/Downloads/Final Cut.mp4"'
    )
    assert ev_merge is not None
    assert ev_merge.phase == "Merging"
    assert ev_merge.detected_title == "Final Cut"

    ev_audio = parse_yt_dlp_line(
        "[ExtractAudio] Destination: /home/user/Downloads/Podcast Ep 1.mp3"
    )
    assert ev_audio is not None
    assert ev_audio.phase == "Extracting Audio"
    assert ev_audio.detected_title == "Podcast Ep 1"


def test_parse_already_downloaded_and_postprocessing() -> None:
    ev = parse_yt_dlp_line(
        "[download] /tmp/Track One.mp4 has already been downloaded"
    )
    assert ev is not None
    assert ev.percent == 100.0
    assert ev.detected_title == "Track One"

    ev_sb = parse_yt_dlp_line("[SponsorBlock] Removing 2 segments")
    assert ev_sb is not None
    assert ev_sb.phase == "Post-processing"
