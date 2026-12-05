"""Geometric ordering of bottom-fill, spiral and conventional layer paths."""
from __future__ import annotations

import numpy as np


def _valid_path(points: np.ndarray) -> np.ndarray:
    p = np.asarray(points, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or len(p) < 2 or not np.isfinite(p).all():
        raise ValueError("Werkzeugpfad muss mindestens zwei endliche XYZ-Punkte enthalten.")
    return p.copy()


def _greedy_order(paths, start_xy=None, allow_reverse=True):
    """Nearest-end ordering. Reverses only paths explicitly marked reversible."""
    remaining = [(int(no), _valid_path(points), bool(reversible), str(kind))
                 for no, points, reversible, kind in paths]
    ordered = []
    current = None if start_xy is None else np.asarray(start_xy, dtype=float)
    while remaining:
        best = None
        for index, (no, points, reversible, kind) in enumerate(remaining):
            options = [(float(np.linalg.norm(points[0, :2] - current)), False)]
            if allow_reverse and reversible:
                options.append((float(np.linalg.norm(points[-1, :2] - current)), True))
            if current is None:
                options = [(0.0, False)]
            distance, reverse = min(options, key=lambda item: item[0])
            candidate = (distance, index, reverse)
            if best is None or candidate < best:
                best = candidate
        _, index, reverse = best
        no, points, reversible, kind = remaining.pop(index)
        if reverse:
            points = points[::-1].copy()
        ordered.append({"source_id": no, "kind": kind, "points": points,
                        "reversed": reverse})
        current = points[-1, :2]
    return ordered


def plan_combined_toolpath(bottom_paths, spiral_paths, start_xy=(0.0, 0.0),
                          line_width=0.4, layer_height=0.2,
                          filament_diameter=1.75, flow_multiplier=1.0) -> dict:
    """Order base raster by layer, then continuous spiral tracks.

    Bottom raster segments may be reversed. Spiral tracks are never reversed,
    because their Z progression and helical direction must be preserved. Travel
    connectors are explicit non-extruding geometric moves in the returned plan.
    """
    numeric = np.asarray([line_width, layer_height, filament_diameter, flow_multiplier], dtype=float)
    if not np.isfinite(numeric).all() or min(line_width, layer_height, filament_diameter, flow_multiplier) <= 0:
        raise ValueError("Bahnbreite, Schichthoehe, Filamentdurchmesser und Flow muessen positiv sein.")
    filament_area = float(np.pi * (filament_diameter / 2.0) ** 2)
    bead_area = float(line_width * layer_height * flow_multiplier)
    bottom = [(int(no), _valid_path(points)) for no, points in bottom_paths]
    spirals = [(int(no), _valid_path(points)) for no, points in spiral_paths]
    ordered = []
    current_xy = np.asarray(start_xy, dtype=float)

    # Keep bottom layers in ascending Z order; optimize segment order within each.
    layer_keys = sorted({round(float(np.asarray(p)[0, 2]), 6) for _, p in bottom})
    for layer_z in layer_keys:
        layer = [(no, p, True, "boden") for no, p in bottom
                 if round(float(np.asarray(p)[0, 2]), 6) == layer_z]
        layer_order = _greedy_order(layer, current_xy, allow_reverse=True)
        ordered.extend(layer_order)
        if layer_order:
            current_xy = layer_order[-1]["points"][-1, :2]

    # Spiral tracks are continuous and must retain their original orientation.
    spiral_order = _greedy_order([(no, p, False, "spirale") for no, p in spirals],
                                 current_xy, allow_reverse=False)
    ordered.extend(spiral_order)

    steps = []
    travel_total = 0.0
    extrusion_total = 0.0
    previous_end = np.asarray(start_xy, dtype=float)
    for sequence, item in enumerate(ordered, start=1):
        points = item["points"]
        travel = float(np.linalg.norm(points[0, :2] - previous_end))
        travel_total += travel
        segment_lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
        length = float(segment_lengths.sum())
        volume = length * bead_area
        e_delta = volume / filament_area
        extrusion_total += length
        steps.append({
            "sequence": sequence,
            "kind": item["kind"],
            "source_id": item["source_id"],
            "reversed": item["reversed"],
            "start_xyz": points[0].tolist(),
            "end_xyz": points[-1].tolist(),
            "travel_distance_mm": travel,
            "extrusion_path_length_mm": length,
            "extrusion_volume_mm3": volume,
            "e_delta_mm": e_delta,
            "e_cumulative_mm": None,
            "segment_e_deltas_mm": (segment_lengths * bead_area / filament_area).tolist(),
            "points": points,
        })
        previous_end = points[-1, :2]
    cumulative_e = 0.0
    for step in steps:
        cumulative_e += step["e_delta_mm"]
        step["e_cumulative_mm"] = cumulative_e
    return {
        "steps": steps,
        "extrusion_volume_mm3": float(sum(step["extrusion_volume_mm3"] for step in steps)),
        "filament_extrusion_mm": float(cumulative_e),
        "bead_cross_section_mm2": bead_area,
        "filament_area_mm2": filament_area,
        "flow_multiplier": float(flow_multiplier),
        "travel_distance_mm": travel_total,
        "extrusion_path_length_mm": extrusion_total,
        "start_xy": np.asarray(start_xy, dtype=float).tolist(),
        "end_xy": previous_end.tolist(),
        "path_count": len(steps),
        "travel_moves": [
            {"from_xy": (np.asarray(start_xy, dtype=float) if i == 0 else
                         np.asarray(steps[i-1]["end_xyz"][:2], dtype=float)).tolist(),
             "to_xy": np.asarray(step["start_xyz"][:2], dtype=float).tolist(),
             "distance_mm": step["travel_distance_mm"],
             "before_sequence": step["sequence"]}
            for i, step in enumerate(steps)
        ],
    }


def plan_layered_toolpath(bottom_paths, layer_paths, *, infill_paths=None, line_width=0.4, layer_height=0.2,
                          filament_diameter=1.75, flow_multiplier=1.0, start_xy=(0.0, 0.0)):
    """Plan layer-by-layer: bottom, infill/skin, then perimeter walls.

    Every feature is sorted by layer Z; sparse infill and solid top skin are
    explicit paths and are never silently merged with wall contours.
    """
    numeric = np.asarray([line_width, layer_height, filament_diameter, flow_multiplier], dtype=float)
    if not np.isfinite(numeric).all() or np.any(numeric <= 0):
        raise ValueError("Bahnbreite, Schichthoehe, Filamentdurchmesser und Flow muessen positiv sein.")
    filament_area = float(np.pi * (filament_diameter / 2.0) ** 2)
    bead_area = float(line_width * layer_height * flow_multiplier)
    current = np.asarray(start_xy, dtype=float)
    # category priority keeps support beneath walls and puts the perimeter last.
    groups = {"boden": [], "infill": [], "deckhaut": [], "wand": []}
    for no, points in bottom_paths:
        groups["boden"].append((int(no), _valid_path(points)))
    for item in (infill_paths or []):
        if len(item) == 3:
            no, points, kind = item
        else:
            no, points = item; kind = "infill"
        if kind not in ("infill", "deckhaut"):
            raise ValueError(f"Unbekannter Füllpfadtyp: {kind}")
        groups[kind].append((int(no), _valid_path(points)))
    for no, points in layer_paths:
        groups["wand"].append((int(no), _valid_path(points)))
    z_values = sorted({round(float(p[0, 2]), 6) for paths in groups.values() for _, p in paths})
    ordered = []
    for z in z_values:
        for kind in ("boden", "infill", "deckhaut", "wand"):
            layer = [(no, p, True, kind) for no, p in groups[kind]
                     if round(float(p[0, 2]), 6) == z]
            if kind == "wand":
                layer = [(no, p, False, kind) for no, p in groups[kind]
                         if round(float(p[0, 2]), 6) == z]
            batch = _greedy_order(layer, current, allow_reverse=True)
            ordered.extend(batch)
            if batch:
                current = batch[-1]["points"][-1, :2]
    if not ordered:
        raise ValueError("Der schichtweise Werkzeugweg ist leer.")
    steps=[]; travel_total=0.0; path_total=0.0; cumulative=0.0
    previous=np.asarray(start_xy,dtype=float)
    kind_counts = {kind: 0 for kind in groups}
    for seq, item in enumerate(ordered, 1):
        pts=item["points"]; lengths=np.linalg.norm(np.diff(pts,axis=0),axis=1)
        travel=float(np.linalg.norm(pts[0,:2]-previous)); travel_total += travel
        length=float(lengths.sum()); volume=length*bead_area; e_delta=volume/filament_area
        cumulative += e_delta; path_total += length; kind_counts[item["kind"]] += 1
        steps.append({"sequence":seq,"kind":item["kind"],"source_id":item["source_id"],
            "reversed":item["reversed"],"start_xyz":pts[0].tolist(),"end_xyz":pts[-1].tolist(),
            "travel_distance_mm":travel,"extrusion_path_length_mm":length,
            "extrusion_volume_mm3":volume,"e_delta_mm":e_delta,"e_cumulative_mm":cumulative,
            "segment_e_deltas_mm":(lengths*bead_area/filament_area).tolist(),"points":pts})
        previous=pts[-1,:2]
    return {"steps":steps,"extrusion_volume_mm3":sum(x["extrusion_volume_mm3"] for x in steps),
        "filament_extrusion_mm":cumulative,"bead_cross_section_mm2":bead_area,
        "filament_area_mm2":filament_area,"flow_multiplier":float(flow_multiplier),
        "travel_distance_mm":travel_total,"extrusion_path_length_mm":path_total,
        "start_xy":np.asarray(start_xy,dtype=float).tolist(),"end_xy":previous.tolist(),
        "path_count":len(steps),"kind_counts":kind_counts}
