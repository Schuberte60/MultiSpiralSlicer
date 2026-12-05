import unittest
import numpy as np
import trimesh
from multispiral_slicer.geometry import bottom_fill_candidates


class BottomFillTests(unittest.TestCase):
    def setUp(self):
        self.mesh = trimesh.creation.box(extents=[10.0, 8.0, 2.0])

    def test_zero_thickness_creates_no_base_paths(self):
        levels, paths = bottom_fill_candidates(self.mesh, 0.4, 0.2, 0.0)
        self.assertEqual(levels, [])
        self.assertEqual(paths, [])

    def test_positive_thickness_creates_clipped_paths(self):
        levels, paths = bottom_fill_candidates(self.mesh, 0.4, 0.2, 0.4)
        self.assertEqual(len(levels), 2)
        self.assertGreater(len(paths), 0)
        for _, points in paths:
            self.assertEqual(points.shape[1], 3)
            self.assertTrue(np.all(np.isfinite(points)))
            self.assertTrue(np.allclose(points[:, 2], points[0, 2]))
            self.assertGreater(np.linalg.norm(points[-1, :2] - points[0, :2]), 0.1)
            self.assertGreaterEqual(points[:, 0].min(), -5.00001)
            self.assertLessEqual(points[:, 0].max(), 5.00001)
            self.assertGreaterEqual(points[:, 1].min(), -4.00001)
            self.assertLessEqual(points[:, 1].max(), 4.00001)

    def test_bottom_fill_respects_requested_thickness(self):
        levels, paths = bottom_fill_candidates(self.mesh, 0.4, 0.2, 0.3)
        self.assertEqual(len(levels), 2)
        self.assertAlmostEqual(levels[0], -0.9)
        self.assertAlmostEqual(levels[1], -0.75)
        self.assertTrue(all(-1.0 < points[0, 2] < -0.7 for _, points in paths))

    def test_invalid_spacing_is_rejected(self):
        with self.assertRaises(ValueError):
            bottom_fill_candidates(self.mesh, 0.4, 0.2, 0.4, 0.0)


if __name__ == '__main__':
    unittest.main()
