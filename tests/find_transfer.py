import json
from collections import defaultdict
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "bus_routes_search.json"


with open(DATA_FILE, "r", encoding="utf-8") as file:
    routes = json.load(file)


# stop -> buses
stop_to_buses = defaultdict(set)

# bus -> stops
bus_to_stops = {}


for route in routes:

    bus = route["bus_no"]
    stops = route["stops"]

    bus_to_stops[bus] = stops

    for stop in stops:
        stop_to_buses[stop.strip().lower()].add(bus)


# Find a stop where multiple buses meet
for stop, buses in stop_to_buses.items():

    if len(buses) >= 2:

        buses = list(buses)

        bus1 = buses[0]
        bus2 = buses[1]

        print("Transfer stop:", stop)
        print("Bus 1:", bus1)
        print("Bus 2:", bus2)

        print()
        print(f"{bus1} stops:")
        print(bus_to_stops[bus1])

        print()
        print(f"{bus2} stops:")
        print(bus_to_stops[bus2])

        break