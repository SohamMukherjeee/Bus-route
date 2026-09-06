import heapq
import itertools

from routing.graph import build_graph


def find_all_routes(source, destination, max_transfers=3):

    source = source.strip().lower()
    destination = destination.strip().lower()

    graph = build_graph()

    if source not in graph:
        return []

    if destination not in graph:
        return []

    # --------------------------------------------------
    # PRIORITY QUEUE
    # --------------------------------------------------

    queue_counter = itertools.count()

    queue = [
        (
            0,          # cost
            next(queue_counter),
            source,     # current stop
            None,       # current bus
            0,          # transfers
            [],         # path
            ()          # bus sequence
        )
    ]

    # --------------------------------------------------
    # RESULTS
    # --------------------------------------------------

    results = []

    # Bus combinations already returned
    seen_bus_routes = set()


    while queue:

        (
            cost,
            _queue_order,
            current_stop,
            current_bus,
            transfers,
            path,
            bus_sequence
        ) = heapq.heappop(queue)


        # --------------------------------------------------
        # DESTINATION
        # --------------------------------------------------

        if current_stop == destination:

            # Already found this exact bus combination
            if bus_sequence in seen_bus_routes:
                continue

            seen_bus_routes.add(bus_sequence)

            results.append({
                "cost": cost,
                "transfers": transfers,
                "buses": bus_sequence,
                "path": path
            })

            continue


        # --------------------------------------------------
        # TRANSFER LIMIT
        # --------------------------------------------------

        if transfers > max_transfers:
            continue


        # --------------------------------------------------
        # EXPLORE NEIGHBOURS
        # --------------------------------------------------

        for next_stop, buses in graph[current_stop].items():

            for bus in buses:

                # --------------------------------------------------
                # DON'T REUSE SAME BUS
                # --------------------------------------------------

                if bus in bus_sequence:
                    continue


                # --------------------------------------------------
                # TRANSFER
                # --------------------------------------------------

                if current_bus is None:

                    new_transfers = 0

                else:

                    new_transfers = transfers + 1


                if new_transfers > max_transfers:
                    continue


                # --------------------------------------------------
                # NEW BUS SEQUENCE
                # --------------------------------------------------

                new_bus_sequence = bus_sequence + (bus,)


                # --------------------------------------------------
                # COST
                # --------------------------------------------------

                new_cost = cost + 1


                # --------------------------------------------------
                # PATH
                # --------------------------------------------------

                new_path = path + [
                    {
                        "from": current_stop,
                        "to": next_stop,
                        "bus": bus
                    }
                ]


                # --------------------------------------------------
                # ADD TO QUEUE
                # --------------------------------------------------

                heapq.heappush(
                    queue,
                    (
                        new_cost,
                        next(queue_counter),
                        next_stop,
                        bus,
                        new_transfers,
                        new_path,
                        new_bus_sequence
                    )
                )


    return results