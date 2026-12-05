import unittest
import numpy as np
import trimesh

from multispiral_slicer.geometry import layer_wall_candidates


class LayerWallCandidateTests(unittest.TestCase):
    def test_cylinder_generates_closed_contours_through_height(self):
        mesh = trimesh.creation.cylinder(radius=10.0, height=4.0, sections=64)
        mesh.apply_translation([0, 0, 2.0])
        levels, paths, metadata = layer_wall_candidates(
            mesh, line_width=0.4, wall_count=2, layer_height=0.2
        )
        self.assertGreaterEqual(len(levels), 19)
        self.assertEqual(len(paths), len(metadata))
        self.assertAlmostEqual(levels[0], 0.1, places=6)
        self.assertAlmostEqual(levels[-1], 3.9, places=6)
        for (_, points), item in zip(paths, metadata):
            self.assertTrue(np.isfinite(points).all())
            self.assertTrue(np.allclose(points[0, :2], points[-1, :2], atol=1e-5))
            self.assertTrue(np.allclose(points[:, 2], item['z_mm']))
            self.assertTrue(item['closed'])

    def test_first_layer_height_validation(self):
        mesh = trimesh.creation.box(extents=[10, 10, 2])
        with self.assertRaises(ValueError):
            layer_wall_candidates(mesh, 0.4, 2, 0.2, first_layer_height=0.3)

    def test_too_high_model_not_silently_ignored(self):
        mesh = trimesh.creation.box(extents=[10, 10, 0.1])
        with self.assertRaises(ValueError):
            layer_wall_candidates(mesh, 0.4, 2, 0.2)


if __name__ == '__main__':
    unittest.main()
