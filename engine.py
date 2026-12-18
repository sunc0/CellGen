"""Organic cellular geometry engine.

Bounded power-diagram cells with shared-edge deformation.
Optional inner shapes derived from the cell boundary.
Supports fill mode: one combined SVG path with fill-rule evenodd.
"""

import hashlib
import math
import random

from morphology import inset_rounded_polygon


def _clip_polygon(poly, nx, ny, c):
    if not poly:
        return []
    result = []
    n = len(poly)
    for i in range(n):
        p = poly[i]
        q = poly[(i + 1) % n]
        dp = nx * p[0] + ny * p[1] - c
        dq = nx * q[0] + ny * q[1] - c
        if dp <= 1e-9:
            result.append(p)
        if (dp < 0 < dq) or (dq < 0 < dp):
            t = dp / (dp - dq)
            result.append((p[0] + t * (q[0] - p[0]),
                           p[1] + t * (q[1] - p[1])))
    return result


def _uniform_sites(width, height, count, rng):
    return [(rng.uniform(0, width), rng.uniform(0, height), 0.0)
            for _ in range(count)]


def _pack_sites(width, height, count, rng, size_variation):
    area = float(width * height)
    base_r = math.sqrt(area / max(1, count) / math.pi) * 0.78
    placed = []
    max_attempts = count * 120
    for _ in range(max_attempts):
        if len(placed) >= count:
            break
        r = base_r * math.exp(rng.gauss(0.0, 0.5 * size_variation))
        r = max(base_r * 0.28, min(base_r * 3.0, r))
        if r * 2 >= width or r * 2 >= height:
            continue
        x = rng.uniform(r, width - r)
        y = rng.uniform(r, height - r)
        min_gap = base_r * 0.08
        ok = True
        for sx, sy, sr in placed:
            if (x - sx) ** 2 + (y - sy) ** 2 < (r + sr + min_gap) ** 2:
                ok = False
                break
        if ok:
            placed.append((x, y, r))
    while len(placed) < count:
        r = base_r * rng.uniform(0.4, 1.6)
        r = min(r, width * 0.45, height * 0.45)
        x = rng.uniform(r, max(r, width - r))
        y = rng.uniform(r, max(r, height - r))
        placed.append((x, y, r))
    return [(x, y, r * r) for x, y, r in placed[:count]]


def _cluster_sites(width, height, count, rng, cluster_strength):
    n_clusters = max(
        2,
        int(round(2 + math.sqrt(count) * 0.6 * (1.0 - cluster_strength))),
    )
    n_clusters = min(n_clusters, count)
    centers = []
    min_sep = max(width, height) * (0.08 + 0.12 * cluster_strength)
    for _ in range(n_clusters):
        for _try in range(40):
            x = rng.uniform(0, width)
            y = rng.uniform(0, height)
            if all(math.hypot(x - cx, y - cy) >= min_sep
                   for cx, cy in centers):
                centers.append((x, y))
                break
        else:
            centers.append((rng.uniform(0, width),
                            rng.uniform(0, height)))
    spread = max(width, height) * (
        0.012 + 0.10 * (1.0 - cluster_strength)
    )
    min_dist = math.sqrt(width * height / max(1, count)) * 0.30
    sites = [(cx, cy, 0.0) for cx, cy in centers]
    attempts = 0
    max_attempts = count * 150
    while len(sites) < count and attempts < max_attempts:
        attempts += 1
        if rng.random() < 0.75 and len(sites) > n_clusters:
            px, py, _ = sites[rng.randrange(len(sites))]
        else:
            px, py = centers[rng.randrange(len(centers))]
        angle = rng.uniform(0, 2 * math.pi)
        dist = abs(rng.gauss(0, spread))
        nx = px + dist * math.cos(angle)
        ny = py + dist * math.sin(angle)
        if not (1 <= nx < width - 1 and 1 <= ny < height - 1):
            continue
        if any((nx - sx) ** 2 + (ny - sy) ** 2 < min_dist * min_dist
               for sx, sy, _ in sites):
            continue
        sites.append((nx, ny, 0.0))
    while len(sites) < count:
        sites.append((rng.uniform(0, width),
                      rng.uniform(0, height), 0.0))
    return sites[:count]


def make_sites(width, height, count, mechanism, seed,
               cluster_strength=0.5, size_variation=0.5):
    rng = random.Random(seed)
    if mechanism == "Random packing":
        return _pack_sites(width, height, count, rng, size_variation)
    if mechanism == "Cluster growth":
        return _cluster_sites(width, height, count, rng, cluster_strength)
    return _uniform_sites(width, height, count, rng)


def generate_cells(width, height, sites):
    cells = []
    for i, (px, py, pw) in enumerate(sites):
        poly = [(0.0, 0.0), (float(width), 0.0),
                (float(width), float(height)), (0.0, float(height))]
        for j, (qx, qy, qw) in enumerate(sites):
            if i == j:
                continue
            nx = 2.0 * (qx - px)
            ny = 2.0 * (qy - py)
            c = (qx * qx + qy * qy) - (px * px + py * py) + (pw - qw)
            poly = _clip_polygon(poly, nx, ny, c)
            if not poly:
                break
        if len(poly) >= 3:
            cells.append(poly)
    return cells


def _polygon_centroid(poly):
    A = 0.0
    cx = 0.0
    cy = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        cross = x0 * y1 - x1 * y0
        A += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(A) < 1e-9:
        return poly[0]
    A *= 0.5
    return (cx / (6.0 * A), cy / (6.0 * A))


def relax_sites(sites, width, height, iterations=1):
    for _ in range(int(iterations)):
        cells = generate_cells(width, height, sites)
        if len(cells) != len(sites):
            break
        new_sites = []
        for site, cell in zip(sites, cells):
            cx, cy = _polygon_centroid(cell)
            new_sites.append((cx, cy, site[2]))
        sites = new_sites
    return sites


def _edge_seed(seed, key):
    raw = (f"{seed}|{key[0][0]:.5f},{key[0][1]:.5f}|"
           f"{key[1][0]:.5f},{key[1][1]:.5f}")
    return int(hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16], 16)


def deform_shared_edges(cells, width, height, count, seed,
                        strength=0.35, detail=8, smoothness=0.85):
    if strength <= 0.0 or detail < 2:
        return cells
    avg_scale = math.sqrt((width * height) / max(1, count))
    amplitude_base = avg_scale * 0.14 * strength
    smoothness = max(0.0, min(1.0, float(smoothness)))
    harmonics = max(1, int(round(5.0 - 4.0 * smoothness)))
    edge_cache = {}

    def key_point(p):
        return (round(p[0], 5), round(p[1], 5))

    for poly in cells:
        n = len(poly)
        for i in range(n):
            a = poly[i]
            b = poly[(i + 1) % n]
            ka = key_point(a)
            kb = key_point(b)
            if ka == kb:
                continue
            key = tuple(sorted((ka, kb)))
            if key in edge_cache:
                continue
            start, end = (a, b) if ka <= kb else (b, a)
            dx = end[0] - start[0]
            dy = end[1] - start[1]
            length = math.hypot(dx, dy)
            if length < 1e-8:
                edge_cache[key] = [start, end]
                continue
            ux = -dy / length
            uy = dx / length
            amp = min(amplitude_base, length * 0.08)
            rng = random.Random(_edge_seed(seed, key))
            coeffs = [rng.uniform(-1.0, 1.0) for _ in range(harmonics)]
            samples = max(3, int(detail))
            path = []
            for step in range(samples + 1):
                t = step / samples
                offset = sum(
                    coeffs[k] * math.sin((k + 1) * math.pi * t)
                    for k in range(harmonics)
                )
                offset *= amp / max(1.0, harmonics * 0.72)
                path.append((start[0] + dx * t + ux * offset,
                             start[1] + dy * t + uy * offset))
            path[0] = start
            path[-1] = end
            edge_cache[key] = path

    result = []
    for poly in cells:
        rebuilt = []
        n = len(poly)
        for i in range(n):
            a = poly[i]
            b = poly[(i + 1) % n]
            ka = key_point(a)
            kb = key_point(b)
            key = tuple(sorted((ka, kb)))
            path = edge_cache.get(key)
            if path is None:
                rebuilt.append(a)
                continue
            if ka > kb:
                path = list(reversed(path))
            rebuilt.extend(path[:-1])
        if len(rebuilt) >= 3:
            result.append(rebuilt)
    return result


def is_geometry_valid(cells):
    """Fast degenerate-polygon check without Shapely.

    Checks that every cell has at least 3 vertices and non-zero signed
    area. Does not detect self-intersections; those are unlikely at
    default deformation strengths and are visual-only if they occur.

    The previous version called Shapely's Polygon().is_valid() for
    every cell, which cost ~150-250 ms per 180-cell generation.
    """
    for poly in cells:
        n = len(poly)
        if n < 3:
            return False
        area = 0.0
        for i in range(n):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % n]
            area += x0 * y1 - x1 * y0
        if abs(area) < 1e-6:
            return False
    return True


def _poly_to_d(poly):
    return "M " + " L ".join(
        f"{x:.3f},{y:.3f}" for x, y in poly
    ) + " Z"


def cells_to_svg(cells, width, height, stroke, stroke_width,
                 background="#ffffff", inner_shapes=None,
                 fill_mode="none"):
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}">'
    ]
    if background and background.lower() not in ("transparent", "none"):
        parts.append(
            f'<rect width="100%" height="100%" fill="{background}"/>'
        )

    if fill_mode == "ring":
        subpaths = []
        for i, poly in enumerate(cells):
            subpaths.append(_poly_to_d(poly))
            if inner_shapes and i < len(inner_shapes) and inner_shapes[i]:
                subpaths.append(_poly_to_d(inner_shapes[i]))
        d = " ".join(subpaths)
        parts.append(
            f'<path d="{d}" fill="{stroke}" fill-rule="evenodd" '
            f'stroke="{stroke}" stroke-width="{stroke_width}" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )
    else:
        parts.append(
            '<g fill="none" stroke-linejoin="round" '
            'stroke-linecap="round">'
        )
        for i, poly in enumerate(cells):
            pts = " ".join(f"{x:.3f},{y:.3f}" for x, y in poly)
            parts.append(
                f'<polygon points="{pts}" stroke="{stroke}" '
                f'stroke-width="{stroke_width}"/>'
            )
            if inner_shapes and i < len(inner_shapes) and inner_shapes[i]:
                inner = inner_shapes[i]
                inner_pts = " ".join(
                    f"{x:.3f},{y:.3f}" for x, y in inner
                )
                parts.append(
                    f'<polygon points="{inner_pts}" stroke="{stroke}" '
                    f'stroke-width="{stroke_width * 0.7:.2f}"/>'
                )
        parts.append("</g>")

    parts.append("</svg>")
    return "\n".join(parts)


def generate_svg(width=800, height=800, count=180,
                 mechanism="Random packing", seed=1,
                 cluster_strength=0.5, size_variation=0.4, relax=2,
                 stroke="#222222", stroke_width=2.0,
                 background="#ffffff", deformation=0.15,
                 edge_detail=9, edge_smoothness=0.9,
                 morphology=None, fill_mode="none"):
    sites = make_sites(
        width, height, count, mechanism, seed,
        cluster_strength=cluster_strength,
        size_variation=size_variation,
    )
    if relax and int(relax) > 0:
        sites = relax_sites(sites, width, height, int(relax))

    cells = generate_cells(width, height, sites)
    cells = deform_shared_edges(
        cells, width, height, count, seed,
        strength=deformation, detail=edge_detail,
        smoothness=edge_smoothness,
    )
    if not is_geometry_valid(cells):
        cells = deform_shared_edges(
            generate_cells(width, height, sites),
            width, height, count, seed,
            strength=deformation * 0.5, detail=edge_detail,
            smoothness=edge_smoothness,
        )

    inner_shapes = None
    if morphology and morphology.get("enabled"):
        inner_shapes = []
        inset = morphology.get("inset", 0.2)
        rounding = morphology.get("corner_rounding", 0.5)
        for poly in cells:
            inner_shapes.append(
                inset_rounded_polygon(poly, inset, rounding)
            )

    return cells_to_svg(
        cells, width, height,
        stroke=stroke, stroke_width=stroke_width,
        background=background, inner_shapes=inner_shapes,
        fill_mode=fill_mode,
    )
