import json


INPUT_FILE = "data/bus_routes_search.json"
OUTPUT_FILE = "data/valid_stops.json"


with open(INPUT_FILE, "r", encoding="utf-8") as f:
    bus_data = json.load(f)


# Extract unique stops
valid_stops = {
    stop
    for route in bus_data
    for stop in route["stops"]
}


# Sort for consistent output
valid_stops = sorted(valid_stops)


with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(valid_stops, f, ensure_ascii=False, indent=2)


print(f"Created {OUTPUT_FILE}")
print(f"Total unique stops: {len(valid_stops)}")