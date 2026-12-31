import subprocess

import pytest

from worker import frames


def clip(path, *sources, vf="null"):
    inputs = [arg for source in sources for arg in ("-f", "lavfi", "-i", source)]
    joined = "".join(f"[{i}:v]" for i in range(len(sources)))
    graph = f"{joined}concat=n={len(sources)}:v=1:a=0,{vf}"
    subprocess.run(
        ["ffmpeg", "-v", "error", *inputs, "-filter_complex", graph, str(path)], check=True
    )
    return path


def color(name, seconds):
    return f"color=c={name}:s=160x160:d={seconds}"


def test_a_still_video_gives_one_frame(tmp_path):
    video = clip(tmp_path / "still.mp4", color("red", 8))
    assert len(frames.extract(video, tmp_path)) == 1


def test_each_new_scene_gives_a_frame(tmp_path):
    video = clip(tmp_path / "two.mp4", color("red", 4), color("blue", 4))
    assert len(frames.extract(video, tmp_path)) == 2


def test_frame_count_is_capped_across_the_whole_video(tmp_path):
    video = clip(tmp_path / "busy.mp4", "testsrc2=s=160x160:d=60")
    found = frames.extract(video, tmp_path)
    assert len(found) == frames.MAX_FRAMES


def test_sharpest_picks_the_frame_in_focus(tmp_path):
    video = clip(
        tmp_path / "focus.mp4",
        "testsrc2=s=320x320:d=4",
        "testsrc2=s=320x320:d=4",
        vf="boxblur=8:enable='lt(t,4)'",
    )
    found = frames.extract(video, tmp_path)
    assert frames.sharpest(found) != found[0]
