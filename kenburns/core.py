"""Ken Burns (pan + zoom) planning — deterministic, pure-stdlib core.

The effect: crop a sub-window of a still image and move/scale that window over
time, then scale each window up to the output size. This module computes, frame
by frame, exactly which source rectangle is visible — with easing — and can emit
an ffmpeg `zoompan` command for the common cases.

Coordinate model (unambiguous, testable):
  - A KeyFrame is (zoom, cx, cy): `zoom >= 1` (1.0 = whole image, 2.0 = 2x in);
    (cx, cy) in [0, 1] is the image point that should sit at the window centre.
  - Visible window in source pixels: w = W / zoom, h = H / zoom, centred on
    (cx*W, cy*H) and clamped so the window stays fully inside the image.
  - Each frame's window is scaled to the output (ow x oh) by the renderer.

Nothing here touches pixels or the network — it returns numbers. Rendering
(ffmpeg) is optional and lives behind the CLI / the emitted command.
"""

from __future__ import annotations

from dataclasses import dataclass

# ---- easing ---------------------------------------------------------------

def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def ease(name: str, t: float) -> float:
    """Map t in [0,1] through an easing curve, returning [0,1]."""
    t = _clamp(t, 0.0, 1.0)
    if name == "linear":
        return t
    if name == "ease_in":
        return t * t
    if name == "ease_out":
        return 1.0 - (1.0 - t) * (1.0 - t)
    if name in ("ease_in_out", "ease"):
        # cubic in/out
        return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2
    if name == "smoothstep":
        return t * t * (3 - 2 * t)
    raise ValueError(f"unknown easing: {name!r}")


EASINGS = ("linear", "ease_in", "ease_out", "ease_in_out", "smoothstep")

# ---- keyframes & presets --------------------------------------------------

@dataclass(frozen=True)
class KeyFrame:
    zoom: float = 1.0   # >= 1.0
    cx: float = 0.5     # focus point x in [0,1]
    cy: float = 0.5     # focus point y in [0,1]

    def validated(self) -> "KeyFrame":
        if self.zoom < 1.0:
            raise ValueError(f"zoom must be >= 1.0, got {self.zoom}")
        return KeyFrame(self.zoom, _clamp(self.cx, 0.0, 1.0), _clamp(self.cy, 0.0, 1.0))


# Named moves → (start, end). Zoom amounts are gentle, broadcast-friendly defaults.
PRESETS: dict[str, tuple[KeyFrame, KeyFrame]] = {
    "zoom_in":    (KeyFrame(1.0, 0.5, 0.5), KeyFrame(1.3, 0.5, 0.5)),
    "zoom_out":   (KeyFrame(1.3, 0.5, 0.5), KeyFrame(1.0, 0.5, 0.5)),
    "pan_left":   (KeyFrame(1.2, 0.7, 0.5), KeyFrame(1.2, 0.3, 0.5)),
    "pan_right":  (KeyFrame(1.2, 0.3, 0.5), KeyFrame(1.2, 0.7, 0.5)),
    "pan_up":     (KeyFrame(1.2, 0.5, 0.7), KeyFrame(1.2, 0.5, 0.3)),
    "pan_down":   (KeyFrame(1.2, 0.5, 0.3), KeyFrame(1.2, 0.5, 0.7)),
    "zoom_in_tl": (KeyFrame(1.0, 0.5, 0.5), KeyFrame(1.4, 0.25, 0.25)),
    "zoom_in_br": (KeyFrame(1.0, 0.5, 0.5), KeyFrame(1.4, 0.75, 0.75)),
}


def preset(name: str) -> tuple[KeyFrame, KeyFrame]:
    if name not in PRESETS:
        raise ValueError(f"unknown preset {name!r}; choices: {', '.join(sorted(PRESETS))}")
    a, b = PRESETS[name]
    return a.validated(), b.validated()

# ---- geometry -------------------------------------------------------------

def window_px(W: int, H: int, kf: KeyFrame) -> tuple[float, float, float, float]:
    """Visible source rectangle (x, y, w, h) for a keyframe, clamped to the image."""
    kf = kf.validated()
    w = W / kf.zoom
    h = H / kf.zoom
    cx_px = _clamp(kf.cx * W, w / 2, W - w / 2)
    cy_px = _clamp(kf.cy * H, h / 2, H - h / 2)
    return (cx_px - w / 2, cy_px - h / 2, w, h)


def n_frames(duration: float, fps: float) -> int:
    if duration <= 0 or fps <= 0:
        raise ValueError("duration and fps must be > 0")
    return max(2, round(duration * fps))

# ---- planning -------------------------------------------------------------

@dataclass(frozen=True)
class Plan:
    width: int
    height: int
    out_width: int
    out_height: int
    fps: float
    duration: float
    start: KeyFrame
    end: KeyFrame
    easing: str = "ease_in_out"


def frames(plan: Plan) -> list[dict]:
    """Per-frame transforms: index, eased t, zoom, and the source crop rect."""
    N = n_frames(plan.duration, plan.fps)
    a, b = plan.start.validated(), plan.end.validated()
    out = []
    for i in range(N):
        t = i / (N - 1)
        te = ease(plan.easing, t)
        kf = KeyFrame(
            zoom=a.zoom + (b.zoom - a.zoom) * te,
            cx=a.cx + (b.cx - a.cx) * te,
            cy=a.cy + (b.cy - a.cy) * te,
        )
        x, y, w, h = window_px(plan.width, plan.height, kf)
        out.append({
            "i": i,
            "t": round(te, 6),
            "zoom": round(kf.zoom, 6),
            "crop": [round(x, 3), round(y, 3), round(w, 3), round(h, 3)],
        })
    return out


def ffmpeg_zoompan(plan: Plan, in_path: str = "in.jpg", out_path: str = "out.mp4") -> str:
    """An ffmpeg command using the `zoompan` filter.

    zoompan interpolates linearly across output frames, so the emitted command is
    linear regardless of `plan.easing` (the eased path is the `frames` manifest).
    x/y track the focus point; expressions are clamped to valid ranges.
    """
    def _n(v: float) -> str:
        return f"{round(v, 6):g}"

    N = n_frames(plan.duration, plan.fps)
    z0, z1 = plan.start.zoom, plan.end.zoom
    cx0, cx1 = plan.start.cx, plan.end.cx
    cy0, cy1 = plan.start.cy, plan.end.cy
    denom = N - 1
    # progress in [0,1] over output frames
    T = f"(on/{denom})"
    Z = f"({_n(z0)}+({_n(z1 - z0)})*{T})"
    CX = f"({_n(cx0)}+({_n(cx1 - cx0)})*{T})"
    CY = f"({_n(cy0)}+({_n(cy1 - cy0)})*{T})"
    # window top-left in scaled-input space, clamped so the ow x oh crop stays inside
    X = f"max(0\\,min(iw*zoom-ow\\,{CX}*iw*zoom-ow/2))"
    Y = f"max(0\\,min(ih*zoom-oh\\,{CY}*ih*zoom-oh/2))"
    vf = (f"zoompan=z='{Z}':x='{X}':y='{Y}':"
          f"d={N}:s={plan.out_width}x{plan.out_height}:fps={plan.fps}")
    return (f"ffmpeg -loop 1 -i {in_path} -vf \"{vf}\" "
            f"-t {plan.duration:g} -r {plan.fps:g} -pix_fmt yuv420p {out_path}")
