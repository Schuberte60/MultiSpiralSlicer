import tempfile
import unittest
from pathlib import Path
import numpy as np
from multispiral_slicer.toolpath import plan_combined_toolpath
from multispiral_slicer.gcode import export_marlin_gcode, validate_machine_bounds, validate_gcode_file


class GCodeExportTests(unittest.TestCase):
    def setUp(self):
        self.path = np.array([[10., 10., 0.2], [20., 10., 0.2], [20., 20., 0.2]])
        self.plan = plan_combined_toolpath([(1, self.path), (2, self.path + [30., 0., 0.])], [], start_xy=(0., 0.))

    def test_bounds_pass(self):
        result = validate_machine_bounds(self.plan, (230, 250, 235))
        self.assertTrue(result['ok'])
        self.assertEqual(result['maximum_xyz'], [50.0, 20.0, 0.2])

    def test_out_of_bounds_rejected(self):
        plan = plan_combined_toolpath([(1, self.path + [230, 0, 0])], [])
        with self.assertRaises(ValueError):
            with tempfile.TemporaryDirectory() as tmp:
                export_marlin_gcode(plan, Path(tmp) / 'bad.gcode')

    def test_gcode_has_absolute_e_and_retraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'test.gcode'
            result = export_marlin_gcode(self.plan, out, retract_length=0.8, z_hop=0.4)
            data = out.read_text(encoding='utf-8')
            self.assertIn('M82', data)
            self.assertIn('G92 E0', data)
            self.assertIn('Retract', data)
            self.assertIn('Unretract', data)
            self.assertIn('Z-Hop', data)
            self.assertIn('G28', data)
            self.assertIn('M140 S55', data)
            self.assertIn('M190 S55', data)
            self.assertIn('M104 S205', data)
            self.assertIn('M109 S205', data)
            self.assertIn('M104 S0', data)
            self.assertIn('M140 S0', data)
            self.assertGreater(result['extrusion_moves'], 0)
            self.assertTrue(result['validation']['ok'])
            self.assertGreater(result['validation']['retract_commands'], 0)
            self.assertGreater(result['validation']['unretract_commands'], 0)

    def test_validator_detects_out_of_bounds_and_bad_feed(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'invalid.gcode'
            out.write_text('G21\nG90\nM82\nG1 X231 Y10 Z1 E1 F0\n', encoding='utf-8')
            result = validate_gcode_file(out)
            self.assertFalse(result['ok'])
            self.assertTrue(any('X=' in error for error in result['errors']))
            self.assertTrue(any('Vorschub' in error for error in result['errors']))

    def test_validator_rejects_unknown_machine_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'unknown.gcode'
            out.write_text('G21\nG29\n', encoding='utf-8')
            result = validate_gcode_file(out)
            self.assertFalse(result['ok'])
            self.assertTrue(any('G29' in error for error in result['errors']))

    def test_relative_xyz_and_relative_e_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'relative.gcode'
            out.write_text('G21\nG91\nM83\nG1 X5 Y2 Z0.2 E0.5 F1200\n', encoding='utf-8')
            result = validate_gcode_file(out)
            self.assertTrue(result['ok'])
            self.assertEqual(result['final_xyz_mm'], [5.0, 2.0, 0.2])
            self.assertAlmostEqual(result['final_e_mm'], 0.5)

    def test_invalid_temperature_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export_marlin_gcode(self.plan, Path(tmp) / 'bad_temp.gcode', nozzle_temperature=350)

    def test_invalid_motion_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                export_marlin_gcode(self.plan, Path(tmp) / 'bad.gcode', z_hop=-1)


if __name__ == '__main__':
    unittest.main()
