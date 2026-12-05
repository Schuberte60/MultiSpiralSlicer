import unittest
import numpy as np
import trimesh

from multispiral_slicer.geometry import brim_candidates


class BrimCandidateTests(unittest.TestCase):
    def setUp(self):
        self.mesh = trimesh.creation.cylinder(radius=10.0, height=4.0, sections=64)
        self.mesh.apply_translation([0, 0, 2.0])

    def test_inside_and_outside_brim_counts_are_independent(self):
        paths, meta = brim_candidates(self.mesh, 0.4, 0.2,
                                      outside_lines=3, inside_lines=2, spacing=0.45)
        self.assertEqual(len(paths), 5)
        self.assertEqual(len(meta), 5)
        self.assertEqual(sum(m['side'] == 'aussen' for m in meta), 3)
        self.assertEqual(sum(m['side'] == 'innen' for m in meta), 2)
        self.assertTrue(all(m['closed'] for m in meta))
        self.assertTrue(all(np.allclose(points[0, :2], points[-1, :2]) for _, points in paths))
        self.assertTrue(all(np.allclose(points[:, 2], 0.1) for _, points in paths))

    def test_zero_brim_creates_no_paths(self):
        paths, meta = brim_candidates(self.mesh, 0.4, 0.2)
        self.assertEqual(paths, [])
        self.assertEqual(meta, [])

    def test_invalid_brim_count_rejected(self):
        with self.assertRaises(ValueError):
            brim_candidates(self.mesh, 0.4, 0.2, outside_lines=51)

    def test_too_small_spacing_rejected(self):
        with self.assertRaises(ValueError):
            brim_candidates(self.mesh, 0.4, 0.2, outside_lines=2, spacing=0.1)


if __name__ == '__main__':
    unittest.main()
