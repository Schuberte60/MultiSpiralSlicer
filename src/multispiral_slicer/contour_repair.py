"""Lückentolerante Schnittkonturen für nicht wasserdichte STL-Modelle.

Viele CAD-Exporte (z. B. Rumpfsegmente aus mehreren Flächenstücken) liefern
Schnitte, deren Linienzüge an Stoßstellen nicht exakt geschlossen sind
(typisch 0,01..0,2 mm Spalt). ``trimesh.section`` verwirft solche offenen Züge,
dann fehlt die Kontur ganz. Hier werden die Schnittsegmente direkt gesammelt,
gerundet zusammengefügt und verbleibende offene Enden paarweise überbrückt,
sofern ihr Abstand unter ``gap_tolerance`` liegt. Das STL wird nicht verändert.
"""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import linemerge, polygonize, unary_union


def _chains(lines):
    merged = linemerge(MultiLineString(lines)) if len(lines) > 1 else lines[0]
    return [merged] if merged.geom_type == "LineString" else list(merged.geoms)


def tolerant_section_rings(mesh: trimesh.Trimesh, z: float, gap_tolerance: float = 0.3,
                           stats: dict | None = None) -> list[np.ndarray]:
    segs = trimesh.intersections.mesh_plane(mesh, [0.0, 0.0, 1.0], [0.0, 0.0, float(z)])
    if segs is None or len(segs) == 0:
        return []
    xy = np.round(np.asarray(segs)[:, :, :2], 5)
    keep = np.linalg.norm(xy[:, 0] - xy[:, 1], axis=1) > 1e-6
    lines = [LineString(s) for s in xy[keep]]
    if not lines:
        return []
    chains = _chains(lines)
    # Offene Enden sammeln: Endpunkte mit Grad 1 (T-Knoten/Stummel zählen nicht)
    pts = np.round(np.vstack([np.asarray(c.coords)[[0, -1]] for c in chains if not c.is_ring]
                             or [np.empty((0, 2))]), 5)
    if len(pts):
        uniq, counts = np.unique(pts, axis=0, return_counts=True)
        all_xy = np.round(xy[keep].reshape(-1, 2), 5)
        u_all, c_all = np.unique(all_xy, axis=0, return_counts=True)
        degree = {tuple(p): int(c) for p, c in zip(u_all, c_all)}
        ends = np.asarray([p for p in uniq if degree.get(tuple(p), 0) == 1])
    else:
        ends = np.empty((0, 2))
    bridges = []
    used = set()
    if len(ends) > 1:
        diff = ends[:, None, :] - ends[None, :, :]
        dist = np.linalg.norm(diff, axis=2)
        iu = np.triu_indices(len(ends), 1)
        order = np.argsort(dist[iu])
        for k in order:
            i, j = int(iu[0][k]), int(iu[1][k])
            d = float(dist[i, j])
            if d > gap_tolerance:
                break
            if i in used or j in used:
                continue
            used.update((i, j))
            bridges.append((d, LineString([ends[i], ends[j]])))
    remaining_open = len(ends) - len(used)
    if stats is not None:
        stats["bridges"] = stats.get("bridges", 0) + len(bridges)
        stats["max_bridge_mm"] = max([stats.get("max_bridge_mm", 0.0)] + [d for d, _ in bridges])
        stats["open_ends_left"] = max(stats.get("open_ends_left", 0), remaining_open)
        stats.setdefault("bridge_list", []).extend((float(z), d, b) for d, b in bridges if d > 0.5)
    chains = chains + [b for _, b in bridges]
    faces = list(polygonize(unary_union(chains)))
    rings = []
    for f in faces:
        if f.area > 1e-6:
            rings.append(np.asarray(Polygon(f.exterior).exterior.coords))
    return rings
