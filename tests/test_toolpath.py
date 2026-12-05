import unittest
import numpy as np
from multispiral_slicer.toolpath import plan_combined_toolpath


class ToolpathPlanningTests(unittest.TestCase):
    def test_bottom_segments_are_ordered_and_may_reverse(self):
        bottom = [
            (1, np.array([[11., 0., 0.1], [10., 0., 0.1]])),
            (2, np.array([[1., 0., 0.1], [2., 0., 0.1]])),
            (3, np.array([[0., 0., 0.3], [1., 0., 0.3]])),
        ]
        plan = plan_combined_toolpath(bottom, [], start_xy=(0., 0.))
        self.assertEqual([s["source_id"] for s in plan["steps"]], [2, 1, 3])
        self.assertTrue(plan["steps"][1]["reversed"])
        self.assertAlmostEqual(plan["travel_distance_mm"], 19.0)

    def test_spiral_paths_are_never_reversed(self):
        spiral = [
            (1, np.array([[5., 0., 1.], [6., 0., 2.]])),
            (2, np.array([[1., 0., 1.], [2., 0., 2.]])),
        ]
        plan = plan_combined_toolpath([], spiral, start_xy=(0., 0.))
        self.assertEqual([s["source_id"] for s in plan["steps"]], [2, 1])
        self.assertFalse(any(s["reversed"] for s in plan["steps"]))
        self.assertEqual(plan["path_count"], 2)

    def test_travel_moves_are_nonnegative_and_match_total(self):
        p = np.array([[2., 0., .1], [3., 0., .1]])
        plan = plan_combined_toolpath([(1, p)], [], start_xy=(0., 0.))
        self.assertEqual(len(plan["travel_moves"]), 1)
        self.assertAlmostEqual(plan["travel_distance_mm"], 2.0)
        self.assertGreater(plan["extrusion_path_length_mm"], 0)

    def test_invalid_path_rejected(self):
        with self.assertRaises(ValueError):
            plan_combined_toolpath([(1, np.array([[0., 0.]]))], [])

    def test_extrusion_e_calculation(self):
        p = np.array([[0., 0., 0.], [10., 0., 0.]])
        plan = plan_combined_toolpath([(1, p)], [], start_xy=(0., 0.),
                                      line_width=0.4, layer_height=0.2,
                                      filament_diameter=1.75, flow_multiplier=1.0)
        expected = (10.0 * 0.4 * 0.2) / (np.pi * (1.75 / 2.0) ** 2)
        self.assertAlmostEqual(plan["steps"][0]["e_delta_mm"], expected)
        self.assertAlmostEqual(plan["filament_extrusion_mm"], expected)
        self.assertAlmostEqual(plan["extrusion_volume_mm3"], 0.8)

    def test_flow_multiplier_scales_e(self):
        p = np.array([[0., 0., 0.], [10., 0., 0.]])
        normal = plan_combined_toolpath([(1, p)], [])
        high = plan_combined_toolpath([(1, p)], [], flow_multiplier=1.1)
        self.assertAlmostEqual(high["filament_extrusion_mm"],
                               normal["filament_extrusion_mm"] * 1.1)

    def test_invalid_extrusion_parameters_rejected(self):
        p = np.array([[0., 0., 0.], [1., 0., 0.]])
        with self.assertRaises(ValueError):
            plan_combined_toolpath([(1, p)], [], flow_multiplier=0)


if __name__ == "__main__":
    unittest.main()

class LayeredToolpathTests(unittest.TestCase):
    def test_layered_paths_are_grouped_in_ascending_z(self):
        from multispiral_slicer.toolpath import plan_layered_toolpath
        lower = np.array([[0, 0, 0.1], [1, 0, 0.1], [0, 0, 0.1]], dtype=float)
        upper = np.array([[0, 0, 0.3], [1, 0, 0.3], [0, 0, 0.3]], dtype=float)
        plan = plan_layered_toolpath([], [(2, upper), (1, lower)], start_xy=(0, 0))
        z_values = [round(step["start_xyz"][2], 4) for step in plan["steps"]]
        self.assertEqual(z_values, [0.1, 0.3])

    def test_empty_layered_plan_rejected(self):
        from multispiral_slicer.toolpath import plan_layered_toolpath
        with self.assertRaises(ValueError):
            plan_layered_toolpath([], [])
