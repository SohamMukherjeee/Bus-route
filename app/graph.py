import json
from typing import TypedDict
from dotenv import load_dotenv
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from rapidfuzz import process, fuzz
from langgraph.checkpoint.memory import InMemorySaver
from routing import direct
from routing import paths
from langgraph.types import interrupt

load_dotenv()  # Load environment variables from .env file



with open("data/valid_stops.json", "r", encoding="utf-8") as f:
    VALID_STOPS = set(json.load(f))

# -----------------------------
# State
# -----------------------------

class RouteState(TypedDict):
    user_query: str
    source: str
    destination: str
    last_destination: str
    routes: list
    answer: str
    confidence: str
    suggestions: list
    awaiting_clarification: bool
# -----------------------------
# LLM structured output
# -----------------------------

class LocationExtraction(BaseModel):
    source: str = Field(description="Starting bus stop")
    destination: str = Field(description="Destination bus stop")


llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0
)

extractor = llm.with_structured_output(LocationExtraction)
# -----------------------------
# will check if the location proper or not
# -----------------------------

def resolve_stop(stop: str):

    stop = stop.strip()

    # Exact case-insensitive match
    for valid_stop in VALID_STOPS:
        if stop.lower() == valid_stop.lower():
            return {
                "stop": valid_stop,
                "score": 100,
                "second_score": 0,
                "suggestions": []
            }

    result = process.extract(
        stop,
        VALID_STOPS,
        scorer=fuzz.WRatio,
        limit=3
    )

    if not result:
        return None

    best_match, best_score, _ = result[0]
    second_score = result[1][1] if len(result) > 1 else 0

    if best_score < 60:
        suggestions = []
    else:
        suggestions = [match[0] for match in result]

    if best_score < 70:
        return {
            "stop": None,
            "score": best_score,
            "second_score": second_score,
            "suggestions": suggestions
        }

    return {
        "stop": best_match,
        "score": best_score,
        "second_score": second_score,
        "suggestions": suggestions
    }

def resolve_stops(state: RouteState):

    source_result = resolve_stop(state["source"])
    destination_result = resolve_stop(state["destination"])

    if (
        source_result is None
        or destination_result is None
        or source_result["stop"] is None
        or destination_result["stop"] is None
    ):
        suggestions = []

        if destination_result:
            suggestions = destination_result["suggestions"]

        return {
            "source": state["source"],
            "destination": state["destination"],
            "confidence": "invalid",
            "suggestions": suggestions,
            "awaiting_clarification": bool(suggestions)
        }

    if (
        source_result["score"] < 90
        or destination_result["score"] < 90
    ):
        return {
            "source": source_result["stop"],
            "destination": destination_result["stop"],
            "confidence": "uncertain",
            "suggestions": destination_result["suggestions"],
            "awaiting_clarification": True
        }

    return {
        "source": source_result["stop"],
        "destination": destination_result["stop"],
        "confidence": "high",
        "suggestions": [],
        "awaiting_clarification": False
    }

# -----------------------------
# Node 1: Extract locations
# -----------------------------

def extract_locations(state: RouteState):

    response = extractor.invoke(
        f"""
        Extract the source and destination bus stops from this query.

        Current query:
        {state["user_query"]}

        Do not invent locations.
        """
    )

    source = response.source
    destination = response.destination

    query = state["user_query"].lower()

    # Resolve conversational reference
    if (
        any(word in query for word in [
            "from there",
            "there to",
            "from that place",
            "that place to"
        ])
        and state.get("last_destination")
    ):
        source = state["last_destination"]

    return {
        "source": source,
        "destination": destination
    }

# -----------------------------
# Nodes: Find routes
# -----------------------------

# -----------------------------
# Node 2: Search direct routes
# -----------------------------

def direct_search(state: RouteState):

    routes = direct.find_direct_routes(
        state["source"],
        state["destination"]
    )

    return {
        "routes": routes
    }


# -----------------------------
# Node 3: Search all paths
# -----------------------------

def all_paths_search(state: RouteState):

    routes = paths.find_all_paths(
        state["source"],
        state["destination"]
    )

    return {
        "routes": routes
    }

# -----------------------------
# Conditional routing [if no direct routes found]
# -----------------------------

def route_decision(state: RouteState):

    if state["routes"]:
        return "direct_found"

    return "find_all_paths"

# -----------------------------
# If No routes found
# -----------------------------

def no_route(state: RouteState):
    return {
        "answer": (
            f"No route found from "
            f"{state['source']} to {state['destination']}."
        )
    }
# -----------------------------
# Conditional routing [if no routes found]
# -----------------------------
def paths_decision(state: RouteState):

    if state["routes"]:
        return "routes_found"

    return "no_route"
#-----------------------------
# If the stops are not clear, ask for clarification
#-----------------------------

def clarification(state: RouteState):

    suggestions = state["suggestions"]

    if not suggestions:
        return {
            "answer": (
                f"I couldn't identify "
                f"'{state['destination']}' as a valid bus stop. "
                f"Please provide a valid bus stop name."
            )
        }

    message = (
        f"I couldn't confidently identify '{state['destination']}'.\n\n"
        "Did you mean:\n"
        + "\n".join(
            f"{i + 1}. {stop}"
            for i, stop in enumerate(suggestions)
        )
    )

    selection = interrupt(message)

    return {
        "answer": "",
        "destination": suggestions[int(selection) - 1],
        "confidence": "high"
    }

#-----------------------------
# clarification decision
#-----------------------------
def stop_decision(state: RouteState):

    if state["confidence"] == "high":
        return "resolved"

    if state["confidence"] == "uncertain":
        return "clarification"

    return "invalid"

def clarification_selected(state: RouteState):

    return {
        "confidence": "high"
    }

# -----------------------------
# Node 4: Generate final answer
# -----------------------------

def generate_answer(state: RouteState):

    source = state["source"]
    destination = state["destination"]
    routes = state["routes"]

    response = llm.invoke(
        f"""
        You are a Kolkata bus route assistant.

        The routing engine has already calculated the valid routes.
        DO NOT invent, modify, optimize, or remove any bus route.

        Convert the routes below into a clear and easy-to-read
        answer for the user.

        Source: {source}
        Destination: {destination}

        Routes found:
        {routes}

        Rules:
        - Mention every route found.
        - Preserve the exact bus names/numbers.
        - Preserve the exact sequence of buses.
        - Clearly explain where the passenger needs to change buses.
        - If there is only one route, present it as one option.
        - Do not mention internal code, algorithms, LangGraph, or
          the routing engine.
        """
    )

    return {
        "answer": response.content,
        "last_destination": destination
    }

# -----------------------------
# Build LangGraph
# -----------------------------

builder = StateGraph(RouteState)

builder.add_node(
    "extract_locations",
    extract_locations
)
builder.add_node("resolve_stops", 
                 resolve_stops
)
builder.add_node("clarification",
                  clarification
)
builder.add_node(
    "direct_search",
direct_search
)
builder.add_node(
    "generate_answer",
    generate_answer
)
builder.add_node(
    "all_paths_search",
    all_paths_search
)
builder.add_node(
    "no_route",
    no_route
)

## Start building the graph


builder.add_edge(
    START,
    "extract_locations"
)

builder.add_edge(
    "extract_locations",
    "resolve_stops"
)

builder.add_conditional_edges(
    "resolve_stops",
    stop_decision,
    {
        "resolved": "direct_search",
        "clarification": "clarification",
        "invalid": "clarification"
    }
)
builder.add_edge(
    "clarification",
    "direct_search"
)

builder.add_conditional_edges(
    "direct_search",
    route_decision,{
        "direct_found": "generate_answer",
        "find_all_paths": "all_paths_search"
    }
)
builder.add_conditional_edges(
    "all_paths_search",
    paths_decision,
    {
        "routes_found": "generate_answer",
        "no_route": "no_route"
    }
)
builder.add_edge(
    "generate_answer",
    END
)
builder.add_edge(
    "no_route",
    END
)
checkpointer = InMemorySaver()
route_graph = builder.compile(checkpointer=checkpointer)