import unittest
import numpy as np
import trimesh
from multispiral_slicer.geometry import spiral_candidates, validate_spiral_candidates, _align_ring

class SpiralCandidateTests(unittest.TestCase):
    def test_cylinder_produces_monotonic_tracks(self):
        mesh = trimesh.creation.cylinder(radius=10.0, height=8.0, sections=64)
        z_values, paths = spiral_candidates(mesh, line_width=0.4, wall_count=1, z_step=0.4, samples=32)
        self.assertGreaterEqual(len(z_values), 3)
        self.assertGreaterEqual(len(paths), 1)
        for _, points in paths:
            self.assertEqual(points.shape[1], 3)
            self.assertTrue(np.all(np.diff(points[:, 2]) >= 0.0))
            self.assertGreater(points[-1, 2], points[0, 2])

    def test_contour_metadata_tracks_wall_and_ring_identity(self):
        mesh = trimesh.creation.cylinder(radius=10.0, height=8.0, sections=64)
        z_values, paths, metadata = spiral_candidates(
            mesh, line_width=0.4, wall_count=2, z_step=0.4, samples=32,
            return_metadata=True)
        self.assertTrue(z_values.size)
        self.assertEqual(len(paths), 2)
        self.assertEqual(len(metadata), 2)
        self.assertEqual([item['wall_no'] for item in metadata], [1, 2])
        self.assertTrue(all(item['ring_type'] == 'aussen' for item in metadata))
        self.assertTrue(all(item['slice_count'] == len(z_values) for item in metadata))
        self.assertTrue(all(item['max_assignment_cost'] >= 0 for item in metadata))

    def test_z_rises_continuously_within_each_revolution(self):
        mesh = trimesh.creation.cylinder(radius=10.0, height=8.0, sections=64)
        z_values, paths = spiral_candidates(mesh, line_width=0.4, wall_count=1, z_step=0.4, samples=32)
        self.assertTrue(paths)
        points = paths[0][1]
        dz = np.diff(points[:, 2])
        self.assertTrue(np.all(dz >= -1e-10))
        self.assertTrue(np.any(dz > 0.0))
        self.assertLess(float(np.max(dz)), 0.4)
        self.assertGreater(float(points[-1, 2]), float(points[0, 2]))


    def test_topology_change_fails_closed_instead_of_returning_partial_height(self):
        lower = trimesh.creation.cylinder(radius=10.0, height=3.0, sections=64)
        lower.apply_translation([0.0, 0.0, 1.5])
        upper = trimesh.creation.cylinder(radius=5.0, height=3.0, sections=64)
        upper.apply_translation([20.0, 0.0, 6.5])
        mesh = trimesh.util.concatenate([lower, upper])
        with self.assertRaisesRegex(ValueError, "Vollständige Spiralverarbeitung abgebrochen"):
            spiral_candidates(mesh, line_width=0.4, wall_count=1, z_step=0.2, samples=32)


    def test_zackrand_reference_model_is_not_silently_truncated(self):
        from pathlib import Path
        model = Path(__file__).resolve().parents[1] / "examples" / "schale_zackrand.stl"
        mesh = trimesh.load(str(model), force="mesh", process=True)
        with self.assertRaisesRegex(ValueError, "Vollständige Spiralverarbeitung abgebrochen"):
            spiral_candidates(mesh, line_width=0.4, wall_count=3, z_step=0.2, samples=32)

    def test_validator_detects_large_xy_jump(self):
        points = np.array([[0,0,1],[0.1,0,1],[5,0,2],[5.1,0,2]], dtype=float)
        result = validate_spiral_candidates([(1, points)], z_step=0.2, max_xy_step=2.0)
        self.assertFalse(result[0]['ok'])
        self.assertTrue(any('XY-Sprung' in issue for issue in result[0]['issues']))


    def test_alignment_handles_reversed_winding(self):
        angle = np.linspace(0, 2*np.pi, 32, endpoint=False)
        ref = np.column_stack((10*np.cos(angle), 8*np.sin(angle)))
        candidate = np.roll(ref[::-1], 7, axis=0)
        aligned = _align_ring(ref, candidate)
        self.assertTrue(np.allclose(aligned, ref, atol=1e-8))

    def test_validator_accepts_simple_path(self):
        points = np.array([[0,0,1],[0.1,0,1],[0.2,0,2],[0.3,0,2]], dtype=float)
        self.assertTrue(validate_spiral_candidates([(1, points)], 0.2)[0]['ok'])

if __name__ == '__main__':
    unittest.main()
