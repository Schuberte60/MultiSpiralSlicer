"""Continuous 3D bead/nozzle envelope proximity diagnostics.

The model treats each deposited bead and the nozzle tip as spherical capsules
around their centreline segments. It is a conservative proximity screen, not a
full FDM deposition, nozzle-body, gantry or firmware collision simulation.
"""
from __future__ import annotations

import numpy as np


def _segment_distance(p1, q1, p2, q2):
    """Exact shortest distance between two finite 3D line segments."""
    u = q1 - p1
    v = q2 - p2
    w = p1 - p2
    a = float(np.dot(u, u)); b = float(np.dot(u, v)); c = float(np.dot(v, v))
    d = float(np.dot(u, w)); e = float(np.dot(v, w))
    eps = 1e-14
    if a <= eps and c <= eps:
        return float(np.linalg.norm(p1 - p2))
    if a <= eps:
        s, t = 0.0, min(1.0, max(0.0, e / c))
    elif c <= eps:
        t, s = 0.0, min(1.0, max(0.0, -d / a))
    else:
        denom = a * c - b * b
        s = min(1.0, max(0.0, (b * e - c * d) / denom)) if denom > eps else 0.0
        t = (b * s + e) / c
        if t < 0.0:
            t = 0.0; s = min(1.0, max(0.0, -d / a))
        elif t > 1.0:
            t = 1.0; s = min(1.0, max(0.0, (b - d) / a))
    return float(np.linalg.norm((p1 + s * u) - (p2 + t * v)))


def analyze_path_clearance(steps, minimum_clearance_mm=0.10, neighbors=32,
                           line_width_mm=0.0, nozzle_diameter_mm=0.0):
    """Check continuous segment pairs using bead and nozzle-tip envelopes.

    ``line_width_mm`` and ``nozzle_diameter_mm`` default to zero to preserve
    the 1.6 API's centreline-only behavior for external callers. The slicer
    passes its configured values. A bead is approximated by a capsule of radius
    width/2; the nozzle tip by a capsule of radius nozzle_diameter/2.

    Reports static bead-to-bead gaps and nozzle-tip-to-bead gaps. In addition,
    the step order is treated as deposition order: the nozzle envelope of a
    later path is compared with bead envelopes of earlier paths. This is a
    path-level temporal screen, not a segment-timestamp simulation. Travel
    moves, same-path self-contact, actual bead shape, nozzle taper/body and
    gantry are not simulated.
    """
    del neighbors  # retained for API compatibility
    threshold = float(minimum_clearance_mm)
    width_default = float(line_width_mm)
    nozzle = float(nozzle_diameter_mm)
    vals = np.asarray([threshold, width_default, nozzle], dtype=float)
    if not np.isfinite(vals).all() or threshold < 0 or width_default < 0 or nozzle < 0:
        raise ValueError("Abstand, Bahnbreite und Düsendurchmesser müssen endlich und nichtnegativ sein.")

    starts, ends, owners, widths = [], [], [], []
    sampled_points = 0
    for path_index, step in enumerate(steps):
        points = np.asarray(step["points"], dtype=float)
        if points.ndim != 2 or points.shape[1] != 3 or len(points) < 2 or not np.isfinite(points).all():
            raise ValueError(f"Ungueltige XYZ-Punkte in Werkzeugweg {path_index}.")
        width = float(step.get("line_width_mm", width_default))
        if not np.isfinite(width) or width < 0:
            raise ValueError(f"Ungueltige Bahnbreite in Werkzeugweg {path_index}.")
        sampled_points += len(points)
        seg_start, seg_end = points[:-1], points[1:]
        nonzero = np.linalg.norm(seg_end - seg_start, axis=1) > 1e-12
        count = int(np.count_nonzero(nonzero))
        starts.extend(seg_start[nonzero]); ends.extend(seg_end[nonzero])
        owners.extend([path_index] * count); widths.extend([width] * count)

    if len(starts) < 2:
        return {"ok": True, "sampled_points": sampled_points, "segments": len(starts),
                "candidate_segment_pairs": 0, "minimum_interpath_distance_mm": None,
                "minimum_bead_surface_gap_mm": None, "minimum_nozzle_bead_gap_mm": None,
                "pairs_below_threshold": 0, "bead_overlap_pairs": 0,
                "nozzle_envelope_intersections": 0,
                "temporal_pairs": 0, "temporal_minimum_nozzle_bead_gap_mm": None,
                "temporal_pairs_below_threshold": 0, "temporal_nozzle_intersections": 0,
                "temporal_ok": True, "threshold_mm": threshold,
                "line_width_mm": width_default, "nozzle_diameter_mm": nozzle,
                "method": "kontinuierliche 3D-Segmente; AABB-Sweep; Bead-/Duesenspitzen-Kapseln",
                "warning": "Keine Kollisionsfreigabe: zeitliche Auswertung nur zwischen Pfaden; keine Segment-Zeitstempel, Leerfahrten, reale Beadform, Duese/Gantry-Swept-Volumes."}

    a = np.asarray(starts, dtype=float); b = np.asarray(ends, dtype=float)
    owner = np.asarray(owners, dtype=np.int32); width = np.asarray(widths, dtype=float)
    bead_radius = width / 2.0
    # Candidate boxes are expanded by the largest relevant physical envelope.
    broad_radius = max(float(bead_radius.max(initial=0.0) * 2.0),
                       float(bead_radius.max(initial=0.0) + nozzle / 2.0))
    search_radius = threshold + broad_radius
    lower = np.minimum(a, b); upper = np.maximum(a, b)
    order = np.argsort(lower[:, 0], kind="mergesort")
    active = []; candidate_count = 0; close_count = 0
    bead_overlap_count = 0; nozzle_intersection_count = 0
    min_center = min_bead_gap = min_nozzle_gap = None
    temporal_pairs = temporal_close = temporal_intersections = 0
    temporal_min_gap = None

    for current_raw in order:
        current = int(current_raw)
        x_limit = lower[current, 0] - search_radius
        if active:
            active = [idx for idx in active if upper[idx, 0] >= x_limit]
        if not active:
            active.append(current); continue
        active_array = np.asarray(active, dtype=np.int64)
        mask = owner[active_array] != owner[current]
        mask &= upper[active_array, 1] + search_radius >= lower[current, 1]
        mask &= lower[active_array, 1] - search_radius <= upper[current, 1]
        mask &= upper[active_array, 2] + search_radius >= lower[current, 2]
        mask &= lower[active_array, 2] - search_radius <= upper[current, 2]
        for other_raw in active_array[mask]:
            other = int(other_raw)
            distance = _segment_distance(a[current], b[current], a[other], b[other])
            bead_gap = distance - bead_radius[current] - bead_radius[other]
            nozzle_gap = min(distance - nozzle / 2.0 - bead_radius[other],
                             distance - nozzle / 2.0 - bead_radius[current])
            candidate_count += 1
            min_center = distance if min_center is None else min(min_center, distance)
            min_bead_gap = bead_gap if min_bead_gap is None else min(min_bead_gap, bead_gap)
            min_nozzle_gap = nozzle_gap if min_nozzle_gap is None else min(min_nozzle_gap, nozzle_gap)
            if bead_gap < threshold:
                close_count += 1
            if bead_gap < 0.0:
                bead_overlap_count += 1
            # A path's nozzle tip can approach the other path's deposited bead.
            if nozzle_gap < 0.0:
                nozzle_intersection_count += 1
            # A later path is printed after every earlier path in this plan.
            # Its nozzle envelope must therefore be compared with the earlier
            # path's already deposited bead envelope, not vice versa.
            if owner[current] > owner[other]:
                temporal_gap = distance - nozzle / 2.0 - bead_radius[other]
            else:
                temporal_gap = distance - nozzle / 2.0 - bead_radius[current]
            temporal_pairs += 1
            temporal_min_gap = temporal_gap if temporal_min_gap is None else min(temporal_min_gap, temporal_gap)
            if temporal_gap < threshold:
                temporal_close += 1
            if temporal_gap < 0.0:
                temporal_intersections += 1
        active.append(current)

    return {"ok": close_count == 0 and nozzle_intersection_count == 0,
            "sampled_points": int(sampled_points), "segments": int(len(a)),
            "candidate_segment_pairs": int(candidate_count),
            "minimum_interpath_distance_mm": min_center,
            "minimum_bead_surface_gap_mm": min_bead_gap,
            "minimum_nozzle_bead_gap_mm": min_nozzle_gap,
            "pairs_below_threshold": int(close_count),
            "bead_overlap_pairs": int(bead_overlap_count),
            "nozzle_envelope_intersections": int(nozzle_intersection_count),
            "temporal_pairs": int(temporal_pairs),
            "temporal_minimum_nozzle_bead_gap_mm": temporal_min_gap,
            "temporal_pairs_below_threshold": int(temporal_close),
            "temporal_nozzle_intersections": int(temporal_intersections),
            "temporal_ok": temporal_intersections == 0,
            "threshold_mm": threshold, "line_width_mm": width_default,
            "nozzle_diameter_mm": nozzle,
            "method": "kontinuierliche 3D-Segmente; AABB-Sweep; Bead-/Duesenspitzen-Kapseln",
            "warning": "Keine Kollisionsfreigabe: zeitliche Auswertung nur zwischen Pfaden; keine Segment-Zeitstempel, Leerfahrten, reale Beadform, Duese/Gantry-Swept-Volumes."}
