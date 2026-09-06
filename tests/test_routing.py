import unittest

from routing.direct import find_direct_routes
from routing.paths import find_all_paths


class DirectRouteTests(unittest.TestCase):

    def test_known_direct_routes(self):
        self.assertEqual(
            find_direct_routes("Ramnagar", "Mukundapur"),
            ["1", "1A"],
        )

    def test_transfer_stop_has_expected_direct_bus(self):
        self.assertEqual(
            find_direct_routes("Birati More", "College More"),
            ["S-184"],
        )

    def test_direct_route_lookup_is_case_and_whitespace_insensitive(self):
        self.assertEqual(
            find_direct_routes("  birati more ", " college more "),
            ["S-184"],
        )

    def test_no_direct_route_returns_empty_list(self):
        self.assertEqual(
            find_direct_routes("Madhyamgram", "College More"),
            [],
        )


class TransferRouteTests(unittest.TestCase):

    def test_paths_do_not_reuse_buses_across_results(self):
        paths = find_all_paths("Central Jail", "Howrah Station")
        buses = [
            step["bus"]
            for path in paths
            for step in path
        ]

        self.assertEqual(len(buses), len(set(buses)))

    def test_transfer_uses_direct_bus_for_birati_more_to_college_more(self):
        paths = find_all_paths("Birati More", "College More")

        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0][0]["bus"], "S-184")
        self.assertEqual(paths[0][0]["to"], "College More")

    def test_unknown_stop_returns_no_paths(self):
        self.assertEqual(
            find_all_paths("Unknown Stop", "College More"),
            [],
        )


if __name__ == "__main__":
    unittest.main()
