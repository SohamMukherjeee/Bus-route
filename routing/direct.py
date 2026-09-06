import json


from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = BASE_DIR / "data" / "bus_routes_search.json"


with open(DATA_FILE, "r", encoding="utf-8") as file:
    routes = json.load(file)
    
def find_direct_routes(source, destination):
    results = []

    source = source.strip().lower()
    destination = destination.strip().lower()

    for route in routes:
        stops = [stop.strip().lower() for stop in route["stops"]]

        if source in stops and destination in stops:
            bus = route["bus_no"]

            if bus not in results:
                results.append(bus)

    return results
