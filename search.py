import json


with open("bus_routes_search.json", "r", encoding="utf-8") as file:
    routes = json.load(file)


source = input("Enter source: ")
destination = input("Enter destination: ")


results = []

for route in routes:

    stops = route["stops"]

    if source in stops and destination in stops:
        results.append(route["bus_no"])
    

if len(results) == 0:
    print("No bus routes found.")
else:
    print(results)