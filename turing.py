"""Turing-like patterns from the Gray-Scott model.

Spatial variation modes:
- Horizontal: linear gradient left -> right.
- Radial: concentric rings from the canvas centre.
- Sinusoidal: horizontal wave, alternating bands.

`spatial_variation` is the amplitude (0 = uniform feed).
`spatial_period` sets the sinusoidal period (fraction of width per cycle).
"""

import numpy as np


def _laplacian_9(a):
    p = np.pad(a, 1, mode="edge")
    n = p[:-2, 1:-1]
    s = p[2:, 1:-1]
    w = p[1:-1, :-2]
    e = p[1:-1, 2:]
    nw = p[:-2, :-2]
    ne = p[:-2, 2:]
    sw = p[2:, :-2]
    se = p[2:, 2:]
    return (4.0 * (n + s + e + w) + (nw + ne + sw + se)
            - 20.0 * a) / 6.0


def _spatial_mask(h, w, mode, variation, period):
    """Return a (h, w) multiplier array for feed.

    Variation 0 -> constant 1.0.
    Variation > 0 -> values in [1 - var, 1 + var] at the extremes.
    """
    if variation <= 0.0:
        return None

    if mode == "Radial":
        yy, xx = np.mgrid[0:h, 0:w]
        cx = (w - 1) * 0.5
        cy = (h - 1) * 0.5
        r_max = max(1.0, np.hypot(cx, cy))
        r = np.hypot(xx - cx, yy - cy) / r_max
        base = 1.0 - 2.0 * r  # +1 at centre, -1 at far corner
    elif mode == "Sinusoidal":
        xs = np.linspace(0.0, 1.0, w)
        p = max(0.05, float(period))
        base = np.sin(2.0 * np.pi * xs / p)[None, :]
        base = np.broadcast_to(base, (h, w))
    else:  # Horizontal (linear gradient)
        xs = np.linspace(-1.0, 1.0, w)[None, :]
        base = np.broadcast_to(xs, (h, w))

    return 1.0 + variation * base


def gray_scott_field(width, height, seed,
                     scale=4, steps=3000,
                     feed=0.0367, kill=0.0649,
                     du=0.16, dv=0.08,
                     spatial_variation=0.0,
                     spatial_mode="Horizontal",
                     spatial_period=0.5):
    h = max(48, int(height // max(1, scale)))
    w = max(48, int(width // max(1, scale)))

    rng = np.random.default_rng(seed)

    U = np.ones((h, w), dtype=np.float64)
    V = np.zeros((h, w), dtype=np.float64)

    density = 0.012
    V[rng.random((h, w)) < density] = 1.0

    n_blocks = max(10, int(w * h / 3500))
    for _ in range(n_blocks):
        x = int(rng.integers(0, max(1, w - 2)))
        y = int(rng.integers(0, max(1, h - 2)))
        V[y:y + 2, x:x + 2] = 1.0

    if not V.any():
        V[h // 2, w // 2] = 1.0

    U[V > 0.0] = 0.35

    mask = _spatial_mask(h, w, spatial_mode, spatial_variation, spatial_period)
    feed_field = feed if mask is None else feed * mask

    for _ in range(int(steps)):
        uvv = U * V * V
        U += du * _laplacian_9(U) - uvv + feed_field * (1.0 - U)
        V += dv * _laplacian_9(V) + uvv - (kill + feed) * V
        np.clip(U, 0.0, 1.0, out=U)
        np.clip(V, 0.0, 1.0, out=V)

    return V, float(scale)


def _adaptive_level(field, threshold_fraction):
    lo, hi = np.percentile(field, [1.0, 99.0])
    if hi - lo < 1e-6:
        return None, float(lo), float(hi)
    frac = float(np.clip(threshold_fraction, 0.05, 0.95))
    return float(lo + frac * (hi - lo)), float(lo), float(hi)


def _extract_contours(field, level, smoothing):
    try:
        from skimage import measure
    except ImportError as exc:
        raise RuntimeError(
            "Turing-like mode needs scikit-image. "
            "Install with: pip install scikit-image"
        ) from exc

    pad = 2
    padded = np.pad(field, pad, mode="constant", constant_values=0.0)

    raw = measure.find_contours(
        padded, level,
        fully_connected="low",
        positive_orientation="low",
    )

    out = []
    for contour in raw:
        if len(contour) < 3:
            continue
        if smoothing > 0.0:
            try:
                contour = measure.approximate_polygon(
                    contour, tolerance=float(smoothing)
                )
            except Exception:
                pass
        if len(contour) < 3:
            continue
        out.append([
            (float(col - pad), float(row - pad))
            for row, col in contour
        ])
    return out


def _background_rect(background):
    if background and background.lower() not in ("transparent", "none"):
        return f'<rect width="100%" height="100%" fill="{background}"/>'
    return ""


def turing_svg(width=800, height=800, seed=1,
               scale=4, steps=3000,
               feed=0.0367, kill=0.0649,
               threshold=0.50,
               smoothing=0.35,
               spatial_variation=0.0,
               spatial_mode="Horizontal",
               spatial_period=0.5,
               foreground="#111111", background="#ffffff",
               mode="fill", stroke_width=2.0,
               return_info=False):
    field, scale = gray_scott_field(
        width=width, height=height, seed=seed,
        scale=scale, steps=steps,
        feed=feed, kill=kill,
        spatial_variation=spatial_variation,
        spatial_mode=spatial_mode,
        spatial_period=spatial_period,
    )

    level, lo, hi = _adaptive_level(field, threshold)

    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
    )
    bg = _background_rect(background)

    info = {
        "ok": False,
        "coverage": 0.0,
        "level": level,
        "field_min": lo,
        "field_max": hi,
        "message": "",
    }

    if level is None:
        info["message"] = (
            "Field is uniform: seeds died or canvas saturated. "
            "Stay in the corridor: feed 0.014–0.078, kill 0.045–0.070, "
            "kill/feed 0.7–3.9."
        )
        svg = head + bg + "</svg>"
        return (svg, info) if return_info else svg

    coverage = float(np.mean(field > level))
    info["coverage"] = coverage

    contours = _extract_contours(field, level, smoothing)

    if not contours:
        info["message"] = (
            "No contour at the chosen threshold. Try threshold ≈ 0.5 or "
            "adjust feed / kill."
        )
        svg = head + bg + "</svg>"
        return (svg, info) if return_info else svg

    subpaths = []
    for pts in contours:
        if len(pts) < 3:
            continue
        d = "M " + " L ".join(
            f"{x * scale:.2f},{y * scale:.2f}" for x, y in pts
        ) + " Z"
        subpaths.append(d)

    if not subpaths:
        info["message"] = "Contours existed but were too short."
        svg = head + bg + "</svg>"
        return (svg, info) if return_info else svg

    path_data = " ".join(subpaths)

    if mode == "fill":
        body = (
            f'<path d="{path_data}" fill="{foreground}" '
            f'fill-rule="evenodd"/>'
        )
    else:
        body = (
            f'<path d="{path_data}" fill="none" '
            f'stroke="{foreground}" stroke-width="{stroke_width}" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )

    svg = head + bg + body + "</svg>"
    info["ok"] = True

    if coverage < 0.002:
        info["message"] = (
            "Almost no active region: seeds probably died. Increase feed "
            "or move kill closer to 1.1–2.0 × feed."
        )
    elif coverage > 0.985:
        info["message"] = (
            "Field nearly saturated. Increase kill or lower feed."
        )

    return (svg, info) if return_info else svg
