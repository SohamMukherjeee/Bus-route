def format_route(result):

    if not result:
        return "No route found."

    if isinstance(result, dict):
        result = [result]

    formatted_routes = []

    for route in result:
        formatted_routes.append(format_single_route(route["path"]))

    return "\n\n".join(
        f"Route {index}:\n{route}"
        for index, route in enumerate(formatted_routes, start=1)
    )


def format_single_route(path):

    if not path:
        return "You are already at the destination."

    legs = []

    # Start first leg
    current_bus = path[0]["bus"]
    start_stop = path[0]["from"]
    end_stop = path[0]["to"]

    for edge in path[1:]:

        bus = edge["bus"]

        # Same bus → extend current leg
        if bus == current_bus:

            end_stop = edge["to"]

        # Different bus → finish old leg
        else:

            legs.append({
                "bus": current_bus,
                "from": start_stop,
                "to": end_stop
            })

            # Start new leg
            current_bus = bus
            start_stop = edge["from"]
            end_stop = edge["to"]

    # Add final leg
    legs.append({
        "bus": current_bus,
        "from": start_stop,
        "to": end_stop
    })

    # -----------------------------------------
    # CREATE HUMAN-READABLE RESPONSE
    # -----------------------------------------

    answer = []

    for i, leg in enumerate(legs):

        if i > 0:
            answer.append(
                f"Transfer at {leg['from']}."
            )

        answer.append(
            f"Take Bus {leg['bus']} "
            f"from {leg['from']} "
            f"to {leg['to']}."
        )

    return "\n".join(answer)