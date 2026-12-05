"""Snapmaker A250 Marlin-compatible G-code export and static validation.

Uses standard homing, bed/nozzle heating, fan, retract and shutdown commands.
No undocumented proprietary macro, purge-line coordinate or bed-mesh command
is guessed; firmware and machine setup must be verified before printing.
"""
from __future__ import annotations
from pathlib import Path
import math
import numpy as np


def _fmt(value: float) -> str:
    return f"{float(value):.4f}".rstrip("0").rstrip(".")


def validate_machine_bounds(plan: dict, build_volume=(230.0, 250.0, 235.0),
                             origin=(0.0, 0.0, 0.0)) -> dict:
    volume = np.asarray(build_volume, dtype=float)
    offset = np.asarray(origin, dtype=float)
    if volume.shape != (3,) or offset.shape != (3,) or not np.isfinite(volume).all() or not np.isfinite(offset).all() or np.any(volume <= 0):
        raise ValueError("Maschinenvolumen und Ursprung müssen gültige XYZ-Werte sein.")
    all_points = [np.asarray(step["points"], dtype=float) for step in plan.get("steps", [])]
    if not all_points:
        raise ValueError("Werkzeugweg enthält keine Bahnen.")
    points = np.vstack(all_points) + offset
    low, high = points.min(axis=0), points.max(axis=0)
    violations = []
    axes = "XYZ"
    for i, axis in enumerate(axes):
        if low[i] < -1e-6 or high[i] > volume[i] + 1e-6:
            violations.append(f"{axis}: {low[i]:.3f}..{high[i]:.3f} mm ausserhalb 0..{volume[i]:.3f} mm")
    return {"ok": not violations, "minimum_xyz": low.tolist(), "maximum_xyz": high.tolist(),
            "build_volume_mm": volume.tolist(), "violations": violations}


def validate_gcode_file(path: Path, build_volume=(230.0, 250.0, 235.0)) -> dict:
    """Statically parse a Marlin-style file and validate modal XYZ/E motion.

    This is a syntax/modal/bounds check, not firmware emulation or collision
    detection. Only the deliberately small command subset emitted here is
    accepted so unexpected machine commands cannot pass unnoticed.
    """
    path = Path(path)
    volume = np.asarray(build_volume, dtype=float)
    if volume.shape != (3,) or not np.isfinite(volume).all() or np.any(volume <= 0):
        raise ValueError("Maschinenvolumen muss aus drei positiven XYZ-Werten bestehen.")
    xyz = np.zeros(3, dtype=float)
    e_position = 0.0
    absolute_xyz = True
    absolute_e = True
    feed = None
    moves = extrusion_moves = travel_moves = retracts = unretracts = 0
    min_xyz = np.full(3, np.inf)
    max_xyz = np.full(3, -np.inf)
    errors = []
    allowed = {"G0", "G1", "G21", "G28", "G90", "G91", "M82", "M83", "G92",
               "M104", "M109", "M140", "M190", "M106", "M107", "M400", "M84"}
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        code = raw.split(";", 1)[0].strip()
        if not code:
            continue
        tokens = code.split()
        command = tokens[0].upper()
        if command not in allowed:
            errors.append(f"Zeile {line_no}: nicht unterstützter Befehl {command}")
            continue
        if command in {"G21", "M104", "M109", "M140", "M190", "M106", "M107", "M400", "M84"}:
            continue
        if command == "G28":
            xyz[:] = 0.0
            continue
        if command == "G90":
            absolute_xyz = True
            continue
        if command == "G91":
            absolute_xyz = False
            continue
        if command == "M82":
            absolute_e = True
            continue
        if command == "M83":
            absolute_e = False
            continue
        values = {}
        malformed = False
        for token in tokens[1:]:
            if len(token) < 2 or token[0].upper() not in "XYZEF":
                errors.append(f"Zeile {line_no}: ungültiges Wort {token}")
                malformed = True
                continue
            key = token[0].upper()
            try:
                value = float(token[1:])
                if not math.isfinite(value):
                    raise ValueError
            except ValueError:
                errors.append(f"Zeile {line_no}: ungültiger Zahlenwert {token}")
                malformed = True
                continue
            values[key] = value
        if malformed:
            continue
        if "F" in values:
            if values["F"] <= 0:
                errors.append(f"Zeile {line_no}: Vorschub F muss positiv sein")
            else:
                feed = values["F"]
        if command == "G92":
            if "E" in values:
                e_position = values["E"]
            if any(axis in values for axis in "XYZ"):
                for i, axis in enumerate("XYZ"):
                    if axis in values:
                        xyz[i] = values[axis]
            continue
        if command not in ("G0", "G1"):
            continue
        if feed is None:
            errors.append(f"Zeile {line_no}: Bewegung ohne zuvor gesetzten Vorschub")
        old_xyz = xyz.copy()
        for i, axis in enumerate("XYZ"):
            if axis in values:
                xyz[i] = values[axis] if absolute_xyz else xyz[i] + values[axis]
        delta_xyz = float(np.linalg.norm(xyz - old_xyz))
        delta_e = 0.0
        if "E" in values:
            new_e = values["E"] if absolute_e else e_position + values["E"]
            delta_e = new_e - e_position
            e_position = new_e
        if delta_e < -1e-9:
            retracts += 1
        elif delta_e > 1e-9 and delta_xyz <= 1e-9:
            unretracts += 1
        elif delta_xyz > 1e-9 and delta_e > 1e-9:
            extrusion_moves += 1
        elif delta_xyz > 1e-9:
            travel_moves += 1
        if delta_xyz > 1e-9 or abs(delta_e) > 1e-9:
            moves += 1
        min_xyz = np.minimum(min_xyz, xyz)
        max_xyz = np.maximum(max_xyz, xyz)
        for i, axis in enumerate("XYZ"):
            if xyz[i] < -1e-6 or xyz[i] > volume[i] + 1e-6:
                errors.append(f"Zeile {line_no}: {axis}={xyz[i]:.3f} mm ausserhalb 0..{volume[i]:.3f} mm")
    if moves == 0:
        errors.append("Keine Bewegungs- oder Extrusionsbefehle gefunden.")
    if not np.isfinite(min_xyz).all():
        min_xyz = max_xyz = np.zeros(3, dtype=float)
    return {"ok": not errors, "errors": errors, "lines": len(path.read_text(encoding="utf-8").splitlines()),
            "motion_commands": moves, "extrusion_moves": extrusion_moves,
            "travel_moves": travel_moves, "retract_commands": retracts,
            "unretract_commands": unretracts, "final_xyz_mm": xyz.tolist(),
            "minimum_xyz_mm": min_xyz.tolist(), "maximum_xyz_mm": max_xyz.tolist(),
            "final_e_mm": e_position, "last_feed_mm_min": feed,
            "absolute_xyz": absolute_xyz, "absolute_extrusion": absolute_e}


def export_marlin_gcode(plan: dict, output: Path, *, build_volume=(230.0, 250.0, 235.0),
                        origin=(0.0, 0.0, 0.0), travel_speed=6000.0,
                        print_speed=1800.0, retract_length=0.8,
                        retract_speed=1800.0, z_hop=0.0,
                        absolute_extrusion=True, bed_temperature=55.0,
                        nozzle_temperature=205.0, fan_percent=100,
                        disable_motors_at_end=True) -> dict:
    """Write a complete Marlin-style print file for the configured A250 profile.

    Temperatures are degrees C; speeds are mm/min. Startup homes the machine,
    heats and waits for bed/nozzle, then runs the toolpath. Shutdown waits for
    motion completion and turns heaters/fan off. No speculative purge/park move
    is emitted because those coordinates depend on the physical machine setup.
    """
    vals = np.asarray([travel_speed, print_speed, retract_length, retract_speed, z_hop,
                       bed_temperature, nozzle_temperature, fan_percent], dtype=float)
    if (not np.isfinite(vals).all() or travel_speed <= 0 or print_speed <= 0 or
            retract_speed <= 0 or retract_length < 0 or z_hop < 0 or
            not 0 <= bed_temperature <= 120 or not 0 <= nozzle_temperature <= 300 or
            not 0 <= fan_percent <= 100):
        raise ValueError("Ungültige Druckparameter: Geschwindigkeiten > 0, Retraktion/Z-Hop >= 0, Temperaturen 0..120/300 C, Lüfter 0..100 %.")
    bounds = validate_machine_bounds(plan, build_volume, origin)
    if not bounds["ok"]:
        raise ValueError("Werkzeugweg ausserhalb des Snapmaker-Bauraums: " + "; ".join(bounds["violations"]))
    offset = np.asarray(origin, dtype=float)
    fan_pwm = int(round(255.0 * fan_percent / 100.0))
    lines = ["; MultiSpiralSlicer 2.6.0 - Snapmaker A250 - PLA",
             "; A250-Profil: Bauraum 230x250x235 mm; Standard-Marlin-Befehle",
             "; Kein Bed-Mesh und keine Purge-Line (Koordinaten nicht konfiguriert)",
             f"; Bett {bed_temperature:.1f} C | Düse {nozzle_temperature:.1f} C",
             "; Vollstaendiger Marlin-Start-/Druck-/Endablauf; Firmware-Kompatibilitaet vor Druck pruefen.",
             "G21 ; Millimeter", "G90 ; absolute XYZ", "M82" if absolute_extrusion else "M83",
             "M107 ; Bauteilluefter aus waehrend Aufheizen",
             "G28 ; Alle Achsen homen",
             f"M140 S{_fmt(bed_temperature)} ; Heizbett einschalten",
             f"M104 S{_fmt(nozzle_temperature)} ; Duese aufheizen",
             f"M190 S{_fmt(bed_temperature)} ; Auf Heizbett warten",
             f"M109 S{_fmt(nozzle_temperature)} ; Auf Duese warten",
             "G92 E0 ; Extruder nullen",
             (f"M106 S{fan_pwm} ; Bauteilluefter" if fan_pwm else "M107 ; Bauteilluefter aus")]
    e_position = 0.0
    retracted = False
    current_xyz = None
    move_count = 0
    travel_count = 0
    for step in plan["steps"]:
        points = np.asarray(step["points"], dtype=float) + offset
        start = points[0]
        if current_xyz is not None and np.linalg.norm(start[:2] - current_xyz[:2]) > 1e-6:
            if retract_length > 0 and not retracted:
                if absolute_extrusion:
                    e_position -= retract_length
                    lines.append(f"G1 E{_fmt(e_position)} F{_fmt(retract_speed)} ; Retract")
                else:
                    lines.append(f"G1 E-{_fmt(retract_length)} F{_fmt(retract_speed)} ; Retract")
                retracted = True
            if z_hop > 0:
                hop_z = max(float(current_xyz[2]), float(start[2])) + z_hop
                if hop_z > float(build_volume[2]) + 1e-6:
                    raise ValueError("Z-Hop überschreitet den Z-Bauraum.")
                lines.append(f"G0 Z{_fmt(hop_z)} F{_fmt(travel_speed)} ; Z-Hop")
            lines.append(f"G0 X{_fmt(start[0])} Y{_fmt(start[1])} F{_fmt(travel_speed)} ; Travel")
            travel_count += 1
            if z_hop > 0:
                lines.append(f"G0 Z{_fmt(start[2])} F{_fmt(travel_speed)} ; Z-Hop zurueck")
        else:
            lines.append(f"G0 X{_fmt(start[0])} Y{_fmt(start[1])} Z{_fmt(start[2])} F{_fmt(travel_speed)} ; Bahnstart")
        if retracted:
            if absolute_extrusion:
                e_position += retract_length
                lines.append(f"G1 E{_fmt(e_position)} F{_fmt(retract_speed)} ; Unretract")
            else:
                lines.append(f"G1 E{_fmt(retract_length)} F{_fmt(retract_speed)} ; Unretract")
            retracted = False
        segment_lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
        bead_area = float(plan["bead_cross_section_mm2"])
        filament_area = float(plan["filament_area_mm2"])
        for point, length in zip(points[1:], segment_lengths):
            delta = float(length * bead_area / filament_area)
            if absolute_extrusion:
                e_position += delta
                e_word = f" E{_fmt(e_position)}"
            else:
                e_word = f" E{_fmt(delta)}"
            lines.append(f"G1 X{_fmt(point[0])} Y{_fmt(point[1])} Z{_fmt(point[2])}{e_word} F{_fmt(print_speed)}")
            move_count += 1
        current_xyz = points[-1]
    lines += ["M400 ; Alle Bewegungen abschliessen",
              "G92 E0 ; Extruderposition zuruecksetzen",
              "M104 S0 ; Duese ausschalten",
              "M140 S0 ; Heizbett ausschalten",
              "M107 ; Bauteilluefter ausschalten"]
    if disable_motors_at_end:
        lines.append("M84 ; Motoren freigeben")
    lines.append("; ENDE MultiSpiralSlicer-Druckauftrag")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    validation = validate_gcode_file(output, build_volume)
    if not validation["ok"]:
        raise ValueError("G-Code-Validierung fehlgeschlagen: " + "; ".join(validation["errors"]))
    return {"path": str(output), "gcode_lines": len(lines), "extrusion_moves": move_count,
            "travel_moves": travel_count, "final_e_mm": e_position,
            "bounds": bounds, "absolute_extrusion": bool(absolute_extrusion),
            "retract_length_mm": float(retract_length), "z_hop_mm": float(z_hop),
            "bed_temperature_c": float(bed_temperature), "nozzle_temperature_c": float(nozzle_temperature),
            "fan_percent": int(fan_percent), "validation": validation}
