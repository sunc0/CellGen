"""Coral: differential line growth with fill mode.

A single closed loop grows by subdividing long segments and folding
inside a boundary. `centering` prevents the loop from drifting away
from the canvas centre. `fill_mode` can fill the inside of the loop.

Three features that keep growth symmetric:
- The seed is a perfect circle with no radius jitter.
- Long segments subdivide immediately across the entire loop, so no
  region gets a head start.
- Bulk translation is not a concern once centering is applied.
"""

import math
import random


def _boundary_key(x, y, cell):
    return (int(math.floor(x / cell)), int(math.floor(y / cell)))


def _neighbor_cells(cx, cy):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            yield (cx + dx, cy + dy)


def _boundary_force(x, y, width, height, shape, margin, strength):
    fx = 0.0
    fy = 0.0
    if shape == "Rectangle":
        if x < margin:
            fx += margin - x
        elif x > width - margin:
            fx -= x - (width - margin)
        if y < margin:
            fy += margin - y
        elif y > height - margin:
            fy -= y - (height - margin)
    else:
        cx = width * 0.5
        cy = height * 0.5
        rx = max(1.0, width * 0.5 - margin)
        ry = max(1.0, height * 0.5 - margin)
        nx = (x - cx) / rx
        ny = (y - cy) / ry
        d = math.hypot(nx, ny)
        if d > 1.0:
            push = (d - 1.0) * min(rx, ry)
            fx -= (nx / d) * push
            fy -= (ny / d) * push
    return fx * strength, fy * strength


def _clamp_to_boundary(x, y, width, height, shape, margin):
    if shape == "Rectangle":
        return (
            max(margin, min(width - margin, x)),
            max(margin, min(height - margin, y)),
        )
    cx = width * 0.5
    cy = height * 0.5
    rx = max(1.0, width * 0.5 - margin)
    ry = max(1.0, height * 0.5 - margin)
    nx = (x - cx) / rx
    ny = (y - cy) / ry
    d = math.hypot(nx, ny)
    if d > 1.0:
        x = cx + (nx / d) * rx
        y = cy + (ny / d) * ry
    return x, y


def generate_coral(width, height, seed, params):
    rng = random.Random(seed)

    max_nodes = int(params.get("max_nodes", 2000))
    start_nodes = int(params.get("start_nodes", 24))
    iterations = int(params.get("iterations", 800))
    start_radius = float(params.get("start_radius", 0.30))
    segment_length = float(params.get("segment_length", 5.0))
    repel_radius = float(params.get("repel_radius", 25.0))
    repulsion = float(params.get("repulsion", 0.9))
    attraction = float(params.get("attraction", 0.5))
    alignment = float(params.get("alignment", 0.5))
    step_size = float(params.get("step_size", 0.25))
    randomness = float(params.get("randomness", 0.25))
    centering = float(params.get("centering", 0.1))
    boundary = params.get("boundary", "Ellipse")
    margin = float(params.get("margin", 30.0))
    boundary_strength = float(params.get("boundary_strength", 1.0))

    start_nodes = max(3, min(start_nodes, max_nodes))
    max_nodes = max(3, max_nodes)
    radius = max(5.0, start_radius * min(width, height))
    cx = width * 0.5
    cy = height * 0.5

    # Perfect circle: no radius or position jitter. Symmetric seed,
    # symmetric growth. Any asymmetry comes from randomness in the
    # growth forces themselves, which acts uniformly around the loop.
    nodes = []
    for i in range(start_nodes):
        angle = 2.0 * math.pi * i / start_nodes
        nodes.append([cx + math.cos(angle) * radius,
                      cy + math.sin(angle) * radius])

    for _ in range(iterations):
        n = len(nodes)
        if n < 3:
            break
        forces = [[0.0, 0.0] for _ in range(n)]

        # Attraction and alignment.
        for i in range(n):
            curr = nodes[i]
            prev = nodes[(i - 1) % n]
            nxt = nodes[(i + 1) % n]
            for nb in (prev, nxt):
                dx = nb[0] - curr[0]
                dy = nb[1] - curr[1]
                d = math.hypot(dx, dy)
                if d > 1e-9:
                    f = attraction * (d - segment_length)
                    forces[i][0] += (dx / d) * f
                    forces[i][1] += (dy / d) * f
            midx = (prev[0] + nxt[0]) * 0.5
            midy = (prev[1] + nxt[1]) * 0.5
            forces[i][0] += alignment * (midx - curr[0])
            forces[i][1] += alignment * (midy - curr[1])

        # Repulsion via spatial hash.
        cell = max(1e-6, repel_radius)
        grid = {}
        for i, (x, y) in enumerate(nodes):
            grid.setdefault(_boundary_key(x, y, cell), []).append(i)

        for i in range(n):
            x, y = nodes[i]
            gx, gy = _boundary_key(x, y, cell)
            for key in _neighbor_cells(gx, gy):
                bucket = grid.get(key)
                if not bucket:
                    continue
                for j in bucket:
                    if j <= i:
                        continue
                    if j == (i + 1) % n or j == (i - 1) % n:
                        continue
                    dx = x - nodes[j][0]
                    dy = y - nodes[j][1]
                    d = math.hypot(dx, dy)
                    if d < 1e-9 or d >= repel_radius:
                        continue
                    f = repulsion * segment_length * (1.0 - d / repel_radius)
                    ux, uy = dx / d, dy / d
                    forces[i][0] += ux * f
                    forces[i][1] += uy * f
                    forces[j][0] -= ux * f
                    forces[j][1] -= uy * f

        # Boundary pressure.
        for i in range(n):
            bx, by = _boundary_force(
                nodes[i][0], nodes[i][1], width, height,
                boundary, margin, boundary_strength,
            )
            forces[i][0] += bx
            forces[i][1] += by

        # Randomness.
        for i in range(n):
            forces[i][0] += rng.gauss(0.0, randomness * segment_length)
            forces[i][1] += rng.gauss(0.0, randomness * segment_length)

        # Centering: gentle pull toward canvas centre.
        if centering > 0.0:
            cx_all = sum(nodes[i][0] for i in range(n)) / n
            cy_all = sum(nodes[i][1] for i in range(n)) / n
            dcx = (width * 0.5 - cx_all) * centering
            dcy = (height * 0.5 - cy_all) * centering
            for i in range(n):
                forces[i][0] += dcx
                forces[i][1] += dcy

        # Integrate.
        for i in range(n):
            x = nodes[i][0] + forces[i][0] * step_size
            y = nodes[i][1] + forces[i][1] * step_size
            x, y = _clamp_to_boundary(
                x, y, width, height, boundary, margin,
            )
            nodes[i][0] = x
            nodes[i][1] = y

        # Segment subdivision. No per-iteration cap: every over-length
        # segment splits immediately so no region gets a head start.
        if len(nodes) < max_nodes:
            new_nodes = []
            n = len(nodes)
            for i in range(n):
                a = nodes[i]
                b = nodes[(i + 1) % n]
                new_nodes.append(a)
                dx = b[0] - a[0]
                dy = b[1] - a[1]
                d = math.hypot(dx, dy)
                if d > segment_length * 1.5 and len(new_nodes) < max_nodes:
                    mx = (a[0] + b[0]) * 0.5
                    my = (a[1] + b[1]) * 0.5
                    px = -dy / d
                    py = dx / d
                    nudge = rng.gauss(
                        0.0, randomness * segment_length * 0.5
                    )
                    new_nodes.append([
                        mx + px * nudge, my + py * nudge,
                    ])
            nodes = new_nodes

    return nodes


def coral_svg(width=800, height=800, seed=1,
              max_nodes=2000, start_nodes=24, start_radius=0.30,
              iterations=800, segment_length=5.0,
              repel_radius=25.0, repulsion=0.9,
              attraction=0.5, alignment=0.5,
              step_size=0.25, randomness=0.25,
              centering=0.1,
              boundary="Ellipse", margin=30.0,
              boundary_strength=1.0,
              stroke="#111111", stroke_width=1.5,
              background="#ffffff", fill_mode="none",
              return_info=False):
    params = {
        "max_nodes": max_nodes, "start_nodes": start_nodes,
        "start_radius": start_radius, "iterations": iterations,
        "segment_length": segment_length,
        "repel_radius": repel_radius, "repulsion": repulsion,
        "attraction": attraction, "alignment": alignment,
        "step_size": step_size, "randomness": randomness,
        "centering": centering,
        "boundary": boundary, "margin": margin,
        "boundary_strength": boundary_strength,
    }
    nodes = generate_coral(width, height, seed, params)

    head = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
    )
    bg = ""
    if background and background.lower() not in ("transparent", "none"):
        bg = f'<rect width="100%" height="100%" fill="{background}"/>'

    info = {"ok": len(nodes) >= 3, "nodes": len(nodes), "message": ""}
    if len(nodes) < 3:
        info["message"] = (
            "The line collapsed. Increase iterations or reduce "
            "collision pressure."
        )
        svg = head + bg + "</svg>"
        return (svg, info) if return_info else svg

    d = "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in nodes) + " Z"

    if fill_mode == "fill":
        body = f'<path d="{d}" fill="{stroke}" stroke="none"/>'
    else:
        body = (
            f'<path d="{d}" fill="none" stroke="{stroke}" '
            f'stroke-width="{stroke_width}" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )

    svg = head + bg + body + "</svg>"
    return (svg, info) if return_info else svg