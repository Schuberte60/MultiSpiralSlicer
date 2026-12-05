import importlib.util
from pathlib import Path
import tempfile
import unittest
import trimesh

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("create_segment_sleeve", ROOT / "tools" / "create_segment_sleeve.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class SegmentSleeveTests(unittest.TestCase):
    def test_r_seg1_bed_zero_and_65mm_total(self):
        source = ROOT / "examples" / "r-seg1.stl"
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "result.stl"
            info = MOD.build(source, out, 5.0, 0.5, 1.2, 0.1)
            mesh = trimesh.load(out, force="mesh", process=True)
            self.assertAlmostEqual(float(mesh.bounds[0, 2]), 0.0, places=3)
            self.assertAlmostEqual(float(mesh.bounds[1, 2]), 65.0, places=3)
            self.assertAlmostEqual(info["sleeve_outer_inset_mm"], 1.7)
            self.assertTrue(out.is_file())


class SleevePositionTests(unittest.TestCase):
    """--sleeve-position top|bottom und optionale Schulter (prepare_segment_mesh)."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(ROOT / "src"))
        from multispiral_slicer.segment import prepare_segment_mesh
        cls.prepare = staticmethod(prepare_segment_mesh)
        cls.source = trimesh.load(ROOT / "examples" / "r-seg1.stl", force="mesh", process=True)
        cls.height = float(cls.source.extents[2])

    @staticmethod
    def _area(mesh, z):
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        polys = [Polygon(r[:, :2]) for r in sec.discrete if len(r) > 3]
        return unary_union([p.buffer(0) for p in polys]).convex_hull.area

    def test_top_is_default(self):
        mesh, info = self.prepare(self.source, sleeve_print=True)
        self.assertEqual(info["sleeve_position"], "top")
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), self.height + 5.0, places=3)

    def test_bottom_sleeve_below_segment_and_bed_zero(self):
        mesh, info = self.prepare(self.source, sleeve_print=True, sleeve_position="bottom")
        self.assertAlmostEqual(float(mesh.bounds[0, 2]), 0.0, places=4)
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), self.height + 5.0, places=3)
        self.assertAlmostEqual(info["z_shift_mm"], -info["original_z_min_mm"] + 5.0, places=4)
        # Manschette (unten) ist schmaler als das Segment darüber
        self.assertLess(self._area(mesh, 2.5), self._area(mesh, 5.3))

    def test_bottom_with_45_degree_shoulder(self):
        mesh, info = self.prepare(self.source, sleeve_print=True, sleeve_position="bottom",
                                  sleeve_shoulder_angle=45.0)
        self.assertAlmostEqual(info["sleeve_shoulder_height_mm"], 1.7, places=6)
        self.assertGreaterEqual(info["sleeve_shoulder_steps"], 9)
        self.assertAlmostEqual(float(mesh.bounds[0, 2]), 0.0, places=4)
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), self.height + 5.0 + 1.7, places=3)

    def test_top_with_shoulder(self):
        mesh, info = self.prepare(self.source, sleeve_print=True, sleeve_shoulder_angle=45.0)
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), self.height + 1.7 + 5.0, places=3)

    def test_invalid_position(self):
        with self.assertRaises(ValueError):
            self.prepare(self.source, sleeve_print=True, sleeve_position="side")


if __name__ == "__main__":
    unittest.main()
