import unittest
import numpy as np
from multispiral_slicer.clearance import analyze_path_clearance


class ClearanceTests(unittest.TestCase):
    def test_separated_paths_pass(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 1., 0.], [1., 1., 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.2)
        self.assertTrue(result["ok"])
        self.assertEqual(result["pairs_below_threshold"], 0)
        self.assertEqual(result["segments"], 2)

    def test_close_paths_are_reported(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 0.05, 0.], [1., 0.05, 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.1)
        self.assertFalse(result["ok"])
        self.assertEqual(result["pairs_below_threshold"], 1)
        self.assertAlmostEqual(result["minimum_interpath_distance_mm"], 0.05)

    def test_segment_crossing_between_sample_points_is_detected(self):
        # Endpoints are 1 mm apart; the continuous segments cross exactly.
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 1., 0.]])},
            {"points": np.array([[0., 1., 0.], [1., 0., 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.01)
        self.assertFalse(result["ok"])
        self.assertAlmostEqual(result["minimum_interpath_distance_mm"], 0.0, places=10)

    def test_closest_approach_is_inside_long_segments(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [10., 0., 0.]])},
            {"points": np.array([[5., 0.04, 0.], [5., 2., 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.05)
        self.assertFalse(result["ok"])
        self.assertAlmostEqual(result["minimum_interpath_distance_mm"], 0.04)

    def test_z_separation_is_included(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 0., 0.5], [1., 0., 0.5]])},
        ]
        result = analyze_path_clearance(steps, 0.1)
        self.assertTrue(result["ok"])
        self.assertEqual(result["pairs_below_threshold"], 0)

    def test_same_path_segments_are_not_compared(self):
        steps = [{"points": np.array([[0., 0., 0.], [1., 0., 0.], [2., 0., 0.]])}]
        result = analyze_path_clearance(steps, 0.1)
        self.assertTrue(result["ok"])
        self.assertEqual(result["candidate_segment_pairs"], 0)

    def test_bead_width_is_included_in_surface_gap(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 0.35, 0.], [1., 0.35, 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.05, line_width_mm=0.4)
        self.assertAlmostEqual(result["minimum_interpath_distance_mm"], 0.35)
        self.assertAlmostEqual(result["minimum_bead_surface_gap_mm"], -0.05)
        self.assertEqual(result["bead_overlap_pairs"], 1)
        self.assertFalse(result["ok"])

    def test_nozzle_tip_envelope_is_included(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 0.45, 0.], [1., 0.45, 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.05, line_width_mm=0.4,
                                        nozzle_diameter_mm=0.4)
        self.assertAlmostEqual(result["minimum_bead_surface_gap_mm"], 0.05)
        self.assertAlmostEqual(result["minimum_nozzle_bead_gap_mm"], 0.05)
        self.assertEqual(result["nozzle_envelope_intersections"], 0)

    def test_nozzle_can_intersect_when_beads_do_not_overlap(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]])},
            {"points": np.array([[0., 0.35, 0.], [1., 0.35, 0.]])},
        ]
        result = analyze_path_clearance(steps, 0.01, line_width_mm=0.2,
                                        nozzle_diameter_mm=0.6)
        self.assertAlmostEqual(result["minimum_bead_surface_gap_mm"], 0.15)
        self.assertAlmostEqual(result["minimum_nozzle_bead_gap_mm"], -0.05)
        self.assertEqual(result["bead_overlap_pairs"], 0)
        self.assertGreater(result["nozzle_envelope_intersections"], 0)
        self.assertFalse(result["ok"])

    def test_per_path_width_override(self):
        steps = [
            {"points": np.array([[0., 0., 0.], [1., 0., 0.]]), "line_width_mm": 0.6},
            {"points": np.array([[0., 0.5, 0.], [1., 0.5, 0.]]), "line_width_mm": 0.2},
        ]
        result = analyze_path_clearance(steps, 0.01)
        self.assertAlmostEqual(result["minimum_bead_surface_gap_mm"], 0.1)

    def test_invalid_threshold_rejected(self):
        with self.assertRaises(ValueError):
            analyze_path_clearance([], -0.1)

    def test_temporal_check_uses_earlier_deposited_bead_width(self):
        earlier_wide = {"points": np.array([[0., 0., 0.], [10., 0., 0.]]), "line_width_mm": 0.8}
        later_narrow = {"points": np.array([[0., 0.5, 0.], [10., 0.5, 0.]]), "line_width_mm": 0.2}
        result = analyze_path_clearance([earlier_wide, later_narrow], 0.05,
                                        nozzle_diameter_mm=0.4)
        self.assertEqual(result["temporal_pairs"], 1)
        self.assertAlmostEqual(result["temporal_minimum_nozzle_bead_gap_mm"], -0.1)
        self.assertEqual(result["temporal_nozzle_intersections"], 1)
        self.assertFalse(result["temporal_ok"])

    def test_temporal_check_changes_with_deposition_order(self):
        wide = {"points": np.array([[0., 0., 0.], [10., 0., 0.]]), "line_width_mm": 0.8}
        narrow = {"points": np.array([[0., 0.5, 0.], [10., 0.5, 0.]]), "line_width_mm": 0.2}
        first = analyze_path_clearance([wide, narrow], 0.05, nozzle_diameter_mm=0.4)
        second = analyze_path_clearance([narrow, wide], 0.05, nozzle_diameter_mm=0.4)
        self.assertLess(first["temporal_minimum_nozzle_bead_gap_mm"], 0.0)
        self.assertGreater(second["temporal_minimum_nozzle_bead_gap_mm"], 0.0)

if __name__ == "__main__":
    unittest.main()
