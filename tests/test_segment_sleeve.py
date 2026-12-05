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


if __name__ == "__main__":
    unittest.main()
