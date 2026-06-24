# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-06-23

### Added
- Deterministic Ken Burns planner: per-frame source crop rectangles with easing.
- Keyframe model `(zoom, cx, cy)` with window clamping to the image bounds.
- Easings: linear, ease_in, ease_out, ease_in_out (cubic), smoothstep.
- Named presets: zoom_in/out, pan_left/right/up/down, zoom_in_tl/br.
- `ffmpeg zoompan` command emitter (linear) + full JSON per-frame manifest.
- `kenburns` CLI (plan/presets/version). Pure stdlib. 11 offline tests + CI.
