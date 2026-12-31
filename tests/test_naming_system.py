"""
Unit tests for Lab 04: Naming (Định danh) connected-car location system.
Verifies node setup (3, 9, 17, 25), car management, migrations, cycle handling,
and all 5 lookup algorithms (Broadcast/Multicast, Forwarding Pointers, Home-based,
DHT-Chord Successor, Hierarchical).
"""

import unittest

from network_system import ConnectedCarSystem
from simulation import run_requirement_3_experiment


class TestConnectedCarSystem(unittest.TestCase):
    def setUp(self) -> None:
        self.sys = ConnectedCarSystem()

    def test_initial_setup_requirements(self) -> None:
        # Exactly 4 nodes with IDs 3, 9, 17, 25
        self.assertEqual(self.sys.sorted_node_ids, [3, 9, 17, 25])
        # At least 4 cars initialized
        self.assertGreaterEqual(len(self.sys.cars), 4)
        # Chord successor ring integrity: 3 -> 9 -> 17 -> 25 -> 3
        self.assertEqual(self.sys.nodes[3].chord_successor, 9)
        self.assertEqual(self.sys.nodes[9].chord_successor, 17)
        self.assertEqual(self.sys.nodes[17].chord_successor, 25)
        self.assertEqual(self.sys.nodes[25].chord_successor, 3)

    def test_add_move_remove_car(self) -> None:
        car = self.sys.add_car("CAR-99", "VinFast VF3", "30E-111.22", 3)
        self.assertEqual(car.current_node_id, 3)
        self.assertTrue(car.access_address.startswith("10.0.3."))

        move_info = self.sys.move_car("CAR-99", 17)
        self.assertEqual(move_info["from_node"], 3)
        self.assertEqual(move_info["to_node"], 17)
        self.assertEqual(self.sys.cars["CAR-99"].current_node_id, 17)
        self.assertTrue(self.sys.cars["CAR-99"].access_address.startswith("10.0.17."))

        self.sys.remove_car("CAR-99")
        self.assertNotIn("CAR-99", self.sys.cars)
        res = self.sys.lookup_broadcast("CAR-99", 3)
        self.assertFalse(res.found)

    def test_all_five_methods_after_3_hops_migration(self) -> None:
        # Move CAR-01 across 3->9->17->25
        self.sys.move_car("CAR-01", 9)
        self.sys.move_car("CAR-01", 17)
        self.sys.move_car("CAR-01", 25)

        expected_addr = self.sys.cars["CAR-01"].access_address
        self.assertTrue(expected_addr.startswith("10.0.25."))

        # 1a. Broadcast
        r_bc = self.sys.lookup_broadcast("CAR-01", start_node_id=3)
        self.assertTrue(r_bc.found)
        self.assertEqual(r_bc.access_address, expected_addr)
        self.assertEqual(r_bc.total_nodes_contacted, 4)

        # 1b. Multicast (targeting car's current group GROUP_SOUTH = [17, 25])
        r_mc = self.sys.lookup_multicast("CAR-01", start_node_id=3)
        self.assertTrue(r_mc.found)
        self.assertEqual(r_mc.access_address, expected_addr)
        self.assertEqual(r_mc.total_nodes_contacted, 2)

        # 2. Forwarding Pointers (chain 3 -> 9 -> 17 -> 25 = 4 nodes, 3 hops)
        r_fp = self.sys.lookup_forwarding_pointers("CAR-01", start_node_id=3)
        self.assertTrue(r_fp.found)
        self.assertEqual(r_fp.access_address, expected_addr)
        self.assertEqual(r_fp.total_nodes_contacted, 4)
        self.assertEqual(r_fp.hops, 3)

        # 3. Home-based (Home=3, Current=25)
        r_hb_from_home = self.sys.lookup_home_based("CAR-01", start_node_id=3)
        self.assertTrue(r_hb_from_home.found)
        self.assertEqual(r_hb_from_home.access_address, expected_addr)
        self.assertEqual(r_hb_from_home.total_nodes_contacted, 2)

        r_hb_from_other = self.sys.lookup_home_based("CAR-01", start_node_id=9)
        self.assertTrue(r_hb_from_other.found)
        self.assertEqual(r_hb_from_other.access_address, expected_addr)
        self.assertEqual(r_hb_from_other.total_nodes_contacted, 3)

        # 4. DHT - Chord (Successor-based)
        for start in [3, 9, 17, 25]:
            r_ch = self.sys.lookup_chord("CAR-01", start_node_id=start)
            self.assertTrue(r_ch.found)
            self.assertEqual(r_ch.access_address, expected_addr)
            self.assertGreaterEqual(r_ch.total_nodes_contacted, 1)
            self.assertLessEqual(r_ch.total_nodes_contacted, 4)

        # 5. Hierarchical
        # From Node 3 (other zone): NODE_3 -> DIR_A -> ROOT -> DIR_B -> NODE_25 (5 tree nodes)
        r_hi_remote = self.sys.lookup_hierarchical("CAR-01", start_node_id=3)
        self.assertTrue(r_hi_remote.found)
        self.assertEqual(r_hi_remote.access_address, expected_addr)
        self.assertEqual(r_hi_remote.total_nodes_contacted, 5)
        self.assertEqual(r_hi_remote.network_nodes_contacted, 2)
        self.assertEqual(r_hi_remote.directory_nodes_contacted, 3)

        # From Node 17 (same zone DIR_B): NODE_17 -> DIR_B -> NODE_25 (3 tree nodes - locality!)
        r_hi_local = self.sys.lookup_hierarchical("CAR-01", start_node_id=17)
        self.assertTrue(r_hi_local.found)
        self.assertEqual(r_hi_local.access_address, expected_addr)
        self.assertEqual(r_hi_local.total_nodes_contacted, 3)
        self.assertEqual(r_hi_local.metadata["lca_hit"], "DIR_B")

    def test_forwarding_pointer_cycle_prevention_on_return(self) -> None:
        # Move CAR-01: 3 -> 9 -> 17 -> 3 (returns to start node)
        self.sys.move_car("CAR-01", 9)
        self.sys.move_car("CAR-01", 17)
        self.sys.move_car("CAR-01", 3)

        r_fp = self.sys.lookup_forwarding_pointers("CAR-01", start_node_id=3)
        self.assertTrue(r_fp.found)
        self.assertEqual(r_fp.found_at_node, 3)
        self.assertEqual(r_fp.total_nodes_contacted, 1)

        # Also works if queried from node 9 -> 17 -> 3
        r_fp_mid = self.sys.lookup_forwarding_pointers("CAR-01", start_node_id=9)
        self.assertTrue(r_fp_mid.found)
        self.assertEqual(r_fp_mid.found_at_node, 3)
        self.assertEqual(r_fp_mid.total_nodes_contacted, 3)

    def test_chord_ring_interval_wraparound(self) -> None:
        # Node 3 manages (25, 3] = {26..31, 0..3}
        for key in [26, 31, 0, 1, 3]:
            self.assertEqual(self.sys.chord_responsible_node(key), 3)
        for key in [4, 7, 9]:
            self.assertEqual(self.sys.chord_responsible_node(key), 9)
        for key in [10, 14, 17]:
            self.assertEqual(self.sys.chord_responsible_node(key), 17)
        for key in [18, 22, 25]:
            self.assertEqual(self.sys.chord_responsible_node(key), 25)

    def test_requirement_3_runner(self) -> None:
        report = run_requirement_3_experiment(verbose=False)
        self.assertEqual(report["target_car"]["movement_history"], [3, 9, 17, 25])
        for scenario_name, results in report["scenarios"].items():
            for r in results:
                self.assertTrue(r["found"], f"Failed in {scenario_name} for {r['method']}")
                self.assertEqual(r["found_at_node"], 25)


if __name__ == "__main__":
    unittest.main()
