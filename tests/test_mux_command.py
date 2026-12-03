"""build_mux_command: stream mapping of the final ffmpeg command."""
import types
from pathlib import Path

from remuxy.core.mux_command import build_mux_command


def media(path, subs=()):
    """Media-like object: video #0, one original audio #1, then the given subtitle codecs."""
    streams = [{"index": i + 2, "codec_type": "subtitle", "codec_name": c} for i, c in enumerate(subs)]
    return types.SimpleNamespace(path=Path(path), video={"index": 0},
                                 audios=[{"index": 1, "codec_name": "ac3", "tags": {"language": "eng"}}],
                                 subs=streams)


def command(tgt):
    args = types.SimpleNamespace(replace=False, append=False, default=False, audio=0, keep_sub_default=False,
                                 bitrate=None, lang="por", title=None)
    src = media("example-movie-1.dub.mkv")
    cmd = build_mux_command(args, src, tgt, src.audios[0], "aac", "anull", 0.0, 2, Path("out.mkv"))[0]
    return cmd


def maps(cmd):
    return [cmd[i + 1] for i, x in enumerate(cmd) if x == "-map"]


def test_subtitles_come_from_their_own_input():
    # A sparse subtitle track (forced-only: a few events in hours) on the same input as the video made ffmpeg hold
    # the new audio's input back: either the audio landed far behind the video in the file or, with
    # -max_interleave_delta 0, the whole movie was buffered in RAM.
    tgt = media("example-movie-1.mkv", subs=["hdmv_pgs_subtitle", "subrip", "mov_text"])
    cmd = command(tgt)
    assert [cmd[i + 1] for i, x in enumerate(cmd) if x == "-i"] == ["example-movie-1.mkv", "example-movie-1.dub.mkv",
                                                                   "example-movie-1.mkv"]
    assert maps(cmd)[-4:] == ["2:2", "2:3", "2:4", "0:t?"]
    assert maps(cmd)[0] == "0:0"
    assert "-max_interleave_delta" not in cmd  # the default (10 s) bounds the buffer; 0 meant "wait forever"


def test_no_extra_input_without_subtitles():
    cmd = command(media("example-movie-2.mkv", subs=["unknown_sub"]))  # unsupported: left out
    assert cmd.count("-i") == 2
    assert not any(m.startswith("2:") for m in maps(cmd))
