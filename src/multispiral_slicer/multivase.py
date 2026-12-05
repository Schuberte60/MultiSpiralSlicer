"""Mehrwandiger Vasenmodus (Multi-Vase) für den Snapmaker A250.

Bahnstrategie
-------------
Eine einzige Düse kann mehrere Wände nicht gleichzeitig drucken. Deshalb werden
die Wände pro Umlauf verschachtelt ("Zyklus" = je ein Umlauf jeder Wand):

* Wand 1 (außen) wird als echte Helix gedruckt: Z steigt während des Umlaufs
  kontinuierlich um genau eine Schichthöhe. Die Außenhaut hat dadurch keine
  Z-Naht und keine Stufe.
* Danach fährt die Düse auf gleicher Höhe nach innen und druckt die Wände 2..N
  als flache Ringe auf der neuen Höhe. Deren Schichtwechsel liegt innen und ist
  von außen unsichtbar.
* Zurück zu Wand 1 geht es mit einer kurzen Leerfahrt ohne Retraktion; dort
  beginnt der nächste Helix-Umlauf exakt dort, wo der vorige endete.

Die Düsenhöhe steigt im gesamten Spiralteil monoton; zu keinem Zeitpunkt liegt
bereits gedrucktes Material über der Düsenspitze (siehe ``check_monotonic_z``).

Die Extrusion wird je Segment aus der tatsächlichen lokalen Schichtdicke
berechnet (Keil am Spiralbeginn, auslaufender Schlussring oben).

Gültigkeitsbereich: Die Wände sind Innen-Offsets der größten äußeren
Schnittkontur (Vasen-Semantik, Löcher und kleine Nebeninseln werden ignoriert).
Der Spiralteil endet, sobald die Hauptkontur zerfällt oder die Wände nicht mehr
hineinpassen; der Bericht nennt die Abbruchhöhe.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import LineString, Polygon
from shapely import affinity

from .geometry import load_mesh, section_rings, material_polygons, _polygon_parts
from .gcode import validate_gcode_file
from .contour_repair import tolerant_section_rings

VERSION = "2.9.0"
A250_BUILD_VOLUME = (230.0, 250.0, 235.0)
A250_BED_CENTER = (115.0, 125.0)
_EPS = 1e-9


# --------------------------------------------------------------------------
# Einstellungen
# --------------------------------------------------------------------------
@dataclass
class MultiVaseSettings:
    walls: int = 3
    line_width: float = 0.4
    layer_height: float = 0.2
    first_layer_height: float = 0.2
    bottom_layers: int = 0
    bottom_spacing: float | None = None
    filament_diameter: float = 1.75
    flow: float = 1.0
    segment_length: float = 0.4
    transition_length: float = 0.8
    start_angle_deg: float = 0.0
    min_area_ratio: float = 0.5
    max_height: float | None = None
    gap_tolerance: float = 0.3
    max_overhang_angle: float = 0.0
    fill_missing_mm: float = 0.0
    sleeve_position: str = "none"     # "none", "top", "bottom"
    sleeve_height: float = 5.0
    sleeve_clearance: float = 0.5
    sleeve_angle: float = 45.0
    bridge_openings: float = 0.0
    top_taper: bool = True
    print_speed: float = 1800.0          # mm/min
    first_layer_speed: float = 1200.0    # mm/min
    travel_speed: float = 6000.0         # mm/min
    retract_length: float = 0.8
    retract_speed: float = 1800.0
    retract_min_travel: float = 2.0
    nozzle_temperature: float = 205.0
    bed_temperature: float = 55.0
    fan_percent: int = 100
    fan_start_layer: int = 2
    end_z_lift: float = 2.0

    def validate(self):
        if not 1 <= int(self.walls) <= 10:
            raise ValueError("Wandanzahl muss zwischen 1 und 10 liegen.")
        positive = dict(line_width=self.line_width, layer_height=self.layer_height,
                        first_layer_height=self.first_layer_height,
                        filament_diameter=self.filament_diameter, flow=self.flow,
                        segment_length=self.segment_length, print_speed=self.print_speed,
                        first_layer_speed=self.first_layer_speed, travel_speed=self.travel_speed,
                        retract_speed=self.retract_speed)
        for name, value in positive.items():
            if not np.isfinite(value) or value <= 0:
                raise ValueError(f"{name} muss positiv sein.")
        if self.layer_height > 0.8 * self.line_width + _EPS:
            raise ValueError("Schichthöhe darf höchstens 80 % der Linienbreite betragen.")
        if self.first_layer_height > 2 * self.layer_height + _EPS:
            raise ValueError("Erste Schichthöhe darf höchstens die doppelte Schichthöhe betragen.")
        if not 0 <= int(self.bottom_layers) <= 50:
            raise ValueError("Bodenschichten müssen zwischen 0 und 50 liegen.")
        if self.transition_length < 0 or self.retract_length < 0 or self.end_z_lift < 0:
            raise ValueError("Übergangslänge, Retraktion und End-Anhebung müssen >= 0 sein.")
        if self.sleeve_position not in ("none", "top", "bottom"):
            raise ValueError("Manschette: none, top oder bottom.")
        if self.sleeve_position != "none" and (self.sleeve_height <= 0 or self.sleeve_clearance < 0
                                               or not 10 <= self.sleeve_angle <= 70):
            raise ValueError("Manschette: Höhe > 0, Spiel >= 0, Schulterwinkel 10..70 Grad.")
        if not 0 < self.min_area_ratio < 1:
            raise ValueError("min_area_ratio muss zwischen 0 und 1 liegen.")
        if not 0 <= self.fan_percent <= 100:
            raise ValueError("Lüfter muss 0..100 % sein.")
        if not 0 <= self.bed_temperature <= 120 or not 0 <= self.nozzle_temperature <= 300:
            raise ValueError("Temperaturen: Bett 0..120 C, Düse 0..300 C.")


# --------------------------------------------------------------------------
# Kontur-Geometrie
# --------------------------------------------------------------------------
def _resample_ring(poly: Polygon, count: int) -> np.ndarray:
    """Exterior gegen den Uhrzeigersinn, gleichabständig nach Bogenlänge."""
    ring = poly.exterior
    if not ring.is_ccw:
        ring = LineString(list(ring.coords)[::-1])
    line = LineString(ring.coords)
    distances = np.linspace(0.0, line.length, count, endpoint=False)
    pts = line.interpolate(distances)
    return np.column_stack([[p.x for p in pts], [p.y for p in pts]])


def _cyclic_align(reference: np.ndarray, candidate: np.ndarray) -> np.ndarray:
    """Zyklische Verschiebung mit minimaler Summe der Punktabstände (FFT)."""
    a = reference[:, 0] + 1j * reference[:, 1]
    b = candidate[:, 0] + 1j * candidate[:, 1]
    # corr[s] = sum_i a_i * conj(b_{i+s})
    corr = np.fft.ifft(np.fft.fft(a) * np.conj(np.fft.fft(b))).real
    # sum |a_i - b_{i+s}|^2 = const - 2*Re(sum a_i conj b_{i+s}); with the
    # convention above corr index k corresponds to shift -k
    k = int(np.argmax(corr))
    return np.roll(candidate, k, axis=0)


def _start_index(ring: np.ndarray, angle_deg: float) -> int:
    """Index des Punkts, der in Startrichtung am weitesten außen liegt."""
    direction = np.array([math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))])
    return int(np.argmax(ring @ direction))


def _main_polygon(mesh: trimesh.Trimesh, z: float, tolerance: float = 0.0, stats: dict | None = None):
    rings = section_rings(mesh, z) if tolerance <= 0 else tolerant_section_rings(mesh, z, tolerance, stats)
    polys = material_polygons(rings)
    if not polys:
        return None, 0
    polys.sort(key=lambda p: p.area, reverse=True)
    main = Polygon(polys[0].exterior)
    others = sum(1 for p in polys[1:] if p.area > 0.02 * main.area)
    return main, others


def _inset(poly: Polygon, distance: float):
    if distance <= 0:
        return poly, 0
    parts = _polygon_parts(poly.buffer(-distance, join_style="round", quad_segs=8))
    if not parts:
        return None, 0
    parts.sort(key=lambda p: p.area, reverse=True)
    lost = sum(1 for p in parts[1:] if p.area > 0.01 * parts[0].area)
    return Polygon(parts[0].exterior), lost


@dataclass
class SliceRings:
    z: float               # nominelle Oberkante dieser Schicht
    walls: list            # je Wand ein (M,2)-Array, ausgerichtet
    core: Polygon | None   # Fläche innerhalb der innersten Wand (für Bodenfüllung)
    area: float


def build_slices(mesh: trimesh.Trimesh, s: MultiVaseSettings) -> tuple[list[SliceRings], dict]:
    """Konturen je Schicht berechnen, ausrichten und Abbruchgrund ermitteln."""
    z_min, z_max = float(mesh.bounds[0, 2]), float(mesh.bounds[1, 2])
    top = z_max if s.max_height is None else min(z_max, z_min + s.max_height)
    levels = [z_min + s.first_layer_height]
    while levels[-1] + s.layer_height <= top + 1e-6:
        levels.append(levels[-1] + s.layer_height)

    info = {"stop_reason": ("Modelloberkante erreicht" if top >= z_max - 1e-9
                            else f"eingestellte Maximalhöhe {s.max_height:.2f} mm erreicht"), "ignored_islands_max": 0,
            "split_insets": 0, "max_xy_step_mm": 0.0, "max_xy_step_z": None}
    raw = []
    repair: dict = {}
    previous_area = None
    previous_main = None
    info["ramp_layers"] = 0
    info["ramp_z"] = []
    pending: list[float] = []      # Schichten ohne gültige Kontur (Kandidaten zum Interpolieren)
    pending_reason = None
    info["interpolated_layers"] = 0
    info["interpolated_ranges"] = []
    for i, z in enumerate(levels):
        thickness = s.first_layer_height if i == 0 else s.layer_height
        tol = max(s.gap_tolerance, s.bridge_openings)
        main, islands = _main_polygon(mesh, z - thickness / 2.0, tol, repair)
        failure = None
        if main is None:
            failure = f"keine geschlossene Kontur bei Z={z - z_min:.2f} mm"
        else:
            if s.max_overhang_angle > 0 and previous_main is not None:
                # Einwärts-Stufen auf max. Überhangwinkel begrenzen (automatische Rampe)
                step = s.layer_height * math.tan(math.radians(s.max_overhang_angle))
                limit = previous_main.buffer(-step, join_style="round", quad_segs=8)
                merged = _polygon_parts(main.union(limit))
                if merged:
                    merged.sort(key=lambda p: p.area, reverse=True)
                    ramped = Polygon(merged[0].exterior)
                    if ramped.area > main.area * 1.001:
                        info["ramp_layers"] += 1
                        info["ramp_z"].append(z - z_min)
                    main = ramped
            if previous_area is not None and main.area < s.min_area_ratio * previous_area:
                failure = (f"Hauptkontur zerfällt bei Z={z - z_min:.2f} mm "
                           f"(Fläche {main.area:.1f} statt {previous_area:.1f} mm²)")
        insets = []
        if failure is None:
            for wall in range(s.walls):
                ring_poly, lost = _inset(main, s.line_width * (wall + 0.5))
                if ring_poly is None or ring_poly.exterior.length < 4 * s.line_width:
                    failure = (f"{s.walls} Wände passen nicht mehr in die Kontur "
                               f"bei Z={z - z_min:.2f} mm")
                    break
                info["split_insets"] += lost
                insets.append(ring_poly)
        if failure is not None:
            if s.fill_missing_mm > 0 and raw:
                if not pending:
                    pending_reason = failure
                pending.append(z)
                if pending[-1] - pending[0] + s.layer_height > s.fill_missing_mm + 1e-9:
                    info["stop_reason"] = (pending_reason + f" (Lücke höher als {s.fill_missing_mm:.1f} mm, "
                                           "nicht interpoliert)")
                    pending = []
                    break
                continue
            info["stop_reason"] = failure
            break
        if pending:
            raw.extend(("interp", zp, None, None) for zp in pending)
            info["interpolated_layers"] += len(pending)
            info["interpolated_ranges"].append((pending[0] - z_min, pending[-1] - z_min))
            pending = []
        core, _ = _inset(main, s.line_width * s.walls)
        info["ignored_islands_max"] = max(info["ignored_islands_max"], islands)
        raw.append(("real", z, insets, core, main.area, main))
        previous_area = main.area
        previous_main = main
    if pending:
        info["stop_reason"] = pending_reason + " (oberhalb keine gültige Kontur mehr)"

    if sum(1 for r in raw if r[0] == "real") < 2:
        raise ValueError("Zu wenige druckbare Schichten für den Vasenmodus: " + info["stop_reason"])

    _add_sleeve(raw, s, info)
    real = [r for r in raw if r[0] == "real"]
    perimeter = max(r[2][0].exterior.length for r in real)
    count = int(np.clip(math.ceil(perimeter / s.segment_length), 64, 6000))
    info["samples_per_lap"] = count

    slices: list[SliceRings] = []
    waiting: list[float] = []
    for entry in raw:
        if entry[0] == "interp":
            waiting.append(entry[1])
            continue
        _, z, insets, core, area = entry[:5]
        rings = [_resample_ring(p, count) for p in insets]
        if not slices:
            rings[0] = np.roll(rings[0], -_start_index(rings[0], s.start_angle_deg), axis=0)
        else:
            prev0 = slices[-1].walls[0]
            rings[0] = _cyclic_align(prev0, rings[0])
            step = float(np.max(np.linalg.norm(rings[0] - prev0, axis=1))) / (len(waiting) + 1)
            if step > info["max_xy_step_mm"]:
                info["max_xy_step_mm"], info["max_xy_step_z"] = step, z - z_min
        for w in range(1, len(rings)):
            rings[w] = _cyclic_align(rings[0], rings[w])
        if waiting:
            prev = slices[-1]
            for zp in waiting:
                t = (zp - prev.z) / (z - prev.z)
                blended = [(1.0 - t) * a + t * _cyclic_align(a, b) for a, b in zip(prev.walls, rings)]
                blended[0] = (1.0 - t) * prev.walls[0] + t * rings[0]
                slices.append(SliceRings(z=zp, walls=blended, core=None,
                                         area=(1.0 - t) * prev.area + t * area))
            waiting = []
        slices.append(SliceRings(z=z, walls=rings, core=core, area=area))
    info["bridges"] = repair.get("bridges", 0)
    info["max_bridge_mm"] = repair.get("max_bridge_mm", 0.0)
    big = repair.get("bridge_list", [])
    info["openings_closed"] = len(big)
    info["openings_z"] = ((min(b[0] for b in big) - z_min, max(b[0] for b in big) - z_min) if big else None)
    info["z_bottom"] = z_min
    info["z_top_printed"] = slices[-1].z
    info["model_height"] = z_max - z_min
    info["layers"] = len(slices)
    return slices, info


def _add_sleeve(raw: list, s: MultiVaseSettings, info: dict) -> None:
    """Steck-/Klebemanschette oben oder unten als zusätzliche Schichten anfügen.

    Die Manschette ist um (Wandstärke + Spiel) gegenüber der Segmentkontur
    eingezogen, damit das Nachbarsegment darüber/darunter passt. Weil dieser
    Einzug nicht mit den Segmentwänden überlappt, wird ein Übergangsring
    (Schulter) mit ``sleeve_angle`` gedruckt. Das Segment selbst bleibt
    unverändert; bei "bottom" wird es um Manschette + Schulter angehoben.
    """
    info["sleeve"] = None
    if s.sleeve_position == "none":
        return
    h = s.layer_height
    inset = s.walls * s.line_width + s.sleeve_clearance
    per_layer = h * math.tan(math.radians(s.sleeve_angle))
    ramp_n = max(1, int(math.ceil(inset / per_layer)))
    sleeve_n = max(1, int(round(s.sleeve_height / h)))
    real = [r for r in raw if r[0] == "real"]

    def entry(z, poly):
        insets = []
        for wall in range(s.walls):
            ring_poly, _ = _inset(poly, s.line_width * (wall + 0.5))
            if ring_poly is None or ring_poly.exterior.length < 4 * s.line_width:
                raise ValueError("Kontur ist für die Manschette (Wände + Spiel) zu klein.")
            insets.append(ring_poly)
        core, _ = _inset(poly, s.line_width * s.walls)
        return ("real", z, insets, core, poly.area, poly)

    def shrink(poly, d):
        parts = _polygon_parts(poly.buffer(-d, join_style="round", quad_segs=8))
        if not parts:
            raise ValueError("Kontur ist für die Manschette zu klein.")
        return Polygon(max(parts, key=lambda q: q.area).exterior)

    if s.sleeve_position == "top":
        base, z = real[-1][5], real[-1][1]
        for k in range(1, ramp_n + 1):
            z += h
            raw.append(entry(z, shrink(base, inset * k / ramp_n)))
        sleeve_poly = shrink(base, inset)
        for _ in range(sleeve_n):
            z += h
            raw.append(entry(z, sleeve_poly))
    elif s.sleeve_position == "bottom":
        base, z0 = real[0][5], real[0][1]
        extra = sleeve_n + ramp_n
        shifted = [(r[0], r[1] + extra * h) + tuple(r[2:]) for r in raw]
        sleeve_poly = shrink(base, inset)
        new = [entry(z0 + i * h, sleeve_poly) for i in range(sleeve_n)]
        for k in range(1, ramp_n + 1):
            new.append(entry(z0 + (sleeve_n + k - 1) * h, shrink(base, inset * (1 - k / (ramp_n + 1)))))
        raw[:] = new + shifted
    else:
        raise ValueError("sleeve_position muss none, top oder bottom sein.")
    info["sleeve"] = {"position": s.sleeve_position, "inset_mm": inset,
                      "sleeve_layers": sleeve_n, "shoulder_layers": ramp_n,
                      "height_mm": sleeve_n * h, "shoulder_height_mm": ramp_n * h}


# --------------------------------------------------------------------------
# Werkzeugweg
# --------------------------------------------------------------------------
@dataclass
class Move:
    """Folge von Punkten; gap = lokale Schichtdicke je Segment (None = Leerfahrt)."""
    kind: str                     # "wand1", "wand", "uebergang", "boden", "leer", "abschluss"
    points: np.ndarray            # (n,3)
    gaps: np.ndarray | None       # (n-1,)
    feed: float
    cycle: int = 0


@dataclass
class MultiVasePlan:
    moves: list = field(default_factory=list)
    info: dict = field(default_factory=dict)


def _lap(ring: np.ndarray, start: int) -> np.ndarray:
    """Geschlossener Umlauf ab Index start (M+1 Punkte, letzter = erster)."""
    idx = (np.arange(len(ring) + 1) + start) % len(ring)
    return ring[idx]


def _raster_fill(core: Polygon, spacing: float, angle: float, z: float) -> list[np.ndarray]:
    if core is None or core.is_empty:
        return []
    c = core.centroid
    rotated = affinity.rotate(core, -angle, origin=c)
    minx, miny, maxx, maxy = rotated.bounds
    lines = []
    y = miny + spacing / 2.0
    flip = False
    while y < maxy:
        seg = rotated.intersection(LineString([(minx - 1, y), (maxx + 1, y)]))
        parts = [seg] if seg.geom_type == "LineString" else list(getattr(seg, "geoms", []))
        parts = [p for p in parts if p.geom_type == "LineString" and p.length > 0.2]
        parts.sort(key=lambda p: p.coords[0][0])
        for p in parts:
            back = affinity.rotate(p, angle, origin=c)
            xy = np.asarray(back.coords)
            if flip:
                xy = xy[::-1]
            lines.append(np.column_stack([xy, np.full(len(xy), z)]))
        flip = not flip
        y += spacing
    return lines


def plan_multivase(slices: list[SliceRings], s: MultiVaseSettings, info: dict) -> MultiVasePlan:
    plan = MultiVasePlan(info=dict(info))
    moves = plan.moves
    m = len(slices[0].walls[0])
    h = s.layer_height
    ds = np.mean(np.linalg.norm(np.diff(slices[0].walls[0], axis=0), axis=1))
    shift = int(round(s.transition_length / max(ds, _EPS))) if s.walls > 1 else 0
    flat_layers = max(1, s.bottom_layers)
    flat_layers = min(flat_layers, len(slices) - 1)
    spacing = s.bottom_spacing or 0.9 * s.line_width

    def flat_cycle(k: int):
        sl = slices[k]
        gap = s.first_layer_height if k == 0 else h
        feed = s.first_layer_speed if k == 0 else s.print_speed
        last = None
        for w, ring in enumerate(sl.walls):
            start = (w * shift) % m
            pts = _lap(ring, start)
            pts3 = np.column_stack([pts, np.full(len(pts), sl.z)])
            if last is not None:
                moves.append(Move("uebergang", np.vstack([last, pts3[0]]),
                                  np.array([gap]), feed, k))
            moves.append(Move("wand1" if w == 0 else "wand", pts3,
                              np.full(len(pts3) - 1, gap), feed, k))
            last = pts3[-1]
        if k < s.bottom_layers:
            for line in _raster_fill(sl.core, spacing, 45.0 if k % 2 == 0 else -45.0, sl.z):
                moves.append(Move("leer", np.vstack([last, line[0]]), None, s.travel_speed, k))
                moves.append(Move("boden", line, np.full(len(line) - 1, gap), feed, k))
                last = line[-1]
        # zum Start von Wand 1 des nächsten Umlaufs: nächste flache Schicht
        # (Index 0 auf deren Höhe) oder erster Helix-Umlauf (Index 0 auf sl.z)
        if k + 1 < flat_layers:
            nxt = slices[k + 1].walls[0][0]
            target = [nxt[0], nxt[1], slices[k + 1].z]
        else:
            nxt = sl.walls[0][0]
            target = [nxt[0], nxt[1], sl.z]
        moves.append(Move("leer", np.vstack([last, target]), None, s.travel_speed, k))

    for k in range(flat_layers):
        flat_cycle(k)

    # Spiralteil
    t = np.arange(m + 1) / m
    for k in range(flat_layers, len(slices)):
        lower, upper = slices[k - 1], slices[k]
        z0, z1 = lower.z, upper.z
        # Wand 1: Helix von z0 nach z1, XY zwischen den Schnittkonturen gemischt
        ring_lo = _lap(lower.walls[0], 0)
        ring_hi = _lap(upper.walls[0], 0)
        xy = (1.0 - t)[:, None] * ring_lo + t[:, None] * ring_hi
        z = z0 + t * (z1 - z0)
        pts = np.column_stack([xy, z])
        if k == flat_layers:
            # Keil: Vorgänger ist die flache Schicht auf z0 -> Dicke wächst 0..h
            mid = 0.5 * (z[1:] + z[:-1])
            gaps = np.maximum(mid - z0, 0.0)
        else:
            gaps = np.full(m, z1 - z0)
        moves.append(Move("wand1", pts, gaps, s.print_speed, k))
        last = pts[-1]
        for w in range(1, s.walls):
            ring = _lap(upper.walls[w], (w * shift) % m)
            pts_w = np.column_stack([ring, np.full(len(ring), z1)])
            moves.append(Move("uebergang", np.vstack([last, pts_w[0]]), np.array([z1 - z0]),
                              s.print_speed, k))
            moves.append(Move("wand", pts_w, np.full(len(pts_w) - 1, z1 - z0), s.print_speed, k))
            last = pts_w[-1]
        if k + 1 < len(slices):
            nxt = slices[k + 1].walls[0][0]
            # Ende von Wand 1 dieses Umlaufs = Start des nächsten (gleicher Index 0)
            target = np.array([upper.walls[0][0][0], upper.walls[0][0][1], z1])
            if s.walls > 1:
                moves.append(Move("leer", np.vstack([last, target]), None, s.travel_speed, k))
        else:
            if s.top_taper:
                ring = _lap(upper.walls[0], 0)
                target = np.array([ring[0][0], ring[0][1], z1])
                if s.walls > 1:
                    moves.append(Move("leer", np.vstack([last, target]), None, s.travel_speed, k))
                pts_t = np.column_stack([ring, np.full(len(ring), z1)])
                mid_t = 0.5 * (t[1:] + t[:-1])
                moves.append(Move("abschluss", pts_t, (z1 - z0) * (1.0 - mid_t), s.print_speed, k))
    plan.info["flat_layers"] = flat_layers
    plan.info["spiral_cycles"] = len(slices) - flat_layers
    plan.info["transition_shift_samples"] = shift
    return plan


def check_monotonic_z(plan: MultiVasePlan, start_cycle: int) -> float:
    """Größter Z-Rückgang (mm) im Spiralteil; 0 bedeutet streng nicht fallend."""
    worst = 0.0
    current = -np.inf
    for mv in plan.moves:
        if mv.cycle < start_cycle:
            continue
        z = mv.points[:, 2]
        drop = current - float(z.min())
        worst = max(worst, drop)
        worst = max(worst, float(np.max(np.maximum.accumulate(z) - z)))
        current = max(current, float(z.max()))
    return max(worst, 0.0)


# --------------------------------------------------------------------------
# G-Code
# --------------------------------------------------------------------------
def _fmt(v: float) -> str:
    return f"{float(v):.4f}".rstrip("0").rstrip(".")


def export_gcode(plan: MultiVasePlan, s: MultiVaseSettings, output: Path,
                 offset=(0.0, 0.0, 0.0), build_volume=A250_BUILD_VOLUME) -> dict:
    offset = np.asarray(offset, dtype=float)
    all_pts = np.vstack([mv.points for mv in plan.moves]) + offset
    low, high = all_pts.min(axis=0), all_pts.max(axis=0)
    high_lift = high.copy(); high_lift[2] += s.end_z_lift
    for i, axis in enumerate("XYZ"):
        if low[i] < -1e-6 or high_lift[i] > build_volume[i] + 1e-6:
            raise ValueError(f"Werkzeugweg außerhalb des A250-Bauraums: {axis} "
                             f"{low[i]:.2f}..{high_lift[i]:.2f} mm (erlaubt 0..{build_volume[i]:.0f}).")
    filament_area = math.pi * (s.filament_diameter / 2.0) ** 2
    fan_pwm = int(round(255 * s.fan_percent / 100))
    lines = [f"; MultiSpiralSlicer {VERSION} - Multi-Vase (mehrwandiger Vasenmodus) - Snapmaker A250",
             f"; Wände={s.walls} Linienbreite={s.line_width} Schichthöhe={s.layer_height} "
             f"Bodenschichten={s.bottom_layers}",
             "; Wand 1 = durchgehende Helix (keine Z-Naht), innere Wände flach je Umlauf",
             f"; Bett {s.bed_temperature:.0f} C | Düse {s.nozzle_temperature:.0f} C",
             "G21 ; Millimeter", "G90 ; absolute XYZ", "M82 ; absolute E",
             "M107 ; Lüfter aus beim Aufheizen", "G28 ; Homing",
             f"M140 S{_fmt(s.bed_temperature)}", f"M104 S{_fmt(s.nozzle_temperature)}",
             f"M190 S{_fmt(s.bed_temperature)}", f"M109 S{_fmt(s.nozzle_temperature)}",
             "G92 E0"]
    e = 0.0
    retracted = False
    pos = None
    fan_on = False
    extrude_moves = travel_moves = 0
    travel_len = extrude_len = 0.0
    time_s = 0.0
    current_cycle = -1
    for mv in plan.moves:
        pts = mv.points + offset
        if mv.cycle != current_cycle:
            current_cycle = mv.cycle
            lines.append(f";LAYER:{current_cycle}")
            if not fan_on and fan_pwm and current_cycle >= s.fan_start_layer - 1:
                lines.append(f"M106 S{fan_pwm} ; Bauteillüfter")
                fan_on = True
        if pos is None:
            lines.append(f"G0 Z{_fmt(pts[0][2] + 2.0)} F{_fmt(s.travel_speed)}")
            lines.append(f"G0 X{_fmt(pts[0][0])} Y{_fmt(pts[0][1])} F{_fmt(s.travel_speed)}")
            lines.append(f"G0 Z{_fmt(pts[0][2])} F{_fmt(s.travel_speed)} ; Start")
            pos = pts[0]
        if mv.gaps is None:
            dist = float(np.linalg.norm(pts[-1] - pts[0]))
            if dist < 1e-6:
                continue
            need_retract = s.retract_length > 0 and dist >= s.retract_min_travel
            if need_retract and not retracted:
                e -= s.retract_length
                lines.append(f"G1 E{_fmt(e)} F{_fmt(s.retract_speed)} ; Retract")
                retracted = True
            p = pts[-1]
            lines.append(f"G0 X{_fmt(p[0])} Y{_fmt(p[1])} Z{_fmt(p[2])} F{_fmt(s.travel_speed)}")
            travel_moves += 1
            travel_len += dist
            time_s += dist / (s.travel_speed / 60.0)
            pos = p
            continue
        if np.linalg.norm(pts[0] - pos) > 1e-4:
            dist = float(np.linalg.norm(pts[0] - pos))
            lines.append(f"G0 X{_fmt(pts[0][0])} Y{_fmt(pts[0][1])} Z{_fmt(pts[0][2])} F{_fmt(s.travel_speed)}")
            travel_moves += 1
            travel_len += dist
        if retracted:
            e += s.retract_length
            lines.append(f"G1 E{_fmt(e)} F{_fmt(s.retract_speed)} ; Unretract")
            retracted = False
        seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        de = seg * s.line_width * mv.gaps * s.flow / filament_area
        lines.append(f"G1 F{_fmt(mv.feed)} ; {mv.kind}")
        for p, d, l in zip(pts[1:], de, seg):
            if l < 1e-6:
                continue
            e += float(d)
            lines.append(f"G1 X{_fmt(p[0])} Y{_fmt(p[1])} Z{_fmt(p[2])} E{e:.5f}")
            extrude_moves += 1
        extrude_len += float(seg.sum())
        time_s += float(seg.sum()) / (mv.feed / 60.0)
        pos = pts[-1]
    if s.retract_length > 0:
        e -= s.retract_length
        lines.append(f"G1 E{_fmt(e)} F{_fmt(s.retract_speed)} ; Retract")
    if s.end_z_lift > 0:
        lines.append(f"G0 Z{_fmt(pos[2] + s.end_z_lift)} F{_fmt(s.travel_speed)} ; Düse anheben")
    lines += ["M400", "G92 E0", "M104 S0", "M140 S0", "M107", "M84",
              "; ENDE MultiSpiralSlicer Multi-Vase"]
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    validation = validate_gcode_file(output, build_volume)
    if not validation["ok"]:
        raise ValueError("G-Code-Validierung fehlgeschlagen: " + "; ".join(validation["errors"][:5]))
    return {"path": str(output), "lines": len(lines), "extrusion_moves": extrude_moves,
            "travel_moves": travel_moves, "filament_mm": e + s.retract_length,
            "extrusion_length_mm": extrude_len, "travel_length_mm": travel_len,
            "time_min": time_s / 60.0, "min_xyz": low.tolist(), "max_xyz": high.tolist(),
            "validation": validation}


# --------------------------------------------------------------------------
# Vorschau
# --------------------------------------------------------------------------
def write_preview(plan: MultiVasePlan, output: Path, offset=(0.0, 0.0, 0.0)):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(14, 7))
    ax3 = fig.add_subplot(1, 2, 1, projection="3d")
    ax2 = fig.add_subplot(1, 2, 2)
    colors = {"wand1": "#1f77b4", "wand": "#ff7f0e", "uebergang": "#2ca02c",
              "boden": "#9467bd", "abschluss": "#d62728"}
    cycles = sorted({mv.cycle for mv in plan.moves})
    step = max(1, len(cycles) // 60)
    shown = set(cycles[::step]) | {cycles[-1]}
    for mv in plan.moves:
        if mv.gaps is None or mv.cycle not in shown:
            continue
        p = mv.points + np.asarray(offset)
        sub = p[:: max(1, len(p) // 400)] if len(p) > 800 else p
        ax3.plot(sub[:, 0], sub[:, 1], sub[:, 2], color=colors.get(mv.kind, "k"), lw=0.4)
    # Detailansicht: X-Z-Schnitt durch ein schmales Band um die Startstelle
    ref = plan.moves[0].points[0] + np.asarray(offset)
    last = set(cycles[-min(10, len(cycles)):])
    for mv in plan.moves:
        if mv.gaps is None or mv.cycle not in last:
            continue
        p = mv.points + np.asarray(offset)
        band = p[np.abs(p[:, 1] - ref[1]) < 0.6]
        if len(band):
            ax2.scatter(band[:, 0], band[:, 2], s=6, color=colors.get(mv.kind, "grey"))
    span = 1.5 + 0.4 * 10
    ax2.set_xlim(ref[0] - span, ref[0] + 1.0)
    ax3.set_title("Multi-Vase-Werkzeugweg (blau: Außenhelix, orange: Innenwände)")
    ax3.set_xlabel("X"); ax3.set_ylabel("Y"); ax3.set_zlabel("Z")
    ax2.set_title("X-Z-Schnitt an der Startstelle, letzte 10 Umläufe")
    ax2.set_xlabel("X [mm]"); ax2.set_ylabel("Z [mm]"); ax2.grid(alpha=.3)
    fig.tight_layout()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=130)
    plt.close(fig)


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def build_parser():
    p = argparse.ArgumentParser(
        prog="python -m multispiral_slicer --multi-vase",
        description="Mehrwandiger Vasenmodus: Außenwand als nahtlose Helix, Innenwände verschachtelt.")
    p.add_argument("stl", type=Path)
    p.add_argument("--multi-vase", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--walls", type=int, default=3, help="Anzahl Wände (1..10), Standard 3.")
    p.add_argument("--line-width", type=float, default=0.4)
    p.add_argument("--layer-height", type=float, default=0.2)
    p.add_argument("--first-layer-height", type=float, default=0.2)
    p.add_argument("--bottom-layers", type=int, default=0, help="Massive Bodenschichten (0 = offener Boden).")
    p.add_argument("--bottom-spacing", type=float, default=None, help="Linienabstand Boden (Standard 0.9x Linienbreite).")
    p.add_argument("--filament-diameter", type=float, default=1.75)
    p.add_argument("--flow-multiplier", type=float, default=1.0)
    p.add_argument("--segment-length", type=float, default=0.4, help="Punktabstand entlang der Wand in mm.")
    p.add_argument("--transition-length", type=float, default=0.8,
                   help="Versatz der Innenwand-Starts entlang der Kontur in mm.")
    p.add_argument("--start-angle", type=float, default=0.0, help="Richtung der Startstelle in Grad (0 = +X).")
    p.add_argument("--min-area-ratio", type=float, default=0.5,
                   help="Abbruch, wenn die Hauptkontur von einer Schicht zur nächsten unter diesen Anteil schrumpft.")
    p.add_argument("--max-height", type=float, default=None, help="Nur bis zu dieser Höhe über Modellboden drucken.")
    p.add_argument("--gap-tolerance", type=float, default=0.3,
                   help="Kleine Konturspalte (Mesh-Nähte) bis zu dieser Breite automatisch schließen, mm.")
    p.add_argument("--bridge-openings", type=float, default=0.0,
                   help="Öffnungen in der Wand (z. B. Lufteinlass) bis zu dieser Breite gerade überbrücken, mm. 0 = aus.")
    p.add_argument("--max-overhang-angle", type=float, default=0.0,
                   help="Einwärts-Stufen der Außenkontur auf diesen Winkel (Grad ab Senkrechte) begrenzen; 0 = aus, typisch 45.")
    p.add_argument("--fill-missing-layers", type=float, default=0.0,
                   help="Höhenbänder ohne geschlossene Kontur bis zu dieser Höhe (mm) aus den Nachbarschichten interpolieren; 0 = aus.")
    p.add_argument("--sleeve", choices=["none", "top", "bottom"], default="none",
                   help="Steck-/Klebemanschette: none, top (oben) oder bottom (unten, Segment wird angehoben).")
    p.add_argument("--sleeve-height", type=float, default=5.0, help="Manschettenhöhe in mm.")
    p.add_argument("--sleeve-clearance", type=float, default=0.5, help="Radiales Spiel je Seite in mm.")
    p.add_argument("--sleeve-angle", type=float, default=45.0,
                   help="Neigung der Schulter zwischen Segment und Manschette in Grad ab Senkrechte.")
    p.add_argument("--no-top-taper", action="store_true", help="Keinen auslaufenden Abschlussring drucken.")
    p.add_argument("--print-speed", type=float, default=30.0, help="Druckgeschwindigkeit mm/s.")
    p.add_argument("--first-layer-speed", type=float, default=20.0, help="Erste Schicht mm/s.")
    p.add_argument("--travel-speed", type=float, default=100.0, help="Leerfahrt mm/s.")
    p.add_argument("--retract-length", type=float, default=0.8)
    p.add_argument("--nozzle-temperature", type=float, default=205.0)
    p.add_argument("--bed-temperature", type=float, default=55.0)
    p.add_argument("--fan-percent", type=int, default=100)
    p.add_argument("--gcode-output", type=Path, default=None,
                   help="Ziel-G-Code (Standard: output/<modell>_multivase.gcode).")
    p.add_argument("--gcode-origin", type=float, nargs=3, default=None, metavar=("X", "Y", "Z"),
                   help="Fester XYZ-Offset. Ohne Angabe: Modell mittig auf das A250-Bett, Z-min = 0.")
    p.add_argument("--preview", type=Path, default=None, help="Vorschau-PNG (Standard neben dem G-Code).")
    return p


def run(args) -> dict:
    s = MultiVaseSettings(
        walls=args.walls, line_width=args.line_width, layer_height=args.layer_height,
        first_layer_height=args.first_layer_height, bottom_layers=args.bottom_layers,
        bottom_spacing=args.bottom_spacing, filament_diameter=args.filament_diameter,
        flow=args.flow_multiplier, segment_length=args.segment_length,
        transition_length=args.transition_length, start_angle_deg=args.start_angle,
        min_area_ratio=args.min_area_ratio, max_height=args.max_height,
        gap_tolerance=args.gap_tolerance, max_overhang_angle=args.max_overhang_angle,
        fill_missing_mm=args.fill_missing_layers, sleeve_position=args.sleeve,
        sleeve_height=args.sleeve_height, sleeve_clearance=args.sleeve_clearance,
        sleeve_angle=args.sleeve_angle, bridge_openings=args.bridge_openings,
        top_taper=not args.no_top_taper, print_speed=args.print_speed * 60,
        first_layer_speed=args.first_layer_speed * 60, travel_speed=args.travel_speed * 60,
        retract_length=args.retract_length, nozzle_temperature=args.nozzle_temperature,
        bed_temperature=args.bed_temperature, fan_percent=args.fan_percent)
    s.validate()
    mesh = load_mesh(args.stl)
    slices, info = build_slices(mesh, s)
    plan = plan_multivase(slices, s, info)
    drop = check_monotonic_z(plan, plan.info["flat_layers"])
    if drop > 1e-6:
        raise ValueError(f"Interner Fehler: Düse würde im Spiralteil um {drop:.3f} mm absinken.")
    if args.gcode_origin is None:
        b = mesh.bounds
        offset = (A250_BED_CENTER[0] - (b[0, 0] + b[1, 0]) / 2.0,
                  A250_BED_CENTER[1] - (b[0, 1] + b[1, 1]) / 2.0,
                  -b[0, 2])
    else:
        offset = tuple(args.gcode_origin)
    out = args.gcode_output or Path("output") / f"{args.stl.stem}_multivase.gcode"
    result = export_gcode(plan, s, out, offset)
    preview = args.preview or Path(out).with_name(Path(out).stem + "_preview.png")
    write_preview(plan, preview, offset)
    i = plan.info
    report = [
        f"MultiSpiralSlicer {VERSION} - Multi-Vase-Bericht",
        f"Modell: {args.stl}",
        f"Wände: {s.walls} x {s.line_width} mm | Schichthöhe {s.layer_height} mm | erste Schicht {s.first_layer_height} mm",
        f"Modellhöhe: {i['model_height']:.2f} mm | gedruckt bis: {i['z_top_printed'] - i['z_bottom']:.2f} mm",
        f"Ende des Spiralteils: {i['stop_reason']}",
        f"Flache Startschichten: {i['flat_layers']} (davon Boden: {s.bottom_layers}) | Spiralumläufe: {i['spiral_cycles']}",
        f"Stützpunkte je Umlauf: {i['samples_per_lap']} | Versatz Innenwand-Start: {i['transition_shift_samples']} Punkte",
        f"Größter XY-Versatz der Außenwand zwischen zwei Schichten: {i['max_xy_step_mm']:.3f} mm"
        + (f" bei Z={i['max_xy_step_z']:.2f} mm" if i['max_xy_step_z'] is not None else ""),
        f"Ignorierte Nebeninseln (max. je Schnitt): {i['ignored_islands_max']} | abgetrennte Offset-Teile: {i['split_insets']}",
        f"Konturreparatur: {i['bridges']} Brücken, größte {i['max_bridge_mm']:.2f} mm"
        + (f"; WICHTIG: {i['openings_closed']} Öffnungsquerschnitte > 0,5 mm zugedruckt bei Z="
           f"{i['openings_z'][0]:.1f}..{i['openings_z'][1]:.1f} mm (nachträglich öffnen)" if i['openings_closed'] else ""),
        (f"Interpolierte Schichten: {i['interpolated_layers']} in "
         + ", ".join(f"Z={a:.1f}..{b:.1f} mm" for a, b in i['interpolated_ranges'])
         + " (dort hat das Modell keine geschlossene Außenwand - Form prüfen)"
         if i.get('interpolated_layers') else "Interpolierte Schichten: keine"),
        (f"Manschette {'oben' if i['sleeve']['position'] == 'top' else 'unten'}: {i['sleeve']['height_mm']:.1f} mm hoch, "
         f"Einzug {i['sleeve']['inset_mm']:.2f} mm (Wände + Spiel), Schulter {i['sleeve']['shoulder_height_mm']:.1f} mm"
         + (" - Segment um Manschette + Schulter angehoben" if i['sleeve']['position'] == 'bottom' else "")
         if i.get('sleeve') else "Manschette: keine"),
        (f"Überhang-Rampe: {i['ramp_layers']} Schichten ergänzt (Z={min(i['ramp_z']):.1f}..{max(i['ramp_z']):.1f} mm)"
         if i.get('ramp_layers') else "Überhang-Rampe: keine Schicht verändert"),
        f"Z-Monotonie im Spiralteil: OK (maximaler Rückgang {drop:.4f} mm)",
        f"G-Code: {result['path']} | Zeilen {result['lines']} | Extrusionsbewegungen {result['extrusion_moves']} | Leerfahrten {result['travel_moves']}",
        f"Filament: {result['filament_mm'] / 1000:.2f} m | Druckzeit (grob, ohne Beschleunigung): {result['time_min']:.0f} min",
        f"Offset: X{offset[0]:+.2f} Y{offset[1]:+.2f} Z{offset[2]:+.2f} | Maschinenbereich "
        f"{np.round(result['min_xyz'], 2).tolist()} .. {np.round(result['max_xyz'], 2).tolist()}",
        f"Statische G-Code-Prüfung: {'OK' if result['validation']['ok'] else 'FEHLER'}",
        f"Vorschau: {preview}",
        "Hinweis: Vor dem ersten Druck in Luban prüfen (Lage, Schichtvorschau) und den Druck beobachten.",
    ]
    if i["max_xy_step_mm"] > 0.6 * s.line_width:
        report.insert(8, f"WARNUNG: Wandversatz > 60 % der Linienbreite - steiler Überhang möglich.")
    report_path = Path(out).with_suffix(".report.txt")
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    return {"result": result, "plan": plan, "report": report_path, "offset": offset}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except (ValueError, FileNotFoundError) as exc:
        print(f"FEHLER: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
