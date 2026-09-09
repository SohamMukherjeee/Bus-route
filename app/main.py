from app.graph import route_graph
from langgraph.types import Command


config = {
    "configurable": {
        "thread_id": "bus_user_1"
    }
}


first_query = True

while True:

    query = input("You: ")

    if query.lower() in {"exit", "quit"}:
        break

    if first_query:

        result = route_graph.invoke(
            {
                "user_query": query,
                "source": "",
                "destination": "",
                "last_destination": "",
                "routes": [],
                "answer": "",
                "confidence": "",
                "suggestions": [],
                "awaiting_clarification": False,
                "query_valid": True,
                "intent": ""

            },
            config=config
        )

        first_query = False

    else:

        result = route_graph.invoke(
            {
                "user_query": query
            },
            config=config
        )

    if "__interrupt__" in result:

        interrupt_data = result["__interrupt__"][0]

        print("\n" + interrupt_data.value)

        selection = input("You: ")

        result = route_graph.invoke(
            Command(resume=selection),
            config=config
        )

    print("\n" + result["answer"])