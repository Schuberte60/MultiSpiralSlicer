"""Segment preparation: optional inner plug sleeve and bed-level Z normalization."""
from __future__ import annotations

import math

import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import triangulate

SLEEVE_POSITIONS = ("top", "bottom")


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


def _ring(main: Polygon, inset: float, wall: float, what: str) -> Polygon:
    """Ring of width ``wall`` whose outer edge lies ``inset`` mm inside ``main``."""
    outer = main.buffer(-inset, join_style="round") if inset > 0 else main
    inner = outer.buffer(-wall, join_style="round") if not outer.is_empty else outer
    if outer.is_empty or inner.is_empty:
        raise ValueError(f"{what}-Kontur ist für die gewählte Manschettenwandstärke/Passung zu schmal.")
    ring = outer.difference(inner)
    if ring.geom_type != "Polygon":
        raise ValueError(f"Die {what}-Hauptkontur ergibt mehrere Manschettenteile; Geometrie prüfen.")
    return ring


def prepare_segment_mesh(mesh: trimesh.Trimesh, *, sleeve_print: bool = False,
                         sleeve_height: float = 5.0, sleeve_clearance: float = 0.5,
                         sleeve_wall_thickness: float = 1.2,
                         sleeve_sample_depth: float = 0.1,
                         sleeve_position: str = "top",
                         sleeve_shoulder_angle: float = 0.0,
                         drop_to_bed: bool = True) -> tuple[trimesh.Trimesh, dict]:
    """Optionally add a sleeve on the largest upper or lower contour, then put Z-min at 0.

    ``sleeve_position`` "top" places the sleeve above the segment, "bottom" below it
    (the segment is lifted by the sleeve height). ``sleeve_shoulder_angle`` > 0 adds a
    stepped transition ring (shoulder) between segment contour and sleeve whose outer
    edge moves inward at this angle from vertical (typically 45); 0 = no shoulder.
    """
    if sleeve_height <= 0 or sleeve_wall_thickness <= 0 or sleeve_sample_depth <= 0 or sleeve_clearance < 0:
        raise ValueError("Manschettenhöhe/Wandstärke/Abtasttiefe müssen >0 und Spiel >=0 sein.")
    if sleeve_position not in SLEEVE_POSITIONS:
        raise ValueError("Manschettenposition muss 'top' oder 'bottom' sein.")
    if not 0.0 <= sleeve_shoulder_angle < 80.0:
        raise ValueError("Schulterwinkel muss zwischen 0 (aus) und < 80 Grad liegen.")
    source = mesh.copy()
    original_bounds = source.bounds.copy()
    zmin, zmax = map(float, (original_bounds[0, 2], original_bounds[1, 2]))
    top = sleeve_position == "top"
    info = {"sleeve_print": bool(sleeve_print), "sleeve_height_mm": 0.0,
            "sleeve_position": sleeve_position,
            "sleeve_clearance_mm_per_side": float(sleeve_clearance),
            "sleeve_wall_thickness_mm": float(sleeve_wall_thickness),
            "sleeve_shoulder_height_mm": 0.0, "sleeve_shoulder_angle_deg": float(sleeve_shoulder_angle),
            "z_shift_mm": 0.0, "original_z_min_mm": zmin}
    parts = [source]
    if sleeve_print:
        label = "obere" if top else "untere"
        sample_z = zmax - sleeve_sample_depth if top else zmin + sleeve_sample_depth
        section = source.section(plane_origin=[0, 0, sample_z], plane_normal=[0, 0, 1])
        if section is None:
            raise ValueError(f"Keine {label} Schnittkontur für die Steckmanschette gefunden.")
        candidates = []
        for ring in section.discrete:
            if len(ring) < 4 or np.linalg.norm(ring[0, :2] - ring[-1, :2]) > 1e-4:
                continue
            polygon = Polygon(ring[:, :2])
            if polygon.is_valid and polygon.area > 1.0:
                candidates.append(polygon)
        if not candidates:
            raise ValueError(f"Keine geschlossene {label} Hauptkontur für die Steckmanschette gefunden.")
        main = max(candidates, key=lambda polygon: polygon.area)
        inset = sleeve_wall_thickness + sleeve_clearance
        ring_geometry = _ring(main, inset, sleeve_wall_thickness, label)

        # Optional shoulder: stacked rings whose outer edge walks from the segment
        # contour (inset 0) to the sleeve contour (inset = wall + clearance).
        shoulder_height = 0.0
        shoulder_rings: list[Polygon] = []
        if sleeve_shoulder_angle > 0 and inset > 0:
            shoulder_height = inset / math.tan(math.radians(sleeve_shoulder_angle))
            steps = max(1, math.ceil(shoulder_height / 0.2 - 1e-9))
            # step k (0 = next to the segment) uses the inset reached at its far end
            shoulder_rings = [_ring(main, inset * (k + 1) / (steps + 1), sleeve_wall_thickness, label)
                              for k in range(steps)]
        dz = shoulder_height / len(shoulder_rings) if shoulder_rings else 0.0
        if top:
            for k, ring in enumerate(shoulder_rings):
                parts.append(_extrude_ring(ring, zmax + k * dz, dz))
            sleeve_z0 = zmax + shoulder_height
        else:
            for k, ring in enumerate(shoulder_rings):
                parts.append(_extrude_ring(ring, zmin - (k + 1) * dz, dz))
            sleeve_z0 = zmin - shoulder_height - sleeve_height
        parts.append(_extrude_ring(ring_geometry, sleeve_z0, sleeve_height))
        info.update({"sleeve_height_mm": float(sleeve_height),
                     "main_contour_area_mm2": float(main.area),
                     "sleeve_outer_inset_mm": float(inset),
                     "sleeve_shoulder_height_mm": float(shoulder_height),
                     "sleeve_shoulder_steps": len(shoulder_rings)})
    result = trimesh.util.concatenate(parts) if len(parts) > 1 else source
    if drop_to_bed:
        shift = -float(result.bounds[0, 2])
        result.apply_translation([0.0, 0.0, shift])
        info["z_shift_mm"] = shift
    info["output_bounds"] = result.bounds.tolist()
    return result, info
