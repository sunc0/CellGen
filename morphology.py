"""Cell morphology: inner shapes derived from the cell boundary.

The inset is computed with Shapely's buffer() when available, then
rounded. corner_rounding is a real shape transformation:
  0   = sharp polygon following the wall
  0.5 = smooth closed curve
  1   = circle tangent to the nearest wall

Rounding pulls vertices toward the inscribed circle of the inset
polygon, not its mean radius. That keeps the inner shape inside the
inset boundary — the shape never pokes past the wall regardless of
corner_rounding. Increasing "Inset from wall" makes the inset polygon
smaller, so the shape scales down proportionally.

A final _fit_inside() safety pass clamps any vertex that would still
end up outside the inset polygon (possible only for highly concave
deformed cells).
"""

import math


def _centroid(poly):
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


def _point_segment_distance(px, py, ax, ay, bx, by):
    dx = bx - ax
    dy = by - ay
    L2 = dx * dx + dy * dy
    if L2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = max(0.0, min(1.0, t))
    cx = ax + t * dx
    cy = ay + t * dy
    return math.hypot(px - cx, py - cy)


def _inradius(poly):
    cx, cy = _centroid(poly)
    min_d = float("inf")
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        d = _point_segment_distance(cx, cy, ax, ay, bx, by)
        if d < min_d:
            min_d = d
    return max(0.0, min_d)


def _chaikin(poly, iterations):
    if iterations <= 0:
        return poly
    pts = list(poly)
    for _ in range(iterations):
        n = len(pts)
        if n < 3:
            return pts
        new = []
        for i in range(n):
            p = pts[i]
            q = pts[(i + 1) % n]
            new.append((0.75 * p[0] + 0.25 * q[0],
                        0.75 * p[1] + 0.25 * q[1]))
            new.append((0.25 * p[0] + 0.75 * q[0],
                        0.25 * p[1] + 0.75 * q[1]))
        pts = new
    return pts


def _round_to_circle(poly, t):
    """Pull vertices toward the inscribed circle of poly.

    Uses inradius, not mean radius. For a convex polygon every vertex
    lies at or beyond the inscribed radius, so the pull is always
    inward or neutral — the shape cannot cross the boundary.
    """
    if t <= 0 or len(poly) < 3:
        return poly
    cx, cy = _centroid(poly)
    r_in = _inradius(poly)
    if r_in < 1e-9:
        return poly

    pulled = []
    for x, y in poly:
        dx = x - cx
        dy = y - cy
        r = math.hypot(dx, dy)
        if r < 1e-9:
            pulled.append((x, y))
            continue
        new_r = r * (1.0 - t) + r_in * t
        pulled.append((cx + dx / r * new_r, cy + dy / r * new_r))

    iterations = 1 if t < 0.75 else 2
    return _chaikin(pulled, iterations)


def _ray_polygon_t(cx, cy, px, py, poly):
    """Parameter t along ray C->P where it exits polygon.

    t = 1 means P is on the boundary. t > 1 means P is inside.
    t < 1 means P is outside.
    """
    rx = px - cx
    ry = py - cy
    if abs(rx) < 1e-12 and abs(ry) < 1e-12:
        return float("inf")
    best_t = float("inf")
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        sx = bx - ax
        sy = by - ay
        denom = rx * sy - ry * sx
        if abs(denom) < 1e-12:
            continue
        qx = ax - cx
        qy = ay - cy
        t = (qx * sy - qy * sx) / denom
        u = (qx * ry - qy * rx) / denom
        if t > 0 and 0.0 <= u <= 1.0 and t < best_t:
            best_t = t
    return best_t


def _fit_inside(shape, container, safety=0.98):
    """Scale shape about its centroid so every vertex fits inside
    container. Returns shape unchanged if it already fits."""
    cx, cy = _centroid(shape)
    scale = 1.0
    for px, py in shape:
        t = _ray_polygon_t(cx, cy, px, py, container)
        if t < scale:
            scale = t
    if scale >= 1.0:
        return shape
    scale = max(0.05, scale * safety)
    return [(cx + (x - cx) * scale, cy + (y - cy) * scale)
            for x, y in shape]


def _largest_polygon(geom):
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type == "Polygon":
        return geom
    if geom.geom_type == "MultiPolygon":
        if len(geom.geoms) == 0:
            return None
        return max(geom.geoms, key=lambda g: g.area)
    if geom.geom_type == "GeometryCollection":
        polys = [g for g in geom.geoms if g.geom_type == "Polygon"]
        if not polys:
            return None
        return max(polys, key=lambda g: g.area)
    return None


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def inset_rounded_polygon(poly, inset_ratio=0.25, corner_rounding=0.6):
    """Return a rounded inset copy of a cell polygon.

    inset_ratio:  fraction of the cell's inradius.
    corner_rounding: 0 = sharp polygon, 1 = near-circle tangent to the
                     nearest wall.
    """
    if len(poly) < 3:
        return []

    try:
        from shapely.geometry import Polygon  # noqa: F401
    except ImportError:
        return _inset_fallback(poly, inset_ratio, corner_rounding)

    try:
        return _inset_shapely(poly, inset_ratio, corner_rounding)
    except Exception:
        return _inset_fallback(poly, inset_ratio, corner_rounding)


def _inset_shapely(poly, inset_ratio, corner_rounding):
    from shapely.geometry import Polygon

    cell = Polygon(poly)
    if not cell.is_valid:
        try:
            cell = cell.buffer(0)
        except Exception:
            return []

    cell = _largest_polygon(cell)
    if cell is None or cell.is_empty:
        return []

    r = _inradius(poly)
    if r < 1e-6:
        return []

    ratio = max(0.02, min(0.80, float(inset_ratio)))
    corner_rounding = max(0.0, min(1.0, float(corner_rounding)))

    dist = r * ratio
    inner = None

    for _ in range(8):
        if dist <= 0.01:
            return []
        try:
            candidate = cell.buffer(-dist, join_style=2, mitre_limit=1.5)
        except Exception:
            dist *= 0.7
            continue

        candidate = _largest_polygon(candidate)
        if candidate is None or candidate.is_empty:
            dist *= 0.7
            continue
        if not candidate.is_valid:
            dist *= 0.7
            continue
        if not cell.contains(candidate):
            dist *= 0.7
            continue
        inner = candidate
        break

    if inner is None or inner.is_empty:
        return []

    try:
        coords = list(inner.exterior.coords)[:-1]
    except AttributeError:
        return []

    if len(coords) < 3:
        return []

    rounded = _round_to_circle(coords, corner_rounding)
    rounded = _fit_inside(rounded, coords)
    return rounded


def _inset_fallback(poly, inset_ratio, corner_rounding):
    cx, cy = _centroid(poly)
    ratio = max(0.0, min(0.60, float(inset_ratio)))
    scale = 1.0 - ratio * 0.8
    scaled = [(cx + (x - cx) * scale, cy + (y - cy) * scale)
              for x, y in poly]
    rounded = _round_to_circle(scaled, float(corner_rounding))
    rounded = _fit_inside(rounded, scaled)
    return rounded
