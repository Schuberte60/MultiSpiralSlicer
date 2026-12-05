import unittest
import numpy as np
import trimesh
from multispiral_slicer.geometry import (
    mesh_diagnostics, path_extrusion_metrics, analyze_candidate_set,
)


class AnalysisTests(unittest.TestCase):
    def test_mesh_diagnostics_for_watertight_cylinder(self):
        info = mesh_diagnostics(trimesh.creation.cylinder(radius=5, height=4))
        self.assertTrue(info['watertight'])
        self.assertEqual(info['components'], 1)
        self.assertEqual(info['boundary_edges'], 0)

    def test_extrusion_volume_estimate(self):
        points = np.array([[0, 0, 0], [10, 0, 0]], dtype=float)
        result = path_extrusion_metrics(points, 0.4, 0.2, 1.75)
        self.assertAlmostEqual(result['path_length_mm'], 10.0)
        self.assertAlmostEqual(result['extrusion_volume_mm3'], 0.8)
        self.assertGreater(result['filament_length_mm'], 0)

    def test_spacing_and_transition_metrics(self):
        a = np.column_stack((np.zeros(20), np.zeros(20), np.linspace(0, 2, 20)))
        b = np.column_stack((np.ones(20), np.zeros(20), np.linspace(0, 2, 20)))
        result = analyze_candidate_set([(1, a), (2, b)], 0.4, 0.2)
        self.assertAlmostEqual(result['wall_spacings'][0]['minimum_mm'], 1.0)
        self.assertEqual(result['transitions'][0]['from_path'], 1)
        self.assertEqual(result['transitions'][0]['to_path'], 2)

    def test_spacing_profile_reports_tolerance_distribution(self):
        z = np.linspace(0, 2, 30)
        a = np.column_stack((np.zeros(30), np.zeros(30), z))
        b = np.column_stack((np.full(30, 0.4), np.zeros(30), z))
        result = analyze_candidate_set([(1, a), (2, b)], 0.4, 0.2)
        spacing = result['wall_spacings'][0]
        self.assertEqual(spacing['samples'], 30)
        self.assertAlmostEqual(spacing['target_mm'], 0.4)
        self.assertAlmostEqual(spacing['within_target_percent'], 100.0)
        self.assertEqual(spacing['assessment'], 'im Toleranzband')
        self.assertAlmostEqual(spacing['p05_mm'], 0.4)

    def test_spacing_profile_handles_disjoint_z_ranges(self):
        a = np.array([[0, 0, 0], [0, 0, 1]], dtype=float)
        b = np.array([[1, 0, 2], [1, 0, 3]], dtype=float)
        result = analyze_candidate_set([(1, a), (2, b)], 0.4, 0.2)
        self.assertEqual(result['wall_spacings'][0]['samples'], 0)
        self.assertIsNone(result['wall_spacings'][0]['minimum_mm'])


if __name__ == '__main__':
    unittest.main()
