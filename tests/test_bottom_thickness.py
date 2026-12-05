import unittest
from multispiral_slicer.geometry import validate_bottom_thickness

class BottomThicknessTests(unittest.TestCase):
    def test_zero_means_open_bottom(self):
        self.assertEqual(validate_bottom_thickness(0.0, 0.4), 0.0)
    def test_maximum_is_two_line_widths(self):
        self.assertAlmostEqual(validate_bottom_thickness(0.8, 0.4), 0.8)
    def test_rejects_above_maximum(self):
        with self.assertRaises(ValueError):
            validate_bottom_thickness(0.81, 0.4)
    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            validate_bottom_thickness(-0.01, 0.4)

if __name__ == '__main__':
    unittest.main()
