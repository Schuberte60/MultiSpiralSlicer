import unittest
import numpy as np
import trimesh
from multispiral_slicer.geometry import infill_candidates
from multispiral_slicer.toolpath import plan_layered_toolpath

class InfillSkinTests(unittest.TestCase):
    def setUp(self):
        self.mesh = trimesh.creation.box(extents=(20, 20, 4))
        self.mesh.apply_translation((0, 0, 2))
        self.levels = [0.1 + i * 0.2 for i in range(20)]

    def test_sparse_infill_and_top_skin_are_both_created(self):
        paths, meta = infill_candidates(self.mesh, self.levels, 0.4, 3, 15, None, 4, None, 0)
        self.assertGreater(meta["infill_paths"], 0)
        self.assertGreater(meta["top_skin_paths"], 0)
        self.assertEqual(meta["top_skin_layers"], 4)
        self.assertTrue(all(kind in ("infill", "deckhaut") for _, _, kind in paths))

    def test_zero_density_disables_sparse_but_keeps_skin(self):
        paths, meta = infill_candidates(self.mesh, self.levels, 0.4, 3, 0, None, 3, None, 0)
        self.assertEqual(meta["infill_paths"], 0)
        self.assertGreater(meta["top_skin_paths"], 0)

    def test_invalid_density_rejected(self):
        with self.assertRaises(ValueError):
            infill_candidates(self.mesh, self.levels, 0.4, 3, 101)

    def test_toolpath_layer_order_and_kind(self):
        a=np.array([[0.,0.,0.3],[1.,0.,0.3]])
        b=np.array([[0.,1.,0.3],[1.,1.,0.3]])
        c=np.array([[0.,2.,0.3],[1.,2.,0.3]])
        plan=plan_layered_toolpath([], [(3,c)], infill_paths=[(1,a,"infill"),(2,b,"deckhaut")])
        self.assertEqual([x["kind"] for x in plan["steps"]], ["infill","deckhaut","wand"])

if __name__ == "__main__":
    unittest.main()
