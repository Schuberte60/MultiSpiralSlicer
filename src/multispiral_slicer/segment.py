"""Segment preparation: optional inner plug sleeve and bed-level Z normalization."""
from __future__ import annotations

import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import triangulate


def _extrude_ring(poly: Polygon, z0: float, height: float) -> trimesh.Trimesh:
    if not poly.is_valid or poly.is_empty or len(poly.interiors) == 0:
        raise ValueError("Manschettenring ist ungültig oder besitzt keine Innenkontur.")
    triangles = [t for t in triangulate(poly) if poly.covers(t.representative_point())]
    rings = [list(poly.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in poly.interiors]
    flat = [point for ring in rings for point in ring]
    lookup = {tuple(point): i for i, point in enumerate(flat)}
    faces_2d = []
    for tri in triangles:
        faces_2d.append([lookup[tuple(p)] for p in list(tri.exterior.coords)[:3]])
    count = len(flat)
    vertices = np.vstack((np.c_[flat, np.full(count, z0)],
                          np.c_[flat, np.full(count, z0 + height)]))
    faces = []
    for a, b, c in faces_2d:
        faces.extend(([c, b, a], [a + count, b + count, c + count]))
    for ring in rings:
        ids = [lookup[tuple(p)] for p in ring]
        for a, b in zip(ids, ids[1:] + ids[:1]):
            faces.extend(([a, b, b + count], [a, b + count, a + count]))
    sleeve = trimesh.Trimesh(vertices=vertices, faces=np.asarray(faces), process=True)
    if not sleeve.is_watertight:
        raise ValueError("Erzeugte Steckmanschette ist nicht wasserdicht.")
    return sleeve


def prepare_segment_mesh(mesh: trimesh.Trimesh, *, sleeve_print: bool = False,
                         sleeve_height: float = 5.0, sleeve_clearance: float = 0.5,
                         sleeve_wall_thickness: float = 1.2,
                         sleeve_sample_depth: float = 0.1,
                         drop_to_bed: bool = True) -> tuple[trimesh.Trimesh, dict]:
    """Optionally add a sleeve on the largest upper contour, then put Z-min at 0."""
    if sleeve_height <= 0 or sleeve_wall_thickness <= 0 or sleeve_sample_depth <= 0 or sleeve_clearance < 0:
        raise ValueError("Manschettenhöhe/Wandstärke/Abtasttiefe müssen >0 und Spiel >=0 sein.")
    source = mesh.copy()
    original_bounds = source.bounds.copy()
    zmin, zmax = map(float, (original_bounds[0, 2], original_bounds[1, 2]))
    info = {"sleeve_print": bool(sleeve_print), "sleeve_height_mm": 0.0,
            "sleeve_clearance_mm_per_side": float(sleeve_clearance),
            "sleeve_wall_thickness_mm": float(sleeve_wall_thickness),
            "z_shift_mm": 0.0, "original_z_min_mm": zmin}
    parts = [source]
    if sleeve_print:
        sample_z = zmax - sleeve_sample_depth
        section = source.section(plane_origin=[0, 0, sample_z], plane_normal=[0, 0, 1])
        if section is None:
            raise ValueError("Keine obere Schnittkontur für die Steckmanschette gefunden.")
        candidates = []
        for ring in section.discrete:
            if len(ring) < 4 or np.linalg.norm(ring[0, :2] - ring[-1, :2]) > 1e-4:
                continue
            polygon = Polygon(ring[:, :2])
            if polygon.is_valid and polygon.area > 1.0:
                candidates.append(polygon)
        if not candidates:
            raise ValueError("Keine geschlossene obere Hauptkontur für die Steckmanschette gefunden.")
        main = max(candidates, key=lambda polygon: polygon.area)
        outer = main.buffer(-(sleeve_wall_thickness + sleeve_clearance), join_style="round")
        inner = outer.buffer(-sleeve_wall_thickness, join_style="round") if not outer.is_empty else outer
        if outer.is_empty or inner.is_empty:
            raise ValueError("Obere Kontur ist für die gewählte Manschettenwandstärke/Passung zu schmal.")
        ring_geometry = outer.difference(inner)
        if ring_geometry.geom_type != "Polygon":
            raise ValueError("Die obere Hauptkontur ergibt mehrere Manschettenteile; Geometrie prüfen.")
        sleeve = _extrude_ring(ring_geometry, zmax, sleeve_height)
        parts.append(sleeve)
        info.update({"sleeve_height_mm": float(sleeve_height),
                     "main_contour_area_mm2": float(main.area),
                     "sleeve_outer_inset_mm": float(sleeve_wall_thickness + sleeve_clearance)})
    result = trimesh.util.concatenate(parts) if len(parts) > 1 else source
    if drop_to_bed:
        result.apply_translation([0.0, 0.0, -zmin])
        info["z_shift_mm"] = -zmin
    info["output_bounds"] = result.bounds.tolist()
    return result, info
