import json
from pathlib import Path
from collections import defaultdict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "bus_routes_search.json"


with open(DATA_FILE, "r", encoding="utf-8") as file:
    routes = json.load(file)


def build_graph():

    graph = defaultdict(lambda: defaultdict(set))

    for route in routes:

        bus = route["bus_no"]
        stops = route["stops"]

        for i in range(len(stops) - 1):

            current = stops[i].strip().lower()
            next_stop = stops[i + 1].strip().lower()

            graph[current][next_stop].add(bus)
            graph[next_stop][current].add(bus)

    return graph