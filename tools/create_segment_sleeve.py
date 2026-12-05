#!/usr/bin/env python3
"""Prepare a hull segment for bed-first printing and add an inner plug sleeve.

The sleeve follows the largest closed XY contour near the original upper end.
The STL is translated so its lowest Z is zero. A 5 mm sleeve is added above
its former upper edge. The sleeve's outer edge is inset by wall_thickness plus
clearance; its radial thickness is wall_thickness.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import triangulate


def extrude_ring(poly: Polygon, z0: float, height: float) -> trimesh.Trimesh:
    if not poly.is_valid or poly.is_empty or len(poly.interiors) == 0:
        raise ValueError("Manschettenring ist ungültig oder besitzt keine Innenkontur.")
    tris = [t for t in triangulate(poly) if poly.covers(t.representative_point())]
    coords = list(poly.exterior.coords)[:-1]
    holes = [list(r.coords)[:-1] for r in poly.interiors]
    all_rings = [coords] + holes
    flat = [p for ring in all_rings for p in ring]
    lookup = {tuple(p): i for i, p in enumerate(flat)}
    faces2 = []
    for tri in tris:
        ids = [lookup[tuple(p)] for p in list(tri.exterior.coords)[:3]]
        faces2.append(ids)
    n = len(flat)
    verts = np.vstack((np.c_[flat, np.full(n, z0)], np.c_[flat, np.full(n, z0 + height)]))
    faces = []
    for a, b, c in faces2:
        faces.extend(([c, b, a], [a+n, b+n, c+n]))
    for ring in all_rings:
        ids = [lookup[tuple(p)] for p in ring]
        for a, b in zip(ids, ids[1:] + ids[:1]):
            faces.extend(([a, b, b+n], [a, b+n, a+n]))
    mesh = trimesh.Trimesh(vertices=verts, faces=np.asarray(faces), process=True)
    if not mesh.is_watertight:
        raise ValueError("Erzeugte Manschette ist nicht wasserdicht; Export abgebrochen.")
    return mesh


def build(input_path: Path, output_path: Path, height: float, clearance: float,
          wall_thickness: float, sample_depth: float) -> dict:
    source = trimesh.load(str(input_path), force="mesh", process=True)
    if not isinstance(source, trimesh.Trimesh) or source.is_empty:
        raise ValueError("STL enthält kein auswertbares Mesh.")
    zmin, zmax = map(float, (source.bounds[0, 2], source.bounds[1, 2]))
    sample_z = zmax - sample_depth
    section = source.section(plane_origin=[0, 0, sample_z], plane_normal=[0, 0, 1])
    if section is None:
        raise ValueError("Kein oberer Schichtquerschnitt gefunden.")
    candidates = []
    for ring in section.discrete:
        if len(ring) < 4 or np.linalg.norm(ring[0, :2] - ring[-1, :2]) > 1e-4:
            continue
        p = Polygon(ring[:, :2])
        if p.is_valid and p.area > 1.0:
            candidates.append(p)
    if not candidates:
        raise ValueError("Keine geschlossene Hauptkontur am oberen Ende gefunden.")
    main = max(candidates, key=lambda p: p.area)
    # The outer boundary of the sleeve is inset by the wall thickness plus fit clearance.
    sleeve_outer = main.buffer(-(wall_thickness + clearance), join_style="round")
    sleeve_inner = sleeve_outer.buffer(-wall_thickness, join_style="round")
    if sleeve_outer.is_empty or sleeve_inner.is_empty:
        raise ValueError("Kontur zu schmal für die gewählte Wandstärke/Passung.")
    sleeve_ring = sleeve_outer.difference(sleeve_inner)
    if sleeve_ring.geom_type != "Polygon":
        raise ValueError("Hauptkontur ergibt mehrere Manschettenteile; bitte Geometrie prüfen.")
    sleeve = extrude_ring(sleeve_ring, zmax - zmin, height)
    source.apply_translation([0, 0, -zmin])
    result = trimesh.util.concatenate([source, sleeve])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.export(str(output_path))
    return {
        "input_bounds": [[float(x) for x in row] for row in [[*source.bounds[0][:2], zmin], [*source.bounds[1][:2], zmax]]],
        "output_bounds": result.bounds.tolist(), "main_contour_area_mm2": float(main.area),
        "sleeve_height_mm": height, "radial_clearance_mm_per_side": clearance,
        "sleeve_wall_thickness_mm": wall_thickness,
        "sleeve_outer_inset_mm": wall_thickness + clearance,
        "watertight_output": bool(result.is_watertight),
        "source_components": len(source.split(only_watertight=False)),
        "output_faces": int(len(result.faces)),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Rumpfsegment auf Z=0 setzen und innere Steckmanschette ergänzen")
    ap.add_argument("input", type=Path)
    ap.add_argument("--output", type=Path, default=Path("output/r-seg1_mit_manschette.stl"))
    ap.add_argument("--sleeve-height", type=float, default=5.0)
    ap.add_argument("--clearance", type=float, default=0.5, help="Radiales Spiel je Seite in mm")
    ap.add_argument("--wall-thickness", type=float, default=1.2, help="Manschettenwandstärke; Standard 3 x 0,4 mm")
    ap.add_argument("--sample-depth", type=float, default=0.1, help="Abstand der Konturabtastung vom oberen Rand")
    a = ap.parse_args()
    if min(a.sleeve_height, a.wall_thickness, a.sample_depth) <= 0 or a.clearance < 0:
        ap.error("Höhe, Wandstärke und Abtasttiefe müssen >0, Spiel >=0 sein.")
    info = build(a.input, a.output, a.sleeve_height, a.clearance, a.wall_thickness, a.sample_depth)
    for k, v in info.items(): print(f"{k}: {v}")
    print(f"STL geschrieben: {a.output}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
