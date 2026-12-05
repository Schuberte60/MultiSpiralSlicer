import tempfile
import unittest
from pathlib import Path

import numpy as np
import trimesh

from multispiral_slicer.multivase import (MultiVaseSettings, build_slices, plan_multivase,
                                          check_monotonic_z, export_gcode, _cyclic_align)


def _cylinder(height=6.0, radius=15.0):
    mesh = trimesh.creation.cylinder(radius=radius, height=height, sections=96)
    mesh.apply_translation([0, 0, height / 2.0])
    return mesh


class MultiVaseTests(unittest.TestCase):
    def setUp(self):
        self.s = MultiVaseSettings(walls=3, segment_length=0.8)
        self.slices, self.info = build_slices(_cylinder(), self.s)
        self.plan = plan_multivase(self.slices, self.s, self.info)

    def test_cyclic_align_recovers_shift(self):
        a = np.random.default_rng(1).random((40, 2))
        self.assertTrue(np.allclose(_cyclic_align(a, np.roll(a, 11, axis=0)), a))

    def test_layer_count_and_wall_spacing(self):
        self.assertEqual(len(self.slices), 30)
        rings = self.slices[10].walls
        radii = [float(np.mean(np.linalg.norm(r, axis=1))) for r in rings]
        self.assertAlmostEqual(radii[0], 15.0 - 0.2, delta=0.05)
        self.assertAlmostEqual(radii[0] - radii[1], 0.4, delta=0.02)
        self.assertAlmostEqual(radii[1] - radii[2], 0.4, delta=0.02)

    def test_nozzle_z_never_drops_in_spiral_part(self):
        self.assertEqual(check_monotonic_z(self.plan, self.plan.info["flat_layers"]), 0.0)

    def test_outer_wall_is_one_continuous_helix(self):
        outer = [mv for mv in self.plan.moves
                 if mv.kind == "wand1" and mv.cycle >= self.plan.info["flat_layers"]]
        self.assertEqual(len(outer), self.plan.info["spiral_cycles"])
        for a, b in zip(outer, outer[1:]):
            # Ende eines Umlaufs == Anfang des nächsten (keine Stufe, keine Naht)
            self.assertTrue(np.allclose(a.points[-1], b.points[0], atol=1e-6))
            self.assertAlmostEqual(a.points[-1, 2] - a.points[0, 2], self.s.layer_height, places=6)
            self.assertTrue(np.all(np.diff(a.points[:, 2]) > 0))

    def test_inner_walls_are_flat_and_once_per_cycle(self):
        for cycle in range(self.plan.info["flat_layers"], len(self.slices)):
            inner = [mv for mv in self.plan.moves if mv.kind == "wand" and mv.cycle == cycle]
            self.assertEqual(len(inner), self.s.walls - 1)
            for mv in inner:
                self.assertTrue(np.allclose(mv.points[:, 2], mv.points[0, 2]))

    def test_extrusion_gaps_are_bounded(self):
        for mv in self.plan.moves:
            if mv.gaps is not None:
                self.assertTrue(np.all(mv.gaps >= 0))
                self.assertTrue(np.all(mv.gaps <= self.s.layer_height + 1e-9))

    def test_gcode_export_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = export_gcode(self.plan, self.s, Path(tmp) / "mv.gcode", offset=(115, 125, 0))
            self.assertTrue(result["validation"]["ok"])
            self.assertGreater(result["filament_mm"], 0)
            # Nur Bodenschicht-Rückfahrten und Wand-N->Wand-1 sind Leerfahrten, keine Retraktion
            self.assertEqual(result["validation"]["retract_commands"], 1)

    def test_bottom_layers_add_fill(self):
        s = MultiVaseSettings(walls=2, bottom_layers=3, segment_length=0.8)
        slices, info = build_slices(_cylinder(), s)
        plan = plan_multivase(slices, s, info)
        fills = [mv for mv in plan.moves if mv.kind == "boden"]
        self.assertTrue(fills)
        self.assertEqual({mv.cycle for mv in fills}, {0, 1, 2})
        self.assertEqual(check_monotonic_z(plan, plan.info["flat_layers"]), 0.0)

    def test_stops_when_walls_do_not_fit(self):
        cone = trimesh.creation.cone(radius=5.0, height=10.0, sections=64)
        s = MultiVaseSettings(walls=3, segment_length=0.5)
        slices, info = build_slices(cone, s)
        self.assertLess(slices[-1].z, 10.0)
        self.assertIn("Kontur", info["stop_reason"])

    def test_out_of_bounds_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export_gcode(self.plan, self.s, Path(tmp) / "mv.gcode", offset=(0, 0, 0))


class ContourRepairTests(unittest.TestCase):
    def _gapped_box(self, gap):
        # zwei offene U-Flächenstücke, die an zwei Stellen mit Spalt "gap" stoßen
        a = trimesh.creation.box(extents=[20, 20, 10]); a.apply_translation([0, 0, 5])
        keep = np.abs(a.face_normals[:, 2]) < 0.5
        side = trimesh.Trimesh(a.vertices, a.faces[keep], process=False)
        left = side.slice_plane([-gap / 2, 0, 0], [-1, 0, 0])
        right = side.slice_plane([gap / 2, 0, 0], [1, 0, 0])
        return trimesh.util.concatenate([left, right])

    def test_small_seams_are_closed(self):
        from multispiral_slicer.contour_repair import tolerant_section_rings
        mesh = self._gapped_box(0.1)
        stats = {}
        rings = tolerant_section_rings(mesh, 5.0, 0.3, stats)
        self.assertEqual(len(rings), 1)
        from shapely.geometry import Polygon
        self.assertAlmostEqual(Polygon(rings[0]).area, 400.0, delta=1.0)
        self.assertEqual(stats["bridges"], 2)

    def test_large_openings_need_explicit_bridge(self):
        from multispiral_slicer.contour_repair import tolerant_section_rings
        mesh = self._gapped_box(5.0)
        self.assertEqual(tolerant_section_rings(mesh, 5.0, 0.3), [])
        self.assertEqual(len(tolerant_section_rings(mesh, 5.0, 6.0)), 1)

    def test_overhang_ramp_limits_inward_step(self):
        lower = trimesh.creation.box(extents=[30, 30, 4]); lower.apply_translation([0, 0, 2])
        upper = trimesh.creation.box(extents=[10, 10, 6]); upper.apply_translation([0, 0, 7])
        mesh = trimesh.util.concatenate([lower, upper])
        s = MultiVaseSettings(walls=1, segment_length=1.0, max_overhang_angle=45, min_area_ratio=0.05)
        slices, info = build_slices(mesh, s)
        self.assertGreater(info["ramp_layers"], 0)
        areas = [sl.area for sl in slices]
        for a, b in zip(areas, areas[1:]):
            self.assertGreater(b, a * 0.9)


class FillMissingLayerTests(unittest.TestCase):
    def test_gap_band_is_interpolated(self):
        tube = trimesh.creation.cylinder(radius=10.0, height=20.0, sections=120)
        tube.apply_translation([0, 0, 10.0])
        tube = tube.subdivide_to_size(max_edge=0.5)
        c = tube.triangles_center
        ang = np.degrees(np.arctan2(c[:, 1], c[:, 0]))
        side = np.abs(tube.face_normals[:, 2]) < 0.5
        window = side & (ang > 0) & (ang < 40) & (c[:, 2] > 8) & (c[:, 2] < 12)
        holed = trimesh.Trimesh(tube.vertices, tube.faces[~window], process=True)
        s = MultiVaseSettings(walls=2, segment_length=0.8)
        slices, info = build_slices(holed, s)
        self.assertLess(slices[-1].z, 9.0)
        s2 = MultiVaseSettings(walls=2, segment_length=0.8, fill_missing_mm=6.0)
        slices2, info2 = build_slices(holed, s2)
        self.assertGreater(slices2[-1].z, 19.0)
        self.assertGreater(info2["interpolated_layers"], 10)
        plan = plan_multivase(slices2, s2, info2)
        self.assertEqual(check_monotonic_z(plan, plan.info["flat_layers"]), 0.0)
        s3 = MultiVaseSettings(walls=2, segment_length=0.8, fill_missing_mm=2.0)
        slices3, info3 = build_slices(holed, s3)
        self.assertLess(slices3[-1].z, 9.0)
        self.assertIn("nicht interpoliert", info3["stop_reason"])


class SleeveTests(unittest.TestCase):
    def _run(self, position):
        s = MultiVaseSettings(walls=3, segment_length=0.8, sleeve_position=position)
        slices, info = build_slices(_cylinder(height=6.0, radius=15.0), s)
        return s, slices, info

    def _radius(self, sl):
        return float(np.mean(np.linalg.norm(sl.walls[0], axis=1)))

    def test_top_sleeve(self):
        s, slices, info = self._run("top")
        self.assertEqual(info["sleeve"]["sleeve_layers"], 25)
        self.assertAlmostEqual(slices[-1].z, 6.0 + (25 + info["sleeve"]["shoulder_layers"]) * 0.2, places=6)
        self.assertAlmostEqual(self._radius(slices[-1]), 15.0 - 0.2 - 1.7, delta=0.05)
        self.assertAlmostEqual(self._radius(slices[0]), 15.0 - 0.2, delta=0.05)
        radii = [self._radius(x) for x in slices]
        steps = np.abs(np.diff(radii))
        self.assertLess(float(steps.max()), 0.2 * np.tan(np.radians(45)) + 0.02)

    def test_bottom_sleeve(self):
        s, slices, info = self._run("bottom")
        self.assertAlmostEqual(self._radius(slices[0]), 15.0 - 0.2 - 1.7, delta=0.05)
        self.assertAlmostEqual(self._radius(slices[-1]), 15.0 - 0.2, delta=0.05)
        extra = info["sleeve"]["sleeve_layers"] + info["sleeve"]["shoulder_layers"]
        self.assertEqual(len(slices), 30 + extra)
        radii = [self._radius(x) for x in slices]
        self.assertLess(float(np.abs(np.diff(radii)).max()), 0.22)
        plan = plan_multivase(slices, s, info)
        self.assertEqual(check_monotonic_z(plan, plan.info["flat_layers"]), 0.0)


if __name__ == "__main__":
    unittest.main()
