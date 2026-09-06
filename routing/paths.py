import json
from pathlib import Path
from collections import defaultdict

from routing.direct import find_direct_routes


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "bus_routes_search.json"


with open(DATA_FILE, "r", encoding="utf-8") as file:
    routes = json.load(file)


# --------------------------------------------------
# INDEXES
# --------------------------------------------------

# stop -> buses
stop_to_buses = defaultdict(set)

# bus -> stops
bus_to_stops = {}

# lowercase stop -> original stop name
stop_names = {}


for route in routes:

    bus = route["bus_no"]
    stops = route["stops"]

    bus_to_stops[bus] = stops

    for stop in stops:

        stop_key = stop.strip().lower()

        stop_to_buses[stop_key].add(bus)
        stop_names[stop_key] = stop


# --------------------------------------------------
# FIND ALL TRANSFER ROUTES
# --------------------------------------------------

def find_all_paths(source, destination, max_transfers=3):

    source = source.strip().lower()
    destination = destination.strip().lower()

    if source not in stop_to_buses:
        return []

    if destination not in stop_to_buses:
        return []


    all_paths = []
    found_buses = set()


    def dfs(
        current_stop,
        used_buses,
        transfers,
        journey
    ):

        # ------------------------------------------
        # DESTINATION
        # ------------------------------------------

        if current_stop == destination:

            all_paths.append(journey.copy())
            found_buses.update(used_buses)
            return


        # ------------------------------------------
        # TRANSFER LIMIT
        # ------------------------------------------

        if transfers >= max_transfers:
            return

        direct_buses = [
            bus
            for bus in find_direct_routes(
                stop_names[current_stop],
                stop_names[destination]
            )
            if bus not in used_buses and bus not in found_buses
        ]

        if direct_buses:
            bus = sorted(direct_buses)[0]
            journey.append({
                "bus": bus,
                "from": stop_names[current_stop],
                "to": stop_names[destination]
            })
            all_paths.append(journey.copy())
            found_buses.update(used_buses | {bus})
            journey.pop()

            return


        # ------------------------------------------
        # BUSES AVAILABLE AT CURRENT STOP
        # ------------------------------------------

        for bus in sorted(stop_to_buses[current_stop]):

            # Don't use the same bus twice
            if bus in used_buses or bus in found_buses:
                continue


            # --------------------------------------
            # FIND USEFUL STOPS ON THIS BUS
            # --------------------------------------

            for stop in bus_to_stops[bus]:

                next_stop = stop.strip().lower()


                if next_stop == current_stop:
                    continue


                # We only care about:
                #
                # 1. destination
                # 2. stops where another bus exists
                #

                if next_stop != destination:

                    available_buses = stop_to_buses[next_stop]

                    # No other bus here → not useful
                    if len(available_buses - {bus}) == 0:
                        continue


                # ----------------------------------
                # CREATE BUS LEG
                # ----------------------------------

                leg = {
                    "bus": bus,
                    "from": stop_names[current_stop],
                    "to": stop_names[next_stop]
                }


                journey.append(leg)


                # ----------------------------------
                # DESTINATION
                # ----------------------------------

                if next_stop == destination:

                    all_paths.append(journey.copy())
                    found_buses.update(used_buses | {bus})


                else:

                    dfs(
                        next_stop,
                        used_buses | {bus},
                        transfers + 1,
                        journey
                    )


                # ----------------------------------
                # BACKTRACK
                # ----------------------------------

                journey.pop()

                if used_buses and found_buses.intersection(used_buses):
                    return

                if bus in found_buses:
                    break


    # ----------------------------------------------
    # START
    # ----------------------------------------------

    dfs(
        source,
        set(),
        0,
        []
    )


    return all_paths