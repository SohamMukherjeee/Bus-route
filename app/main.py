from routing.paths import find_all_paths
from routing.direct import find_direct_routes

source = "Airport"
destination = "Airport"
if source is None or destination is None:
    print("Source and destination must be provided.")
    exit(1)
    
if source == destination:
    print("Source and destination are the same. No routes needed.")
    exit(0)

direct_routes = find_direct_routes(source, destination)

if direct_routes:
    print(f"Found {len(direct_routes)} direct routes\n")

    for i, route in enumerate(direct_routes, 1):
        print(f"DIRECT ROUTE {i}: {source} --> {destination} (Bus: {route})")
else:
    print("No direct routes found.")
    paths = find_all_paths(
        source,
        destination,
        max_transfers=3
    )


    print(f"Found {len(paths)} paths\n")


    for i, path in enumerate(paths, 1):

        print(f"PATH {i}")

        for step in path:

            print(
                f"{step['from']} "
                f"-- {step['bus']} --> "
                f"{step['to']}"
            )

        print()