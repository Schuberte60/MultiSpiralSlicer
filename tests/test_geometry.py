import unittest
from shapely.geometry import Polygon
from multispiral_slicer.geometry import material_polygons, offset_contours

class GeometryTests(unittest.TestCase):
    def test_ring_nesting_order_independent(self):
        outer = Polygon([(0,0),(20,0),(20,20),(0,20)]).exterior.coords
        hole = Polygon([(5,5),(15,5),(15,15),(5,15)]).exterior.coords
        result = material_polygons([list(hole), list(outer)])
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0].interiors), 1)
        self.assertAlmostEqual(result[0].area, 300.0)

    def test_offsets_keep_three_walls(self):
        p = Polygon([(0,0),(30,0),(30,30),(0,30)])
        result = offset_contours([p], .4, 3)
        self.assertEqual([w for w, _ in result], [1,2,3])
        self.assertTrue(all(g.is_valid and not g.is_empty for _, g in result))

    def test_too_many_walls_rejected(self):
        with self.assertRaises(ValueError):
            offset_contours([Polygon([(0,0),(10,0),(10,10),(0,10)])], .45, 11)

if __name__ == '__main__':
    unittest.main()
