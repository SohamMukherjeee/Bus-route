from routing import direct

while True:
    source = input("Enter source stop: ")
    destination = input("Enter destination stop: ")
    direct_routes = direct.find_direct_routes(source, destination)
    if direct_routes:
        print(f"Direct bus routes from {source} to {destination}: {', '.join(direct_routes)}")
    else:
        print(f"No direct bus routes found from {source} to {destination}.")
        