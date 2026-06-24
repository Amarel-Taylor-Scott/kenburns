# kenburns

[![CI](https://github.com/Amarel-Taylor-Scott/kenburns/actions/workflows/ci.yml/badge.svg)](https://github.com/Amarel-Taylor-Scott/kenburns/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)

Plan a **Ken Burns** (pan + zoom) move over a still image. `kenburns` is a
deterministic, **pure-stdlib** planner: it computes, frame by frame, exactly which
sub-rectangle of the source image is visible — with easing — and emits a ready
`ffmpeg` `zoompan` command. Planning never touches pixels or the network; only the
final render needs ffmpeg.

Built for turning photos into motion for social video (image→video), slideshows,
and title cards.

## Install

```bash
pip install kenburns        # or: pip install -e .
```

## Use

```bash
# Emit a ready ffmpeg command (the common path)
kenburns plan --width 4000 --height 3000 --out-width 1920 --out-height 1080 \
              --fps 30 --duration 5 --preset zoom_in --input photo.jpg --output clip.mp4

# Full per-frame manifest (with easing) as JSON — render it with any tool
kenburns plan --width 4000 --height 3000 --preset pan_right --format json

# A human summary
kenburns plan --width 800 --height 600 --preset zoom_in_br --format summary

kenburns presets     # list named moves
```

### Named moves (`--preset`)

`zoom_in`, `zoom_out`, `pan_left`, `pan_right`, `pan_up`, `pan_down`,
`zoom_in_tl`, `zoom_in_br` — or build your own with
`--start-zoom/--start-cx/--start-cy` and the matching `--end-*` flags.

### Easing

`linear`, `ease_in`, `ease_out`, `ease_in_out` (default), `smoothstep`.

> The `--format ffmpeg` command uses `zoompan`, which interpolates **linearly**.
> For non-linear easing, render from the `--format json` per-frame manifest (each
> frame carries the exact source `crop` rectangle to scale to your output size).

## Model

A keyframe is `(zoom, cx, cy)`: `zoom >= 1` (1.0 = whole image), and `(cx, cy)` in
`[0,1]` is the image point at the window centre. The visible window is
`W/zoom × H/zoom`, clamped to stay inside the image. The move interpolates from the
start keyframe to the end keyframe through the chosen easing.

## Develop

```bash
pip install -e ".[dev]"
pytest -q
```

Pure stdlib (`dataclasses`, `argparse`, `json`). No runtime dependencies.

## License

MIT — see [LICENSE](LICENSE).
