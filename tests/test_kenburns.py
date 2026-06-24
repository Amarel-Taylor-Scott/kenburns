"""kenburns core tests — pure stdlib, offline, deterministic."""

from __future__ import annotations

import json

from kenburns import cli
from kenburns.core import (
    EASINGS,
    KeyFrame,
    Plan,
    PRESETS,
    ease,
    ffmpeg_zoompan,
    frames,
    n_frames,
    preset,
    window_px,
)


def test_easing_endpoints_and_bounds():
    for name in EASINGS:
        assert abs(ease(name, 0.0)) < 1e-9
        assert abs(ease(name, 1.0) - 1.0) < 1e-9
        for k in range(11):
            v = ease(name, k / 10)
            assert -1e-9 <= v <= 1 + 1e-9


def test_easing_monotonic_nondecreasing():
    for name in EASINGS:
        prev = -1.0
        for k in range(21):
            v = ease(name, k / 20)
            assert v >= prev - 1e-9, (name, k)
            prev = v


def test_window_clamps_inside_image():
    W, H = 1000, 800
    # extreme focus must not push the window outside the image
    for kf in (KeyFrame(2.0, 0.0, 0.0), KeyFrame(2.0, 1.0, 1.0), KeyFrame(1.0, 0.5, 0.5)):
        x, y, w, h = window_px(W, H, kf)
        assert x >= -1e-6 and y >= -1e-6
        assert x + w <= W + 1e-6 and y + h <= H + 1e-6


def test_window_zoom1_is_full_frame():
    x, y, w, h = window_px(1920, 1080, KeyFrame(1.0, 0.5, 0.5))
    assert (round(x), round(y), round(w), round(h)) == (0, 0, 1920, 1080)


def test_n_frames():
    assert n_frames(5, 30) == 150
    assert n_frames(0.01, 1) == 2  # floor of 2


def test_frames_endpoints_match_keyframes():
    plan = Plan(2000, 1500, 1920, 1080, 30, 4, KeyFrame(1.0), KeyFrame(1.5), "linear")
    fr = frames(plan)
    assert len(fr) == 120
    assert abs(fr[0]["zoom"] - 1.0) < 1e-6
    assert abs(fr[-1]["zoom"] - 1.5) < 1e-6
    # zoom is monotonic for a zoom-in
    zs = [f["zoom"] for f in fr]
    assert all(zs[i] <= zs[i + 1] + 1e-9 for i in range(len(zs) - 1))


def test_every_frame_crop_inside_source():
    plan = Plan(3000, 2000, 1920, 1080, 24, 3, *preset("zoom_in_br"), "ease_in_out")
    for f in frames(plan):
        x, y, w, h = f["crop"]
        assert x >= -1e-3 and y >= -1e-3
        assert x + w <= 3000 + 1e-3 and y + h <= 2000 + 1e-3


def test_all_presets_valid():
    for name in PRESETS:
        a, b = preset(name)
        assert a.zoom >= 1.0 and b.zoom >= 1.0
        for kf in (a, b):
            assert 0.0 <= kf.cx <= 1.0 and 0.0 <= kf.cy <= 1.0


def test_ffmpeg_command_has_expected_tokens():
    plan = Plan(4000, 3000, 1920, 1080, 30, 5, *preset("zoom_in"))
    cmd = ffmpeg_zoompan(plan, "photo.jpg", "clip.mp4")
    for tok in ("ffmpeg", "zoompan", "s=1920x1080", "fps=30", "photo.jpg", "clip.mp4", "d=150"):
        assert tok in cmd, tok


def test_cli_json_roundtrips():
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main(["plan", "--width", "2000", "--height", "1500",
                       "--preset", "pan_right", "--fps", "25", "--duration", "2",
                       "--format", "json"])
    assert rc == 0
    doc = json.loads(buf.getvalue())
    assert doc["n_frames"] == 50
    assert len(doc["frames"]) == 50
    assert doc["source"] == [2000, 1500]


def test_cli_smoke_exit_zero():
    for argv in (["presets"], ["version"],
                 ["plan", "--width", "800", "--height", "600", "--format", "summary"],
                 ["plan", "--width", "800", "--height", "600", "--format", "ffmpeg"]):
        assert cli.main(argv) == 0, argv
