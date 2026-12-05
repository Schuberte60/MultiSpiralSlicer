from pathlib import Path
import unittest
import trimesh

from multispiral_slicer.segment import prepare_segment_mesh

ROOT = Path(__file__).resolve().parents[1]


class SegmentPreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = trimesh.load(ROOT / "examples" / "r-seg1.stl", force="mesh", process=True)

    def test_bed_zero_without_sleeve(self):
        mesh, info = prepare_segment_mesh(self.source, sleeve_print=False)
        self.assertAlmostEqual(float(mesh.bounds[0, 2]), 0.0, places=4)
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), 60.0, places=3)
        self.assertFalse(info["sleeve_print"])

    def test_sleeve_is_added_and_bed_zeroed(self):
        mesh, info = prepare_segment_mesh(self.source, sleeve_print=True)
        self.assertAlmostEqual(float(mesh.bounds[0, 2]), 0.0, places=4)
        self.assertAlmostEqual(float(mesh.bounds[1, 2]), 65.0, places=3)
        self.assertEqual(info["sleeve_height_mm"], 5.0)
        self.assertAlmostEqual(info["sleeve_outer_inset_mm"], 1.7)

    def test_keep_original_z(self):
        mesh, info = prepare_segment_mesh(self.source, sleeve_print=False, drop_to_bed=False)
        self.assertAlmostEqual(float(mesh.bounds[0, 2]), 60.0, places=3)
        self.assertEqual(info["z_shift_mm"], 0.0)


if __name__ == "__main__":
    unittest.main()
