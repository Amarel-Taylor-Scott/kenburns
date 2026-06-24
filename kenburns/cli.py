"""kenburns CLI — plan a pan/zoom (Ken Burns) move over a still image.

  kenburns plan  --width 4000 --height 3000 --out-width 1920 --out-height 1080 \\
                 --fps 30 --duration 5 --preset zoom_in --format ffmpeg
  kenburns presets
  kenburns version

Formats: ffmpeg (a ready command), json (full per-frame manifest), summary.
Pure stdlib. Rendering needs ffmpeg, but planning never does.
"""

from __future__ import annotations

import argparse
import json
import sys

from .core import (
    EASINGS,
    KeyFrame,
    Plan,
    PRESETS,
    ffmpeg_zoompan,
    frames,
    preset,
)

try:
    from .__version__ import __version__
except Exception:  # pragma: no cover
    __version__ = "0.0.0"


def _build_plan(a: argparse.Namespace) -> Plan:
    if a.preset:
        start, end = preset(a.preset)
    else:
        start = KeyFrame(a.start_zoom, a.start_cx, a.start_cy)
        end = KeyFrame(a.end_zoom, a.end_cx, a.end_cy)
    return Plan(a.width, a.height, a.out_width, a.out_height,
                a.fps, a.duration, start, end, a.easing)


def cmd_plan(a: argparse.Namespace) -> int:
    plan = _build_plan(a)
    if a.format == "ffmpeg":
        if a.easing != "linear":
            print(f"# note: zoompan renders linearly; "
                  f"for '{a.easing}' easing render from --format json frames",
                  file=sys.stderr)
        print(ffmpeg_zoompan(plan, a.input, a.output))
    elif a.format == "json":
        fr = frames(plan)
        print(json.dumps({
            "source": [a.width, a.height],
            "output": [a.out_width, a.out_height],
            "fps": a.fps, "duration": a.duration, "easing": a.easing,
            "n_frames": len(fr),
            "ffmpeg": ffmpeg_zoompan(plan, a.input, a.output),
            "frames": fr,
        }, indent=2))
    else:  # summary
        fr = frames(plan)
        f0, fN = fr[0], fr[-1]
        print(f"{len(fr)} frames @ {a.fps}fps ({a.duration}s), easing={a.easing}")
        print(f"  start  zoom {f0['zoom']:.3f}  crop {f0['crop']}")
        print(f"  end    zoom {fN['zoom']:.3f}  crop {fN['crop']}")
    return 0


def cmd_presets(_: argparse.Namespace) -> int:
    for name in sorted(PRESETS):
        a, b = PRESETS[name]
        print(f"{name:14} ({a.zoom:.2f},{a.cx:.2f},{a.cy:.2f}) -> "
              f"({b.zoom:.2f},{b.cx:.2f},{b.cy:.2f})")
    return 0


def cmd_version(_: argparse.Namespace) -> int:
    print(__version__)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kenburns", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command")

    pl = sub.add_parser("plan", help="Plan a pan/zoom move")
    pl.add_argument("--width", type=int, required=True, help="source image width (px)")
    pl.add_argument("--height", type=int, required=True, help="source image height (px)")
    pl.add_argument("--out-width", type=int, default=1920)
    pl.add_argument("--out-height", type=int, default=1080)
    pl.add_argument("--fps", type=float, default=30.0)
    pl.add_argument("--duration", type=float, default=5.0, help="seconds")
    pl.add_argument("--preset", choices=sorted(PRESETS), help="named move")
    pl.add_argument("--easing", choices=EASINGS, default="ease_in_out")
    pl.add_argument("--start-zoom", type=float, default=1.0)
    pl.add_argument("--start-cx", type=float, default=0.5)
    pl.add_argument("--start-cy", type=float, default=0.5)
    pl.add_argument("--end-zoom", type=float, default=1.3)
    pl.add_argument("--end-cx", type=float, default=0.5)
    pl.add_argument("--end-cy", type=float, default=0.5)
    pl.add_argument("--format", choices=("ffmpeg", "json", "summary"), default="ffmpeg")
    pl.add_argument("--input", default="in.jpg", help="ffmpeg input path")
    pl.add_argument("--output", default="out.mp4", help="ffmpeg output path")
    pl.set_defaults(func=cmd_plan)

    sub.add_parser("presets", help="List named moves").set_defaults(func=cmd_presets)
    sub.add_parser("version", help="Print version").set_defaults(func=cmd_version)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
