#!/usr/bin/env python3
"""MultiSpiralSlicer 2.2.0: Spiralpfade, Bodenfüllung und zeitliche Bead-/Duesenabstandsdiagnose.

G-Code wird auf Anforderung als vollständiger Marlin-Druckauftrag exportiert.
Geometrische Kandidaten und Diagnosewerte sind keine Druckfreigabe.
"""
from __future__ import annotations
import argparse
import sys
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from shapely.geometry import Polygon, MultiPolygon, GeometryCollection

__VERSION__ = "2.8.1"
_EPS = 1e-7


def load_mesh(path: Path) -> trimesh.Trimesh:
    if not path.is_file():
        raise FileNotFoundError(f"STL-Datei nicht gefunden: {path}")
    mesh = trimesh.load(str(path), force="mesh", process=True)
    if not isinstance(mesh, trimesh.Trimesh) or mesh.is_empty:
        raise ValueError("Die Datei enthält kein auswertbares Dreiecksmesh.")
    if not np.isfinite(mesh.vertices).all():
        raise ValueError("Das Mesh enthält ungültige Koordinaten (NaN/Inf).")
    if not mesh.is_watertight:
        print("WARNUNG: Mesh ist nicht wasserdicht; Schnitte können unvollständig sein.")
    return mesh


def mesh_diagnostics(mesh: trimesh.Trimesh) -> dict:
    """Return non-destructive STL topology diagnostics."""
    edge_counts = np.bincount(mesh.edges_unique_inverse, minlength=len(mesh.edges_unique))
    components = mesh.split(only_watertight=False)
    return {
        "watertight": bool(mesh.is_watertight),
        "winding_consistent": bool(mesh.is_winding_consistent),
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "components": int(len(components)),
        "boundary_edges": int(np.count_nonzero(edge_counts == 1)),
        "nonmanifold_edges": int(np.count_nonzero(edge_counts > 2)),
        "degenerate_faces": int(np.count_nonzero(mesh.area_faces <= _EPS)),
        "bounds": np.asarray(mesh.bounds, dtype=float).tolist(),
    }

def path_extrusion_metrics(points: np.ndarray, line_width: float, layer_height: float,
                           filament_diameter: float = 1.75) -> dict:
    """Estimate path length, bead volume and filament length (not machine G-code)."""
    points = np.asarray(points, dtype=float)
    if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all():
        raise ValueError("Pfad muss mindestens zwei endliche XYZ-Punkte enthalten.")
    if not np.isfinite([line_width, layer_height, filament_diameter]).all() or min(line_width, layer_height, filament_diameter) <= 0:
        raise ValueError("Linienbreite, Schichthoehe und Filamentdurchmesser muessen positiv sein.")
    segment_lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    path_length = float(segment_lengths.sum())
    bead_area = float(line_width * layer_height)
    volume = path_length * bead_area
    filament_area = np.pi * (filament_diameter / 2.0) ** 2
    return {"path_length_mm": path_length, "bead_cross_section_mm2": bead_area,
            "extrusion_volume_mm3": volume, "filament_length_mm": volume / filament_area,
            "segments": int(len(segment_lengths))}

def _nearest_path_spacing(path_a: np.ndarray, path_b: np.ndarray) -> np.ndarray:
    """Measure XY separation at matching heights, not between different Z turns."""
    a = np.asarray(path_a, dtype=float)
    b = np.asarray(path_b, dtype=float)
    z0 = max(float(a[0, 2]), float(b[0, 2]))
    z1 = min(float(a[-1, 2]), float(b[-1, 2]))
    if z1 <= z0:
        return np.asarray([], dtype=float)
    count = max(2, min(len(a), len(b), 20000))
    z = np.linspace(z0, z1, count)
    ax = np.interp(z, a[:, 2], a[:, 0]); ay = np.interp(z, a[:, 2], a[:, 1])
    bx = np.interp(z, b[:, 2], b[:, 0]); by = np.interp(z, b[:, 2], b[:, 1])
    return np.hypot(ax - bx, ay - by)

def plan_path_transitions(candidates: list[tuple[int, np.ndarray]]) -> list[dict]:
    """Greedy fixed-direction ordering; reports travel only, does not reverse tracks."""
    remaining = list(candidates)
    if not remaining:
        return []
    ordered = [remaining.pop(0)]
    while remaining:
        end = ordered[-1][1][-1, :2]
        index = min(range(len(remaining)), key=lambda i: float(np.linalg.norm(remaining[i][1][0, :2] - end)))
        ordered.append(remaining.pop(index))
    result = []
    for (a_no, a), (b_no, b) in zip(ordered, ordered[1:]):
        result.append({"from_path": int(a_no), "to_path": int(b_no),
                       "travel_distance_mm": float(np.linalg.norm(a[-1, :2] - b[0, :2]))})
    return result

def analyze_candidate_set(candidates: list[tuple[int, np.ndarray]], line_width: float,
                          layer_height: float, filament_diameter: float = 1.75,
                          spacing_tolerance: float = 0.20) -> dict:
    """Analyse candidate path spacing at matching Z values.

    The target spacing is the configured line width. The tolerance bands are
    geometric indicators only: path pairs may belong to unrelated contours,
    holes or disconnected mesh components and are not automatically adjacent
    printable walls.
    """
    if not np.isfinite(line_width) or line_width <= 0:
        raise ValueError("Linienbreite muss eine positive Zahl sein.")
    if not np.isfinite(spacing_tolerance) or not 0 <= spacing_tolerance < 1:
        raise ValueError("Abstandstoleranz muss zwischen 0 und kleiner 1 liegen.")
    metrics = {no: path_extrusion_metrics(points, line_width, layer_height, filament_diameter)
               for no, points in candidates}
    spacings = []
    lower = line_width * (1.0 - spacing_tolerance)
    upper = line_width * (1.0 + spacing_tolerance)
    for i, (no_a, a) in enumerate(candidates):
        for no_b, b in candidates[i + 1:]:
            distances = _nearest_path_spacing(a, b)
            if not len(distances):
                spacings.append({"path_a": int(no_a), "path_b": int(no_b),
                                 "samples": 0, "minimum_mm": None, "p05_mm": None,
                                 "median_mm": None, "p95_mm": None, "maximum_mm": None,
                                 "below_target_percent": None, "within_target_percent": None,
                                 "above_target_percent": None,
                                 "assessment": "kein gemeinsamer Z-Bereich"})
                continue
            below = distances < lower
            above = distances > upper
            within = ~(below | above)
            below_pct = float(np.mean(below) * 100.0)
            within_pct = float(np.mean(within) * 100.0)
            above_pct = float(np.mean(above) * 100.0)
            if below_pct > 0 and above_pct > 0:
                assessment = "Abstand schwankt: unter/über Toleranzband"
            elif below_pct > 0:
                assessment = "teilweise enger als Sollabstand"
            elif above_pct > 0:
                assessment = "teilweise weiter als Sollabstand"
            else:
                assessment = "im Toleranzband"
            spacings.append({
                "path_a": int(no_a), "path_b": int(no_b), "samples": int(len(distances)),
                "minimum_mm": float(np.min(distances)),
                "p05_mm": float(np.percentile(distances, 5)),
                "median_mm": float(np.median(distances)),
                "p95_mm": float(np.percentile(distances, 95)),
                "maximum_mm": float(np.max(distances)),
                "target_mm": float(line_width),
                "lower_limit_mm": float(lower), "upper_limit_mm": float(upper),
                "below_target_percent": below_pct,
                "within_target_percent": within_pct,
                "above_target_percent": above_pct,
                "assessment": assessment,
            })
    return {"paths": metrics, "wall_spacings": spacings,
            "spacing_tolerance": float(spacing_tolerance),
            "transitions": plan_path_transitions(candidates)}


def section_rings(mesh: trimesh.Trimesh, z: float) -> list[np.ndarray]:
    section = mesh.section(plane_origin=[0.0, 0.0, float(z)], plane_normal=[0.0, 0.0, 1.0])
    if section is None:
        return []
    rings = []
    for points in section.discrete:
        points = np.asarray(points, dtype=float)
        if len(points) < 4:
            continue
        xy = points[:, :2]
        if np.linalg.norm(xy[0] - xy[-1]) > 1e-5:
            continue
        poly = Polygon(xy)
        if poly.is_valid and poly.area > _EPS:
            rings.append(np.asarray(poly.exterior.coords))
    return rings


def _polygon_parts(geom) -> list[Polygon]:
    if isinstance(geom, Polygon):
        return [geom] if not geom.is_empty and geom.area > _EPS else []
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for part in geom.geoms:
            out.extend(_polygon_parts(part))
        return out
    return []


def material_polygons(rings: Iterable[np.ndarray]) -> list[Polygon]:
    """Ordnet Schnitt-Ringe über Verschachtelungstiefe zu (Reihenfolge-unabhängig)."""
    candidates = []
    for ring in rings:
        p = Polygon(ring)
        if not p.is_valid:
            p = p.buffer(0)
        candidates.extend(_polygon_parts(p))
    # Doppelte/nahezu gleiche Ringe entfernen.
    unique: list[Polygon] = []
    for p in sorted(candidates, key=lambda x: x.area, reverse=True):
        if not any(p.symmetric_difference(q).area <= max(_EPS, p.area * 1e-9) for q in unique):
            unique.append(p)
    if not unique:
        return []

    parents: list[int | None] = [None] * len(unique)
    depths = [0] * len(unique)
    for i, child in enumerate(unique):
        possible = [(parent.area, j) for j, parent in enumerate(unique)
                    if j != i and parent.area > child.area and parent.contains(child.representative_point())]
        if possible:
            parents[i] = min(possible)[1]
    for i in range(len(unique)):
        seen = set(); parent = parents[i]
        while parent is not None and parent not in seen:
            seen.add(parent); depths[i] += 1; parent = parents[parent]

    result = []
    for i, shell in enumerate(unique):
        if depths[i] % 2:
            continue
        holes = [np.asarray(unique[j].exterior.coords) for j in range(len(unique))
                 if parents[j] == i and depths[j] == depths[i] + 1]
        poly = Polygon(shell.exterior.coords, holes)
        result.extend(_polygon_parts(poly if poly.is_valid else poly.buffer(0)))
    return result


def offset_contours(polygons: list[Polygon], line_width: float, wall_count: int):
    """Erzeugt Material-Inset-Flächen; Innen- und Außenringe bleiben erhalten."""
    if not np.isfinite(line_width) or line_width <= 0:
        raise ValueError("Linienbreite muss eine positive Zahl sein.")
    if wall_count < 1 or wall_count > 10:
        raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
    result: list[tuple[int, Polygon]] = []
    for wall_no in range(1, wall_count + 1):
        distance = line_width * (wall_no - 0.5)
        for polygon in polygons:
            inset = polygon.buffer(-distance, join_style="round", quad_segs=8)
            result.extend((wall_no, p) for p in _polygon_parts(inset))
    return result


def _draw_ring(ax, coords, **kwargs):
    xy = np.asarray(coords)
    ax.plot(xy[:, 0], xy[:, 1], **kwargs)


def draw_geometry(ax, polygons, offsets, z, line_width):
    for idx, polygon in enumerate(polygons):
        _draw_ring(ax, polygon.exterior.coords, linewidth=1.6,
                   label="Materialkontur" if idx == 0 else None)
        for interior in polygon.interiors:
            _draw_ring(ax, interior.coords, linewidth=1.3, linestyle="--")
    labels = set()
    for wall_no, polygon in offsets:
        label = f"Wand-Offset {wall_no}" if wall_no not in labels else None
        labels.add(wall_no)
        _draw_ring(ax, polygon.exterior.coords, linewidth=1.0, label=label)
        for interior in polygon.interiors:
            _draw_ring(ax, interior.coords, linewidth=1.0, linestyle=":")
    ax.set_title(f"z = {z:.2f} mm | {line_width:.2f} mm Linienbreite")
    ax.set_xlabel("X [mm]"); ax.set_ylabel("Y [mm]")
    ax.set_aspect("equal", adjustable="box"); ax.grid(True, alpha=.25)



def _resample_closed_ring(coords: np.ndarray, count: int = 96) -> np.ndarray:
    """Resample a closed contour at equal arc-length intervals."""
    from shapely.geometry import LineString
    line = LineString(coords)
    if line.length <= _EPS:
        raise ValueError("Leere oder degenerierte Kontur beim Resampling.")
    distances = np.linspace(0.0, line.length, count, endpoint=False)
    return np.asarray([[line.interpolate(float(d)).x, line.interpolate(float(d)).y]
                       for d in distances], dtype=float)


def _align_ring(reference: np.ndarray, candidate: np.ndarray) -> np.ndarray:
    """Align cyclic start and orientation to minimize slice-to-slice motion.

    Both traversal directions are tested. This avoids artificial large jumps
    when a mesh slicer reverses the winding order of a contour between slices.
    The contour itself is not geometrically smoothed or displaced.
    """
    reference = np.asarray(reference, dtype=float)
    candidate = np.asarray(candidate, dtype=float)
    if reference.shape != candidate.shape or reference.ndim != 2 or reference.shape[1] != 2:
        raise ValueError("Konturen müssen gleich viele 2D-Stützpunkte besitzen.")
    ref = reference - reference.mean(axis=0)
    best = None
    best_cost = float("inf")
    for oriented in (candidate, candidate[::-1]):
        can = oriented - oriented.mean(axis=0)
        for shift in range(len(can)):
            rolled = np.roll(can, -shift, axis=0)
            cost = float(np.mean(np.sum((ref - rolled) ** 2, axis=1)))
            if cost < best_cost:
                best_cost = cost
                best = np.roll(oriented, -shift, axis=0)
    return np.asarray(best, dtype=float)


def validate_bottom_thickness(bottom_thickness: float, line_width: float) -> float:
    """Validate the selectable base thickness: 0 .. 2 wall widths."""
    if not np.isfinite(line_width) or line_width <= 0:
        raise ValueError("Linienbreite muss eine positive Zahl sein.")
    if not np.isfinite(bottom_thickness):
        raise ValueError("Bodendicke muss eine endliche Zahl sein.")
    maximum = 2.0 * float(line_width)
    if bottom_thickness < 0 or bottom_thickness > maximum + _EPS:
        raise ValueError(f"Bodendicke muss zwischen 0 und {maximum:.3f} mm liegen (maximal 2x Bahnbreite).")
    return min(float(bottom_thickness), maximum)


def _slice_contour_records(mesh: trimesh.Trimesh, z: float, line_width: float, wall_count: int) -> list[dict]:
    """Return deterministic contour records with wall number and ring role."""
    polygons = material_polygons(section_rings(mesh, z))
    offsets = offset_contours(polygons, line_width, wall_count)
    records = []
    for wall_no, poly in offsets:
        exterior = np.asarray(poly.exterior.coords, dtype=float)
        records.append({"wall_no": wall_no, "ring_type": "aussen",
                        "ring": exterior, "centroid": np.asarray(poly.centroid.coords[0]),
                        "area": float(poly.area)})
        for hole in poly.interiors:
            ring = np.asarray(hole.coords, dtype=float)
            hole_poly = Polygon(ring)
            records.append({"wall_no": wall_no, "ring_type": "innen",
                            "ring": ring, "centroid": np.asarray(hole_poly.centroid.coords[0]),
                            "area": float(hole_poly.area)})
    records.sort(key=lambda r: (r["wall_no"], r["ring_type"],
                                float(r["centroid"][0]), float(r["centroid"][1]), -r["area"]))
    return records


def _contour_signature(records: list[dict]) -> tuple:
    counts = {}
    for record in records:
        key = (int(record["wall_no"]), record["ring_type"])
        counts[key] = counts.get(key, 0) + 1
    return tuple(sorted((wall, role, count) for (wall, role), count in counts.items()))


def _match_contour_records(previous: list[dict], current: list[dict]) -> tuple[list[dict], float]:
    """Match same-wall/same-role contours between adjacent slices.

    Assignment cost combines centroid displacement (scaled by contour size)
    and relative area change. It is an identity heuristic, not a proof that
    two contours belong to the same physical shell in a defective STL.
    """
    from scipy.optimize import linear_sum_assignment

    matched = [None] * len(current)
    max_cost = 0.0
    groups = sorted({(r["wall_no"], r["ring_type"]) for r in current})
    for group in groups:
        old_idx = [i for i, r in enumerate(previous)
                   if (r["wall_no"], r["ring_type"]) == group]
        new_idx = [i for i, r in enumerate(current)
                   if (r["wall_no"], r["ring_type"]) == group]
        if len(old_idx) != len(new_idx):
            raise ValueError("Kontur-Topologie hat sich innerhalb eines stabilen Abschnitts geändert.")
        cost = np.zeros((len(old_idx), len(new_idx)), dtype=float)
        for oi, old_i in enumerate(old_idx):
            old = previous[old_i]
            for ni, new_i in enumerate(new_idx):
                new = current[new_i]
                scale = max(1.0, np.sqrt(max(old["area"], new["area"], _EPS)))
                displacement = float(np.linalg.norm(old["centroid"] - new["centroid"])) / scale
                area_change = abs(float(np.log(max(new["area"], _EPS) / max(old["area"], _EPS))))
                cost[oi, ni] = displacement + 0.5 * area_change
        rows, cols = linear_sum_assignment(cost)
        for row, col in zip(rows, cols):
            new_i = new_idx[int(col)]
            old = previous[old_idx[int(row)]]
            current[new_i]["track_id"] = old["track_id"]
            current[new_i]["assignment_cost"] = float(cost[row, col])
            max_cost = max(max_cost, float(cost[row, col]))
    current.sort(key=lambda r: r["track_id"])
    return current, max_cost


def spiral_candidates(mesh: trimesh.Trimesh, line_width: float, wall_count: int,
                      z_step: float = 0.2, samples: int = 256,
                      bottom_thickness: float = 0.0, return_metadata: bool = False):
    """Build continuous-Z spiral candidates and optionally return contour identity.

    Track correspondence is performed between adjacent slices using wall number,
    ring role, centroid displacement and area change. This improves contour
    continuity when component ordering changes, but remains a heuristic.
    """
    if not np.isfinite(z_step) or z_step <= 0:
        raise ValueError("z_step muss positiv sein.")
    if not 1 <= int(wall_count) <= 10:
        raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
    if not isinstance(samples, int) or samples < 16:
        raise ValueError("samples muss eine ganze Zahl >= 16 sein.")
    bottom_thickness = validate_bottom_thickness(bottom_thickness, line_width)
    z_min = float(mesh.bounds[0, 2])
    z_max = float(mesh.bounds[1, 2])
    start = z_min + bottom_thickness + z_step
    stop = z_max - z_step
    if stop <= start:
        raise ValueError("Modell ist für die gewählte Spiralsteigung zu niedrig.")
    z_values = np.arange(start, stop + z_step * 0.25, z_step)
    slice_data = []
    for z in z_values:
        records = _slice_contour_records(mesh, float(z), line_width, wall_count)
        slice_data.append((float(z), _contour_signature(records), records))

    runs = []
    run_start = 0
    for idx in range(1, len(slice_data) + 1):
        if idx == len(slice_data) or slice_data[idx][1] != slice_data[run_start][1]:
            runs.append((idx - run_start, run_start, idx))
            run_start = idx
    if not runs:
        raise ValueError("Keine stabilen Schnittkonturen gefunden.")

    # Fail closed: the former implementation silently selected only the longest
    # topology-stable run. That can produce a plausible-looking but incomplete
    # G-code file. Until topology changes can be joined with a validated
    # transition strategy, require one non-empty contour signature over the
    # complete requested spiral interval.
    if len(runs) != 1 or runs[0][1] != 0 or runs[0][2] != len(slice_data) or not runs[0][0]:
        descriptions = []
        for run_length, first, last in runs:
            z_first = slice_data[first][0]
            z_last = slice_data[last - 1][0]
            signature = slice_data[first][1]
            state = "keine geschlossene Kontur" if not signature else f"Kontur-Signatur {signature}"
            descriptions.append(f"{z_first:.3f}..{z_last:.3f} mm ({run_length} Schnitte, {state})")
        if len(descriptions) > 10:
            shown = descriptions[:7] + [f"... {len(descriptions) - 10} weitere Abschnitte ausgelassen ..."] + descriptions[-3:]
        else:
            shown = descriptions
        details = "; ".join(shown)
        raise ValueError(
            "Vollständige Spiralverarbeitung abgebrochen: Die STL besitzt im "
            f"angeforderten Z-Bereich {len(runs)} unterschiedliche/stabile Abschnitte: {details}. "
            "Die bisherige Methode könnte nur einen Teil des Modells drucken. "
            "Es wird deshalb kein Spiralpfad und kein G-Code freigegeben. "
            "Erforderlich ist eine geprüfte Übergangsstrategie für Kontur-Topologieänderungen."
        )
    run_length, run_start, run_end = runs[0]
    if run_length < 3:
        raise ValueError("Keine ausreichend lange stabile Konturstrecke für Spiralpfade gefunden.")
    selected = slice_data[run_start:run_end]

    first_records = selected[0][2]
    for track_id, record in enumerate(first_records, start=1):
        record["track_id"] = track_id
        record["assignment_cost"] = 0.0
    aligned_records = [first_records]
    max_assignment_cost = {r["track_id"]: 0.0 for r in first_records}
    for _, _, records in selected[1:]:
        previous = aligned_records[-1]
        records, _ = _match_contour_records(previous, records)
        for record in records:
            track_id = record["track_id"]
            max_assignment_cost[track_id] = max(max_assignment_cost.get(track_id, 0.0),
                                                  record.get("assignment_cost", 0.0))
        aligned_records.append(records)

    z_selected = np.asarray([item[0] for item in selected], dtype=float)
    tracks: list[list[np.ndarray]] = [[] for _ in first_records]
    metadata = []
    for track_idx, initial in enumerate(first_records):
        track_id = initial["track_id"]
        centroids = []
        areas = []
        for records in aligned_records:
            record = records[track_idx]
            sampled = _resample_closed_ring(record["ring"], samples)
            if tracks[track_idx]:
                sampled = _align_ring(tracks[track_idx][-1], sampled)
            tracks[track_idx].append(sampled)
            centroids.append(record["centroid"])
            areas.append(record["area"])
        centroid_motion = [float(np.linalg.norm(b - a)) for a, b in zip(centroids, centroids[1:])]
        area_min, area_max = float(min(areas)), float(max(areas))
        metadata.append({
            "track_id": int(track_id), "wall_no": int(initial["wall_no"]),
            "ring_type": initial["ring_type"], "slice_count": len(selected),
            "centroid_start": np.asarray(centroids[0]).tolist(),
            "centroid_end": np.asarray(centroids[-1]).tolist(),
            "max_centroid_step_mm": max(centroid_motion, default=0.0),
            "area_min_mm2": area_min, "area_max_mm2": area_max,
            "area_variation_percent": (100.0 * (area_max - area_min) / area_min
                                        if area_min > _EPS else None),
            "max_assignment_cost": float(max_assignment_cost.get(track_id, 0.0)),
        })

    candidates = []
    for idx, slices in enumerate(tracks):
        if len(slices) < 2:
            continue
        points = []
        for level in range(len(slices) - 1):
            lower = slices[level]
            upper = slices[level + 1]
            for sample in range(samples):
                t = sample / float(samples)
                xy = (1.0 - t) * lower[sample] + t * upper[sample]
                z = z_selected[level] + t * (z_selected[level + 1] - z_selected[level])
                points.append([xy[0], xy[1], z])
        points.append([slices[-1][0, 0], slices[-1][0, 1], z_selected[-1]])
        candidates.append((idx + 1, np.asarray(points, dtype=float)))
    if return_metadata:
        return z_selected, candidates, metadata
    return z_selected, candidates



def layer_wall_candidates(mesh: trimesh.Trimesh, line_width: float, wall_count: int,
                          layer_height: float, first_layer_height: float | None = None):
    """Generate conventional planar wall contours for every model layer.

    This is deliberately separate from ``spiral_candidates``: it does not
    pretend that topology changes can be joined into one continuous helix.
    Each returned path is a closed XY contour at one layer Z. The function
    supplies geometry only; path ordering, extrusion and machine validation
    remain separate steps.
    """
    if not np.isfinite(layer_height) or layer_height <= 0:
        raise ValueError("Schichthoehe muss positiv sein.")
    if first_layer_height is None:
        first_layer_height = layer_height
    if not np.isfinite(first_layer_height) or first_layer_height <= 0:
        raise ValueError("Erste Schichthoehe muss positiv sein.")
    if first_layer_height > layer_height + _EPS:
        raise ValueError("Erste Schichthoehe darf nicht groesser als die regulaere Schichthoehe sein.")
    if not 1 <= int(wall_count) <= 10:
        raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
    if not np.isfinite(line_width) or line_width <= 0:
        raise ValueError("Linienbreite muss positiv sein.")

    z_min = float(mesh.bounds[0, 2])
    z_max = float(mesh.bounds[1, 2])
    if z_max - z_min < first_layer_height:
        raise ValueError("Modell ist niedriger als die erste Schichthoehe.")

    levels = []
    candidates = []
    metadata = []
    z = z_min + first_layer_height / 2.0
    layer_index = 0
    path_no = 1
    while z < z_max - _EPS:
        section = mesh.section(plane_origin=np.array([0.0, 0.0, float(z)]),
                               plane_normal=np.array([0.0, 0.0, 1.0]))
        if section is None:
            raise ValueError(f"Keine Schnittgeometrie in Schicht {layer_index + 1} bei Z={z:.3f} mm.")
        for component_no, points in enumerate(section.discrete, start=1):
            points = np.asarray(points, dtype=float)
            if len(points) < 4 or np.linalg.norm(points[0, :2] - points[-1, :2]) > 1e-5:
                raise ValueError(f"Offene Schnittkontur in Schicht {layer_index + 1}, Teilkontur {component_no}, Z={z:.3f} mm. Mesh muss repariert werden.")
        polygons = material_polygons(section_rings(mesh, z))
        if not polygons:
            raise ValueError(f"Keine geschlossene Materialfläche in Schicht {layer_index + 1} bei Z={z:.3f} mm.")
        offsets = offset_contours(polygons, line_width, wall_count)
        for wall_no, poly in offsets:
            rings = [("aussen", np.asarray(poly.exterior.coords, dtype=float))]
            rings.extend(("innen", np.asarray(ring.coords, dtype=float))
                         for ring in poly.interiors)
            for ring_type, ring in rings:
                if len(ring) < 4 or np.linalg.norm(ring[0] - ring[-1]) > 1e-5:
                    continue
                points = np.column_stack((ring, np.full(len(ring), z, dtype=float)))
                if not np.isfinite(points).all() or np.linalg.norm(np.diff(points, axis=0), axis=1).sum() <= _EPS:
                    continue
                candidates.append((path_no, points))
                metadata.append({"path_no": path_no, "layer_index": layer_index,
                                 "z_mm": float(z), "wall_no": int(wall_no),
                                 "ring_type": ring_type, "closed": True,
                                 "length_mm": float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())})
                path_no += 1
        levels.append(float(z))
        layer_index += 1
        z = z_min + first_layer_height + layer_height / 2.0 + (layer_index - 1) * layer_height
    if not candidates:
        raise ValueError("Keine druckbaren Wandkonturen in den berechneten Schichten gefunden.")
    return np.asarray(levels, dtype=float), candidates, metadata



def brim_candidates(mesh: trimesh.Trimesh, line_width: float, first_layer_height: float,
                    outside_lines: int = 0, inside_lines: int = 0,
                    spacing: float | None = None):
    """Create selectable first-layer brim loops on both sides of the contour.

    Outside loops are offset away from the material boundary; inside loops are
    offset into the material. Distances are measured from the nominal contour
    and include half a line width for the bead centreline.
    """
    from shapely.geometry import Polygon, MultiPolygon, GeometryCollection
    if not np.isfinite([line_width, first_layer_height]).all() or line_width <= 0 or first_layer_height <= 0:
        raise ValueError("Linienbreite und erste Schichthoehe muessen positiv sein.")
    if not 0 <= int(outside_lines) <= 50 or not 0 <= int(inside_lines) <= 50:
        raise ValueError("Brim-Linienanzahl muss zwischen 0 und 50 liegen.")
    if spacing is None:
        spacing = line_width
    if not np.isfinite(spacing) or spacing < line_width * 0.5:
        raise ValueError("Brim-Abstand muss mindestens 0,5x Linienbreite betragen.")
    if outside_lines == 0 and inside_lines == 0:
        return [], []
    z = float(mesh.bounds[0, 2] + first_layer_height / 2.0)
    section = mesh.section(plane_origin=np.array([0.0, 0.0, z]),
                           plane_normal=np.array([0.0, 0.0, 1.0]))
    if section is None:
        raise ValueError("Brim kann nicht erzeugt werden: keine geschlossene erste Schicht.")
    for component_no, points in enumerate(section.discrete, start=1):
        points = np.asarray(points, dtype=float)
        if len(points) < 4 or np.linalg.norm(points[0, :2] - points[-1, :2]) > 1e-5:
            raise ValueError(f"Brim abgebrochen: offene Kontur {component_no} in der ersten Schicht.")
    polygons = material_polygons(section_rings(mesh, z))
    if not polygons:
        raise ValueError("Brim abgebrochen: erste Schicht enthält keine geschlossene Materialfläche.")
    paths = []
    metadata = []
    path_no = 1
    for side, count, sign in (("aussen", int(outside_lines), 1.0),
                              ("innen", int(inside_lines), -1.0)):
        for index in range(count):
            distance = line_width * 0.5 + index * spacing
            for polygon in polygons:
                shifted = polygon.buffer(sign * distance, join_style="round", quad_segs=8)
                if shifted.is_empty:
                    continue
                geoms = [shifted] if isinstance(shifted, Polygon) else list(getattr(shifted, "geoms", []))
                for geom in geoms:
                    if not isinstance(geom, Polygon) or geom.is_empty:
                        continue
                    rings = [np.asarray(geom.exterior.coords, dtype=float)]
                    rings.extend(np.asarray(r.coords, dtype=float) for r in geom.interiors)
                    for ring in rings:
                        if len(ring) < 4 or np.linalg.norm(ring[0] - ring[-1]) > 1e-5:
                            continue
                        points = np.column_stack((ring, np.full(len(ring), z, dtype=float)))
                        length = float(np.linalg.norm(np.diff(points, axis=0), axis=1).sum())
                        if length <= _EPS:
                            continue
                        paths.append((path_no, points))
                        metadata.append({"path_no": path_no, "kind": f"brim_{side}",
                                         "side": side, "line_index": index + 1,
                                         "z_mm": z, "offset_mm": sign * distance,
                                         "length_mm": length, "closed": True})
                        path_no += 1
    return paths, metadata


def _line_parts(geometry) -> list:
    """Return non-degenerate LineString parts from a Shapely intersection."""
    from shapely.geometry import LineString, MultiLineString, GeometryCollection
    if isinstance(geometry, LineString):
        return [geometry] if geometry.length > _EPS else []
    if isinstance(geometry, (MultiLineString, GeometryCollection)):
        parts = []
        for item in geometry.geoms:
            parts.extend(_line_parts(item))
        return parts
    return []


def bottom_fill_candidates(mesh: trimesh.Trimesh, line_width: float, layer_height: float,
                           bottom_thickness: float, spacing: float | None = None) -> tuple[list[float], list[tuple[int, np.ndarray]]]:
    """Create clipped, alternating 0/90-degree raster fill paths for the base.

    Each returned path is one printable XY segment at a single Z level. This is
    geometric toolpath data only: no extrusion commands, travel moves, or G-code.
    """
    bottom_thickness = validate_bottom_thickness(bottom_thickness, line_width)
    if not np.isfinite(layer_height) or layer_height <= 0:
        raise ValueError("Schichthoehe muss positiv sein.")
    if spacing is None:
        spacing = line_width * 0.90
    if not np.isfinite(spacing) or spacing <= 0:
        raise ValueError("Boden-Fuellabstand muss positiv sein.")
    if bottom_thickness <= _EPS:
        return [], []

    from shapely.geometry import LineString
    from shapely import affinity

    z_min = float(mesh.bounds[0, 2])
    z_max = float(mesh.bounds[1, 2])
    effective_height = min(float(layer_height), bottom_thickness)
    layer_count = int(np.ceil(bottom_thickness / effective_height - 1e-10))
    z_levels: list[float] = []
    paths: list[tuple[int, np.ndarray]] = []
    path_no = 1

    for layer_index in range(layer_count):
        layer_bottom = layer_index * layer_height
        actual_layer_height = min(layer_height, bottom_thickness - layer_bottom)
        if actual_layer_height <= _EPS:
            continue
        z = z_min + layer_bottom + actual_layer_height / 2.0
        if not (z_min < z < z_max):
            continue
        polygons = material_polygons(section_rings(mesh, z))
        if not polygons:
            continue
        z_levels.append(float(z))
        angle = 0.0 if layer_index % 2 == 0 else 90.0

        for polygon in polygons:
            center = polygon.centroid
            rotated = affinity.rotate(polygon, -angle, origin=(center.x, center.y)) if angle else polygon
            minx, miny, maxx, maxy = rotated.bounds
            scan_y = np.arange(miny + spacing / 2.0, maxy + spacing * 0.25, spacing)
            if len(scan_y) == 0:
                scan_y = np.asarray([(miny + maxy) / 2.0])
            for row_index, y in enumerate(scan_y):
                scan = LineString([(minx - spacing, float(y)), (maxx + spacing, float(y))])
                segments = sorted(_line_parts(rotated.intersection(scan)),
                                  key=lambda line: line.bounds[0])
                if row_index % 2:
                    segments.reverse()
                for segment in segments:
                    coords = np.asarray(segment.coords, dtype=float)
                    if len(coords) < 2:
                        continue
                    if row_index % 2:
                        coords = coords[::-1]
                    if angle:
                        coords = np.asarray(affinity.rotate(
                            segment if not (row_index % 2) else LineString(coords),
                            angle, origin=(center.x, center.y)).coords, dtype=float)
                    points = np.column_stack((coords, np.full(len(coords), z, dtype=float)))
                    paths.append((path_no, points))
                    path_no += 1

    return z_levels, paths


def infill_candidates(mesh: trimesh.Trimesh, z_levels, line_width: float, wall_count: int,
                      density_percent: float = 15.0, spacing: float | None = None,
                      top_layers: int = 4, solid_spacing: float | None = None,
                      bottom_thickness: float = 0.0):
    """Generate sparse interior infill and solid top-skin raster paths.

    Infill is clipped to the area inside the wall shell. The last ``top_layers``
    model layers receive 100% raster skin instead of sparse infill. Raster angle
    alternates by layer. Bottom solid fill remains handled separately.
    """
    from shapely.geometry import LineString
    from shapely import affinity
    numeric = np.asarray([line_width, density_percent, bottom_thickness], dtype=float)
    if not np.isfinite(numeric).all() or line_width <= 0 or not 0 <= density_percent <= 100 or bottom_thickness < 0:
        raise ValueError("Ungültige Innenfüllparameter: Linienbreite > 0, Dichte 0..100 %, Bodendicke >= 0.")
    if not 1 <= int(wall_count) <= 10:
        raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
    if not 0 <= int(top_layers) <= 100:
        raise ValueError("Deckhaut-Schichtanzahl muss zwischen 0 und 100 liegen.")
    if spacing is None:
        spacing = line_width / max(density_percent / 100.0, 0.01) if density_percent > 0 else line_width * 100.0
    if solid_spacing is None:
        solid_spacing = line_width * 0.90
    if not np.isfinite([spacing, solid_spacing]).all() or spacing < line_width * 0.5 or solid_spacing < line_width * 0.5:
        raise ValueError("Füllabstände müssen mindestens 0,5x Linienbreite betragen.")
    levels = [float(z) for z in z_levels]
    if not levels:
        return [], [], {"infill_layers": 0, "top_skin_layers": 0}
    top_start = max(0, len(levels) - int(top_layers)) if top_layers else len(levels)
    z_min = float(mesh.bounds[0, 2])
    paths = []
    infill_count = skin_count = path_no = 0
    inset_distance = wall_count * line_width + line_width * 0.5
    for layer_index, z in enumerate(levels):
        is_skin = layer_index >= top_start
        if z <= z_min + bottom_thickness + 1e-6:
            continue
        if density_percent <= 0 and not is_skin:
            continue
        polygons = material_polygons(section_rings(mesh, z))
        if not polygons:
            raise ValueError(f"Innenfüllung: keine geschlossene Materialfläche bei Z={z:.3f} mm.")
        angle = 0.0 if layer_index % 2 == 0 else 90.0
        pitch = solid_spacing if is_skin else spacing
        for polygon in polygons:
            core = polygon.buffer(-inset_distance, join_style="round", quad_segs=8)
            for region in _polygon_parts(core):
                center = region.centroid
                rotated = affinity.rotate(region, -angle, origin=(center.x, center.y)) if angle else region
                minx, miny, maxx, maxy = rotated.bounds
                scan_y = np.arange(miny + pitch / 2.0, maxy + pitch * 0.25, pitch)
                if len(scan_y) == 0:
                    scan_y = np.asarray([(miny + maxy) / 2.0])
                for row_index, y in enumerate(scan_y):
                    scan = LineString([(minx - pitch, float(y)), (maxx + pitch, float(y))])
                    segments = sorted(_line_parts(rotated.intersection(scan)), key=lambda line: line.bounds[0])
                    if row_index % 2:
                        segments.reverse()
                    for segment in segments:
                        coords = np.asarray(segment.coords, dtype=float)
                        if len(coords) < 2:
                            continue
                        if row_index % 2:
                            coords = coords[::-1]
                        if angle:
                            coords = np.asarray(affinity.rotate(LineString(coords), angle, origin=(center.x, center.y)).coords, dtype=float)
                        points = np.column_stack((coords, np.full(len(coords), z, dtype=float)))
                        paths.append((path_no, points, "deckhaut" if is_skin else "infill"))
                        path_no += 1
                        if is_skin: skin_count += 1
                        else: infill_count += 1
    return paths, {"infill_layers": max(0, top_start), "top_skin_layers": min(int(top_layers), len(levels)),
                   "infill_paths": infill_count, "top_skin_paths": skin_count,
                   "infill_density_percent": float(density_percent), "infill_spacing_mm": float(spacing),
                   "top_skin_spacing_mm": float(solid_spacing)}

def validate_spiral_candidates(candidates, z_step: float, max_xy_step: float = 2.0, samples_per_slice: int = 256):
    """Prueft numerische Gueltigkeit und lokale Spruenge der Vorschaupfade.

    Das ist eine Plausibilitaetspruefung, keine Kollisions- oder Druckfreigabe.
    """
    if not np.isfinite(z_step) or z_step <= 0:
        raise ValueError("z_step muss positiv sein.")
    results = []
    for path_no, points in candidates:
        points = np.asarray(points, dtype=float)
        issues = []
        if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2:
            issues.append("ungueltige Punktmatrix")
        elif not np.isfinite(points).all():
            issues.append("NaN/Inf-Koordinaten")
        else:
            dz = np.diff(points[:, 2])
            if np.any(dz < -1e-8):
                issues.append("Z-Verlauf ist nicht monoton")
            # Ein Konturumlauf wird durch die Resampling-Punkte beschrieben.
            # Spruenge zwischen zwei aufeinanderfolgenden Schnitten sind hier
            # besonders relevant und werden getrennt ausgewiesen.
            xy_steps = np.linalg.norm(np.diff(points[:, :2], axis=0), axis=1)
            large = np.flatnonzero(xy_steps > max_xy_step)
            if len(large):
                issues.append(f"{len(large)} XY-Sprung/Spruenge > {max_xy_step:.2f} mm")
            # The last sample of one contour slice and first sample of the next
            # must also be continuous; report these seam transitions explicitly.
            if samples_per_slice > 0 and len(points) > samples_per_slice:
                seam_indices = np.arange(samples_per_slice - 1, len(points) - 1, samples_per_slice)
                seam_steps = xy_steps[seam_indices]
                bad_seams = int(np.count_nonzero(seam_steps > max_xy_step))
                if bad_seams:
                    issues.append(f"{bad_seams} Schnittuebergang/-uebergaenge > {max_xy_step:.2f} mm")
            z_levels = np.unique(np.round(points[:, 2], 6))
            if len(z_levels) < 2:
                issues.append("weniger als zwei Z-Ebenen")
        results.append({"path_no": path_no, "ok": not issues, "issues": issues})
    return results


def preview_spirals(mesh, line_width, wall_count, z_step, output: Path,
                    bottom_thickness: float = 0.0, layer_height: float = 0.2,
                    filament_diameter: float = 1.75, bottom_fill_spacing: float | None = None,
                    flow_multiplier: float = 1.0, gcode_output: Path | None = None,
                    z_hop: float = 0.0, retract_length: float = 0.8,
                    gcode_origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
                    nozzle_diameter: float = 0.4, bed_temperature: float = 55.0,
                    nozzle_temperature: float = 205.0, fan_percent: int = 100):
    bottom_thickness = validate_bottom_thickness(bottom_thickness, line_width)
    z_values, candidates, contour_metadata = spiral_candidates(
        mesh, line_width, wall_count, z_step, bottom_thickness=bottom_thickness,
        return_metadata=True)
    validation = validate_spiral_candidates(candidates, z_step, samples_per_slice=256)
    analysis = analyze_candidate_set(candidates, line_width, layer_height, filament_diameter)
    bottom_z_levels, bottom_paths = bottom_fill_candidates(
        mesh, line_width, layer_height, bottom_thickness, bottom_fill_spacing)
    from .toolpath import plan_combined_toolpath
    toolpath_plan = plan_combined_toolpath(
        bottom_paths, candidates, line_width=line_width, layer_height=layer_height,
        filament_diameter=filament_diameter, flow_multiplier=flow_multiplier)
    from .clearance import analyze_path_clearance
    clearance = analyze_path_clearance(
        toolpath_plan["steps"], minimum_clearance_mm=max(0.05, line_width * 0.25),
        line_width_mm=line_width, nozzle_diameter_mm=nozzle_diameter)
    gcode_result = None
    if gcode_output is not None:
        from .gcode import export_marlin_gcode
        gcode_result = export_marlin_gcode(
            toolpath_plan, gcode_output, z_hop=z_hop, retract_length=retract_length,
            origin=gcode_origin, bed_temperature=bed_temperature,
            nozzle_temperature=nozzle_temperature, fan_percent=fan_percent)
    mesh_info = mesh_diagnostics(mesh)
    fig = plt.figure(figsize=(11, 8))
    ax = fig.add_subplot(111, projection="3d")
    report = [f"MultiSpiralSlicer {__VERSION__} – Spiralbahn-Kandidaten",
              f"Linienbreite={line_width:.3f} mm; Soll-Wände={wall_count}; z_step={z_step:.3f} mm",
              f"Bodendicke={bottom_thickness:.3f} mm (Bereich 0..{2*line_width:.3f} mm; 0=kein Boden)",
              f"Bodenfüllung: {len(bottom_z_levels)} Schichten, {len(bottom_paths)} einzelne Füllsegmente; "
              f"Füllabstand={bottom_fill_spacing if bottom_fill_spacing is not None else line_width*0.90:.3f} mm.",
              "Bodenbahnen sind aus den realen STL-Schnittflächen geclippt.",
              f"Schnitte={len(z_values)}; Spiral-Konturpfade={len(candidates)}",
              f"Mesh: wasserdicht={mesh_info['watertight']}; Komponenten={mesh_info['components']}; "
              f"offene Kanten={mesh_info['boundary_edges']}; nicht-manifold={mesh_info['nonmanifold_edges']}",
              f"Extrusionsmodell: Bahnbreite={line_width:.3f} mm; Schichthoehe={layer_height:.3f} mm; "
              f"Filament={filament_diameter:.2f} mm; Querschnittsnaeherung=Breite x Hoehe; Flow={flow_multiplier:.3f}",
              f"Geprüftes Z-Intervall={z_values[0]:.3f}..{z_values[-1]:.3f} mm (muss vollständig topologiestabil sein)",
              "Geometrische Vorschau; keine automatische Druck- oder Kollisionsfreigabe.",
              "Pfadpruefung: numerische Plausibilitaet, XY-Spruenge und Schnittuebergaenge; keine Druckfreigabe.",
              "Kontur-Alignment prueft beide Laufrichtungen und zyklische Startpunkte.",
              "Z wird innerhalb jedes Umlaufs kontinuierlich interpoliert (Helix-Vorschau).",
              "Werkzeugwegplanung: Bodenlagen aufsteigend, Segmente je Lage nach kürzester XY-Leerfahrt; danach Spiralpfade.",
              "Bodenlinien dürfen umgedreht werden; Spiralpfade behalten ihre Z- und Umlaufrichtung.",
              "Extrusionsmodell: E-Werte aus Bahnlänge x Bahnbreite x Schichthöhe / Filamentquerschnitt; Flow-Multiplikator einstellbar.",
              "E-Werte sind geometrische Sollwerte; Druckkalibrierung, Druckdynamik und Firmware-Einstellungen sind nicht berücksichtigt.",
              "Leerfahrten sind geometrisch ausgewiesen, aber noch ohne Retraktion, Z-Hop oder Maschinenlimits.",
              "Hinweis: Reihenfolge ist eine Heuristik; Druckreihenfolge/Kollisionen sind nicht freigegeben.",
              f"3D-Abstandsdiagnose (kontinuierliche Segmente): Schwelle={clearance['threshold_mm']:.3f} mm; "
              f"Mittellinien-Minimum={clearance['minimum_interpath_distance_mm'] if clearance['minimum_interpath_distance_mm'] is not None else 'n/a'}; "
              f"Bead-Oberflaechenabstand={clearance['minimum_bead_surface_gap_mm']}; "
              f"Duese-Bead-Abstand={clearance['minimum_nozzle_bead_gap_mm']}; "
              f"Segmentpaare unter Schwelle={clearance['pairs_below_threshold']}; "
              f"Status={'keine nahen Segmente' if clearance['ok'] else 'WARNUNG: nahe Segmente'}.",
              f"Kapsel-Naeherung: Bahnbreite={line_width:.3f} mm, Duesendurchmesser={nozzle_diameter:.3f} mm; "
              f"Bead-Ueberlappungen={clearance['bead_overlap_pairs']}, "
              f"Duese-Bead-Huellenschnitt={clearance['nozzle_envelope_intersections']}. Keine Kollisionsfreigabe.",
              "G-Code-Export ist optional; bei Aktivierung werden Homing, PLA-Heizung, Wartebefehle und Abschaltung eingefuegt.",
              f"Abstandsanalyse: Soll={line_width:.3f} mm, Toleranz +/-{analysis['spacing_tolerance']*100:.0f}%.",
              "Die Abstands-Paare sind nicht automatisch benachbarte Wände; getrennte Konturen/Komponenten können enthalten sein.",
              "Konturzuordnung: Wandnummer + Aussen/Innenring + minimale Zuordnungskosten aus Schwerpunkt und Flaeche.",
              "Die Zuordnung ist eine Heuristik und keine topologische Garantie."]
    validation_by_id = {item["path_no"]: item for item in validation}
    for path_no, points in candidates:
        m = analysis["paths"][path_no]
        report.append(f"Pfad {path_no} Material: Laenge={m['path_length_mm']:.2f} mm; "
                      f"Volumen={m['extrusion_volume_mm3']:.2f} mm3; "
                      f"Filament={m['filament_length_mm']:.2f} mm (Schaetzung)")
        ax.plot(points[:, 0], points[:, 1], points[:, 2], linewidth=0.7,
                label=f"Spiralpfad {path_no}")
        check = validation_by_id[path_no]
        status = "OK" if check["ok"] else "PRUEFEN: " + "; ".join(check["issues"])
        report.append(f"Pfad {path_no}: {len(points)} Stuetzpunkte, "
                      f"Z={points[0,2]:.3f}..{points[-1,2]:.3f} mm | {status}")
    bottom_total_length = 0.0
    bottom_total_volume = 0.0
    for bottom_index, (path_no, points) in enumerate(bottom_paths):
        metrics = path_extrusion_metrics(points, line_width, layer_height, filament_diameter)
        bottom_total_length += metrics["path_length_mm"]
        bottom_total_volume += metrics["extrusion_volume_mm3"]
        ax.plot(points[:, 0], points[:, 1], points[:, 2], linewidth=0.55,
                color="gray", alpha=0.55,
                label="Bodenfüllung" if bottom_index == 0 else None)
    if bottom_paths:
        report.append(
            f"Bodenfüllung gesamt: Pfadlänge={bottom_total_length:.2f} mm; "
            f"Volumen-Näherung={bottom_total_volume:.2f} mm3; "
            f"Filament-Näherung={bottom_total_volume / (np.pi*(filament_diameter/2)**2):.2f} mm.")
    for item in contour_metadata:
        report.append(
            f"Kontur-Track {item['track_id']}: Wand={item['wall_no']}, Typ={item['ring_type']}, "
            f"Schnitte={item['slice_count']}, Schwerpunkt-Schritt max={item['max_centroid_step_mm']:.3f} mm, "
            f"Flaechenvariation={item['area_variation_percent']:.1f}% , "
            f"Zuordnungskosten max={item['max_assignment_cost']:.3f}"
        )
        if item['max_assignment_cost'] > 1.5:
            report.append(f"WARNUNG Kontur-Track {item['track_id']}: Zuordnung unsicher (Kosten > 1.5).")
        if item['area_variation_percent'] is not None and item['area_variation_percent'] > 50.0:
            report.append(f"WARNUNG Kontur-Track {item['track_id']}: starke Flaechenvariation (>50%); moegliche Konturverformung oder instabile Zuordnung.")
        if item['area_min_mm2'] < 4.0 * line_width * line_width:
            report.append(f"WARNUNG Kontur-Track {item['track_id']}: sehr kleine Konturflaeche; Bahn auf Plausibilitaet pruefen.")
        if item['max_centroid_step_mm'] > 2.0 * line_width:
            report.append(f"WARNUNG Kontur-Track {item['track_id']}: Schwerpunkt bewegt sich pro Schnitt um mehr als 2x Bahnbreite.")
    for spacing in analysis["wall_spacings"]:
        if spacing["samples"] == 0:
            report.append(f"Pfadabstand {spacing['path_a']}/{spacing['path_b']}: kein gemeinsamer Z-Bereich")
            continue
        report.append(
            f"Pfadabstand {spacing['path_a']}/{spacing['path_b']}: "
            f"min={spacing['minimum_mm']:.3f}, P05={spacing['p05_mm']:.3f}, "
            f"Median={spacing['median_mm']:.3f}, P95={spacing['p95_mm']:.3f}, "
            f"max={spacing['maximum_mm']:.3f} mm; "
            f"unter Soll={spacing['below_target_percent']:.1f}%, "
            f"im Band={spacing['within_target_percent']:.1f}%, "
            f"ueber Soll={spacing['above_target_percent']:.1f}% | "
            f"{spacing['assessment']} (gleiche Z-Hoehe)"
        )
    report.append("")
    report.append(f"GEORDNETER WERKZEUGWEG: {toolpath_plan['path_count']} Bahnen; "
                  f"Extrusionsweg={toolpath_plan['extrusion_path_length_mm']:.2f} mm; "
                  f"Material={toolpath_plan['extrusion_volume_mm3']:.2f} mm3; "
                  f"Filament-E={toolpath_plan['filament_extrusion_mm']:.2f} mm; "
                  f"XY-Leerfahrten={toolpath_plan['travel_distance_mm']:.2f} mm.")
    for step in toolpath_plan["steps"]:
        report.append(
            f"#{step['sequence']:04d} {step['kind']} {step['source_id']}: "
            f"Start=({step['start_xyz'][0]:.3f},{step['start_xyz'][1]:.3f},{step['start_xyz'][2]:.3f}) "
            f"Ende=({step['end_xyz'][0]:.3f},{step['end_xyz'][1]:.3f},{step['end_xyz'][2]:.3f}); "
            f"Leerfahrt={step['travel_distance_mm']:.3f} mm; "
            f"Bahnlänge={step['extrusion_path_length_mm']:.3f} mm; "
            f"Volumen={step['extrusion_volume_mm3']:.3f} mm3; "
            f"E-Delta={step['e_delta_mm']:.4f} mm; E-kumuliert={step['e_cumulative_mm']:.4f} mm; "
            f"umgedreht={'ja' if step['reversed'] else 'nein'}")
    previous_xyz = [float(toolpath_plan["start_xy"][0]),
                    float(toolpath_plan["start_xy"][1]), float(mesh.bounds[0, 2])]
    for travel_index, step in enumerate(toolpath_plan["steps"]):
        start_xyz = np.asarray(step["start_xyz"], dtype=float)
        if step["travel_distance_mm"] > _EPS:
            ax.plot([previous_xyz[0], start_xyz[0]],
                    [previous_xyz[1], start_xyz[1]],
                    [previous_xyz[2], start_xyz[2]],
                    linestyle=":", linewidth=0.65, color="gray", alpha=0.65,
                    label="Leerfahrt (schematisch)" if travel_index == 0 else None)
        previous_xyz = step["end_xyz"]
    report.append("Leerfahrten sind schematisch gestrichelt dargestellt.")
    report.append(f"ABSTANDSDIAGNOSE: Methode={clearance['method']}; Punkte={clearance['sampled_points']}; Segmente={clearance['segments']}; "
                  f"Minimalabstand={clearance['minimum_interpath_distance_mm']}; "
                  f"Segmentpaare < Schwelle={clearance['pairs_below_threshold']}; Kandidaten={clearance['candidate_segment_pairs']}; "
                  f"Schwelle={clearance['threshold_mm']:.3f} mm.")
    report.append(f"ABSTAND HUELLE: Bead-Minimalspalt={clearance['minimum_bead_surface_gap_mm']}; "
                  f"Duese-Bead-Minimalspalt={clearance['minimum_nozzle_bead_gap_mm']}; "
                  f"Bead-Ueberlappungen={clearance['bead_overlap_pairs']}; "
                  f"Duese-Bead-Huellenschnitte={clearance['nozzle_envelope_intersections']}.")
    report.append(
        f"ZEITABHAENGIGE PFADPRUEFUNG: Pfadpaare={clearance['temporal_pairs']}; "
        f"minimaler Duese-zu-vorherigem-Bead-Spalt={clearance['temporal_minimum_nozzle_bead_gap_mm']}; "
        f"Paare unter Warnschwelle={clearance['temporal_pairs_below_threshold']}; "
        f"Huellenschnitte={clearance['temporal_nozzle_intersections']}; "
        f"Status={'keine Huellenueberschneidung' if clearance['temporal_ok'] else 'WARNUNG: moegliche zeitliche Kollision'}.")
    report.append(clearance["warning"])
    if gcode_result is not None:
        report.append(f"G-CODE EXPORT: {gcode_result['path']}; Zeilen={gcode_result['gcode_lines']}; "
                      f"Extrusionsbewegungen={gcode_result['extrusion_moves']}; "
                      f"Leerfahrten={gcode_result['travel_moves']}; "
                      f"Retraktion={gcode_result['retract_length_mm']:.2f} mm; "
                      f"Z-Hop={gcode_result['z_hop_mm']:.2f} mm.")
        validation = gcode_result["validation"]
        report.append(f"G-CODE STATISCHE PRÜFUNG: {'OK' if validation['ok'] else 'FEHLER'}; "
                      f"Bewegungen={validation['motion_commands']}; "
                      f"Extrusion={validation['extrusion_moves']}; "
                      f"Retraktionen={validation['retract_commands']}; "
                      f"XYZ-Min={validation['minimum_xyz_mm']}; XYZ-Max={validation['maximum_xyz_mm']}.")
        report.append(f"Druckprofil: Heizbett={gcode_result['bed_temperature_c']:.1f} C, Duese={gcode_result['nozzle_temperature_c']:.1f} C, Luefter={gcode_result['fan_percent']} %.")
        report.append("G-Code enthält Start-/Heiz-/Endsequenz; statische Prüfung ersetzt weder Firmware-Simulation noch Maschinen-/Kollisionsprüfung. Kein Bed-Mesh, keine automatische Ausrichtung und keine Purge-Line.")
    ax.set_xlabel("X [mm]"); ax.set_ylabel("Y [mm]"); ax.set_zlabel("Z [mm]")
    ax.set_title("MultiSpiralSlicer – Spiralpfade und Bodenfüllung")
    ax.legend(loc="best"); ax.set_box_aspect(np.array(mesh.extents, dtype=float, copy=True))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout(); fig.savefig(output, dpi=160, bbox_inches="tight"); plt.close(fig)
    output.with_suffix('.txt').write_text('\n'.join(report) + '\n', encoding='utf-8')
    print('\n'.join(report)); print(f"\nVorschau: {output}")


def analyse(mesh, z_values, line_width, wall_count, output: Path):
    if not np.isfinite(line_width) or line_width <= 0:
        raise ValueError("Linienbreite muss positiv sein.")
    if not 1 <= wall_count <= 10:
        raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
    z_values = [float(z) for z in z_values]
    valid_z = [z for z in z_values if mesh.bounds[0, 2] < z < mesh.bounds[1, 2]]
    if not valid_z:
        raise ValueError("Keine Schnitthöhe liegt innerhalb des Modells.")
    fig, axes = plt.subplots(1, len(valid_z), figsize=(6 * len(valid_z), 6), squeeze=False)
    report = [f"MultiSpiralSlicer {__VERSION__}",
              f"Mesh: watertight={mesh.is_watertight}, vertices={len(mesh.vertices)}, faces={len(mesh.faces)}",
              "Ausdehnung: " + ", ".join(f"{a.upper()}={v:.3f} mm" for a, v in zip('xyz', mesh.extents)),
              f"Wandanzahl={wall_count}, Linienbreite={line_width:.3f} mm",
              "HINWEIS: Offset-Konturen sind keine validierten Spiralbahnen; kein G-Code erzeugt."]
    for ax, z in zip(axes[0], valid_z):
        rings = section_rings(mesh, z)
        polygons = material_polygons(rings)
        offsets = offset_contours(polygons, line_width, wall_count)
        draw_geometry(ax, polygons, offsets, z, line_width)
        report.append(f"z={z:.3f} mm: {len(rings)} Schnitt-Ringe, {len(polygons)} Material-Polygon(e), "
                      f"{len(offsets)} Offset-Flächen; pro Wand-Fläche(n)=" +
                      ",".join(str(sum(1 for w, _ in offsets if w == n)) for n in range(1, wall_count + 1)))
    fig.suptitle("MultiSpiralSlicer – Wandkonturprüfung (kein Druck-G-Code)")
    fig.tight_layout(); output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=160, bbox_inches="tight"); plt.close(fig)
    report_path = output.with_suffix('.txt')
    report_path.write_text('\n'.join(report) + '\n', encoding='utf-8')
    print('\n'.join(report)); print(f"\nVorschau: {output}\nBericht: {report_path}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="STL-Wandkontur- und Offset-Analyse")
    parser.add_argument("stl", type=Path, help="Eingabe-STL")
    parser.add_argument("--z", type=float, nargs="+", default=[10, 25, 40])
    parser.add_argument("--line-width", type=float, default=.4)
    parser.add_argument("--nozzle-diameter", type=float, default=.4,
                        help="Duesendurchmesser fuer die Huellen-Abstandsdiagnose in mm.")
    parser.add_argument("--walls", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("output/multispiral_preview.png"))
    parser.add_argument("--spiral-preview", action="store_true", help="Erzeugt geometrische Spiralbahn-Kandidaten.")
    parser.add_argument("--layered-print", action="store_true", help="Erzeugt konventionelle Schicht-Werkzeugwege und A250-G-Code über die gesamte Modellhöhe.")
    parser.add_argument("--sleeve-print", action="store_true", help="Erzeugt beim Slicen eine innere Steckmanschette an der größten oberen Kontur; STL bleibt unverändert.")
    parser.add_argument("--sleeve-height", type=float, default=5.0, help="Höhe der Steckmanschette in mm (Standard 5.0).")
    parser.add_argument("--sleeve-clearance", type=float, default=0.5, help="Radiales Passungsspiel je Seite in mm (Standard 0.5).")
    parser.add_argument("--sleeve-wall-thickness", type=float, default=1.2, help="Wandstärke der Steckmanschette in mm (Standard 1.2).")
    parser.add_argument("--sleeve-sample-depth", type=float, default=0.1, help="Konturabtastung innerhalb des Randes (oben bzw. unten) in mm.")
    parser.add_argument("--sleeve-position", choices=("top", "bottom"), default="top",
                        help="Steckmanschette oben (Standard) oder unten drucken; unten wird das Segment um die Manschettenhöhe angehoben.")
    parser.add_argument("--sleeve-shoulder-angle", type=float, default=0.0,
                        help="Übergangsring (Schulter) zwischen Segmentkontur und Manschette mit diesem Winkel ab Senkrechte, z. B. 45; 0 = aus.")
    parser.add_argument("--keep-original-z", action="store_true", help="Z-Koordinaten unverändert lassen; standardmäßig wird Z-min auf 0 gesetzt.")
    parser.add_argument("--first-layer-height", type=float, default=0.2, help="Höhe der ersten Schicht in mm.")
    parser.add_argument("--z-step", type=float, default=0.2, help="Z-Schrittweite der Spiralvorschau in mm.")
    parser.add_argument("--bottom-thickness", type=float, default=0.0,
                        help="Bodendicke in mm: 0 bis maximal 2x Bahnbreite (0 = kein Boden).")
    parser.add_argument("--layer-height", type=float, default=0.2, help="Schichthoehe fuer Volumenschaetzung in mm.")
    parser.add_argument("--filament-diameter", type=float, default=1.75, help="Filamentdurchmesser fuer Materialabschaetzung in mm.")
    parser.add_argument("--flow-multiplier", type=float, default=1.0, help="Extrusionsfaktor, z.B. 1.0 = 100 Prozent.")
    parser.add_argument("--bottom-fill-spacing", type=float, default=None,
                        help="Abstand der Boden-Fuelllinien in mm (Standard: 0.9x Linienbreite).")
    parser.add_argument("--infill-density", type=float, default=15.0, help="Innenfüllung 0..100 Prozent; 0 deaktiviert sparse Infill.")
    parser.add_argument("--infill-spacing", type=float, default=None, help="Abstand der Innenfülllinien in mm; Standard aus Dichte berechnet.")
    parser.add_argument("--top-layers", type=int, default=4, help="Anzahl vollständig gefüllter Deckhaut-Schichten (0..100).")
    parser.add_argument("--top-skin-spacing", type=float, default=None, help="Linienabstand der Deckhaut in mm (Standard 0.9x Linienbreite).")
    parser.add_argument("--brim-outside", type=int, default=0,
                        help="Anzahl zusätzlicher Brim-Schleifen außerhalb der Außenkontur (0..50).")
    parser.add_argument("--brim-inside", type=int, default=0,
                        help="Anzahl zusätzlicher Brim-Schleifen innerhalb der Materialkontur (0..50).")
    parser.add_argument("--brim-spacing", type=float, default=None,
                        help="Abstand der Brim-Schleifen in mm (Standard: Linienbreite).")
    parser.add_argument("--gcode-output", type=Path, default=None,
                        help="Erzeugt einen vollständigen Marlin-Druckauftrag inklusive Start, Heizen und Ende.")
    parser.add_argument("--bed-temperature", type=float, default=55.0, help="Heizbetttemperatur in Grad C (PLA: 55).")
    parser.add_argument("--nozzle-temperature", type=float, default=205.0, help="Düsentemperatur in Grad C (PLA: 205).")
    parser.add_argument("--fan-percent", type=int, default=100, help="Bauteillüfter 0..100 Prozent.")
    parser.add_argument("--travel-z-lift", "--z-hop", dest="z_hop", type=float, default=0.0,
                        help="Z-Anhebung vor XY-Leerfahrten in mm (Alias: --z-hop; 0 deaktiviert).")
    parser.add_argument("--retract-length", type=float, default=0.8, help="Retraktionslänge bei XY-Leerfahrten in mm.")
    parser.add_argument("--gcode-origin", type=float, nargs=3, default=(0.0, 0.0, 0.0),
                        metavar=("X", "Y", "Z"), help="XYZ-Offset des STL-Koordinatensystems zum Druckerursprung.")
    args = parser.parse_args(argv)
    try:
        mesh = load_mesh(args.stl)
        if args.layered_print:
            from .segment import prepare_segment_mesh
            mesh, segment_info = prepare_segment_mesh(
                mesh, sleeve_print=args.sleeve_print, sleeve_height=args.sleeve_height,
                sleeve_clearance=args.sleeve_clearance,
                sleeve_wall_thickness=args.sleeve_wall_thickness,
                sleeve_sample_depth=args.sleeve_sample_depth,
                sleeve_position=args.sleeve_position,
                sleeve_shoulder_angle=args.sleeve_shoulder_angle,
                drop_to_bed=not args.keep_original_z)
            # A watertight mesh is preferred, but sliced printing is allowed for
            # non-watertight meshes only when every generated layer has closed
            # section loops. layer_wall_candidates enforces this per layer.
            z_levels, wall_paths, wall_meta = layer_wall_candidates(
                mesh, args.line_width, args.walls, args.layer_height, args.first_layer_height)
            bottom_z, bottom_paths = bottom_fill_candidates(
                mesh, args.line_width, args.layer_height, args.bottom_thickness, args.bottom_fill_spacing)
            brim_paths, brim_meta = brim_candidates(mesh, args.line_width, args.first_layer_height,
                args.brim_outside, args.brim_inside, args.brim_spacing)
            wall_paths.extend(brim_paths)
            fill_paths, fill_meta = infill_candidates(mesh, z_levels, args.line_width, args.walls,
                args.infill_density, args.infill_spacing, args.top_layers, args.top_skin_spacing,
                args.bottom_thickness)
            from .toolpath import plan_layered_toolpath
            from .gcode import export_marlin_gcode
            plan = plan_layered_toolpath(bottom_paths, wall_paths, infill_paths=fill_paths, line_width=args.line_width,
                layer_height=args.layer_height, filament_diameter=args.filament_diameter,
                flow_multiplier=args.flow_multiplier, start_xy=(0.0, 0.0))
            if args.gcode_output is None:
                raise ValueError("--layered-print benötigt --gcode-output DATEI.")
            result = export_marlin_gcode(plan, args.gcode_output, origin=tuple(args.gcode_origin),
                bed_temperature=args.bed_temperature, nozzle_temperature=args.nozzle_temperature,
                fan_percent=args.fan_percent, retract_length=args.retract_length, z_hop=args.z_hop)
            coverage = (float(min(z_levels)), float(max(z_levels)))
            report = [f"MultiSpiralSlicer {__VERSION__} – A250 Schichtdruck",
                f"Steckmanschette: {'ein (' + ('oben' if segment_info['sleeve_position'] == 'top' else 'unten') + ')' if segment_info['sleeve_print'] else 'aus'}; Höhe: {segment_info['sleeve_height_mm']:.3f} mm; Wand: {segment_info['sleeve_wall_thickness_mm']:.3f} mm; radiales Spiel: {segment_info['sleeve_clearance_mm_per_side']:.3f} mm"
                + (f"; Schulter: {segment_info['sleeve_shoulder_height_mm']:.2f} mm bei {segment_info['sleeve_shoulder_angle_deg']:.0f}°" if segment_info['sleeve_shoulder_height_mm'] > 0 else ""),
                f"Z-min auf Druckbett: {'ja' if not args.keep_original_z else 'nein'}; Z-Verschiebung: {segment_info['z_shift_mm']:.3f} mm; Ausgabe-Z: {segment_info['output_bounds'][0][2]:.3f}..{segment_info['output_bounds'][1][2]:.3f} mm",
                f"Mesh wasserdicht: {'ja' if mesh.is_watertight else 'nein; alle verwendeten Schichtschnitte geschlossen geprüft'}; Modellhöhe: {mesh.extents[2]:.3f} mm",
                f"Schichten: {len(z_levels)}; Z-Bereich: {coverage[0]:.3f}..{coverage[1]:.3f} mm",
                f"Wandpfade inkl. Brim: {len(wall_paths)}; Wandanzahl: {args.walls}; Bodenpfade: {len(bottom_paths)}",
                f"Innenfüllung: {fill_meta['infill_density_percent']:.1f} %; Pfade: {fill_meta['infill_paths']}; Deckhaut: {fill_meta['top_skin_layers']} Schichten; Pfade: {fill_meta['top_skin_paths']}",
                f"Brim außen: {args.brim_outside} Linien; innen: {args.brim_inside} Linien; Brim-Pfade: {len(brim_paths)}; Abstand: {args.brim_spacing if args.brim_spacing is not None else args.line_width} mm",
                f"Werkzeugweg-Schritte: {plan['path_count']}; Extrusionsweg: {plan['extrusion_path_length_mm']:.1f} mm",
                f"Materialvolumen: {plan['extrusion_volume_mm3']:.1f} mm3; Filament: {plan['filament_extrusion_mm']:.1f} mm",
                f"G-Code: {result['path']}; Zeilen: {result['gcode_lines']}; Extrusionsbewegungen: {result['extrusion_moves']}",
                f"Maschinenbereich XYZ: {result['bounds']['minimum_xyz']} .. {result['bounds']['maximum_xyz']}",
                f"Heizbett: {args.bed_temperature} C; Düse: {args.nozzle_temperature} C; Lüfter: {args.fan_percent}%",
                "Hinweis: Wände, optionale Bodenfüllung, Innenfüllung und Deckhaut. Vor Druck Firmware, Nullpunkt und mechanische Freigängigkeit prüfen."]
            if segment_info['sleeve_print'] and segment_info['sleeve_shoulder_height_mm'] == 0.0:
                inset = segment_info['sleeve_outer_inset_mm']
                if inset >= args.walls * args.line_width:
                    report.insert(2, f"WARNUNG: Manschette liegt {inset:.2f} mm innerhalb der Außenkontur und überlappt die "
                                  f"Segmentwände ({args.walls} x {args.line_width} mm) nicht - "
                                  + ("die erste Manschettenschicht hat keine Auflage auf dem Segmentrand." if segment_info['sleeve_position'] == 'top'
                                     else "die erste Segmentschicht hängt frei über der Manschette.")
                                  + " Empfehlung: --sleeve-shoulder-angle 45")
            report_path = Path(args.gcode_output).with_suffix('.report.txt')
            report_path.write_text('\n'.join(report) + '\n', encoding='utf-8')
            print('\n'.join(report)); print(f"Prüfbericht: {report_path}")
        elif args.spiral_preview:
            preview_spirals(mesh, args.line_width, args.walls, args.z_step, args.output, args.bottom_thickness,
                            args.layer_height, args.filament_diameter, args.bottom_fill_spacing,
                            args.flow_multiplier, args.gcode_output, args.z_hop, args.retract_length,
                            tuple(args.gcode_origin), args.nozzle_diameter,
                            args.bed_temperature, args.nozzle_temperature, args.fan_percent)
        else:
            analyse(mesh, args.z, args.line_width, args.walls, args.output)
        return 0
    except Exception as exc:
        print(f"FEHLER: {exc}", file=sys.stderr); return 1

if __name__ == '__main__':
    raise SystemExit(main())
