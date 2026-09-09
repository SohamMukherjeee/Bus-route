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
    query_valid: bool
    intent: str

# -----------------------------
# LLM structured output
# -----------------------------

class LocationExtraction(BaseModel):
    source: str = Field(description="Starting bus stop")
    destination: str = Field(description="Destination bus stop")

class IntentDetection(BaseModel):
    intent: str = Field(
        description="The user's intent: route, greeting, thanks, goodbye, or other"
    )

llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0
)

extractor = llm.with_structured_output(LocationExtraction)
intent_llm = llm.with_structured_output(IntentDetection)

## will checke the intent of the query, if it is not a route query, will return a message to the user
def detect_intent(state: RouteState):
    query = state["user_query"].strip()

    result = intent_llm.invoke(
        f"""
Classify the user's message into exactly one of these intents:

- route: User wants to travel from one location to another.
- greeting: User is saying hello or starting a conversation.
- thanks: User is thanking the assistant.
- goodbye: User wants to end the conversation.
- other: Anything else.

User message:
{query}
"""
    )

    intent = result.intent.lower().strip()

    if intent not in {"route", "greeting", "thanks", "goodbye", "other"}:
        intent = "other"

    return {"intent": intent}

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

        User query:
        {state["user_query"]}

        Examples:

        "How do I go from Badartala to Mukundapur?"
        source = Badartala
        destination = Mukundapur

        "I want to go from Mukundapur to Badartala"
        source = Mukundapur
        destination = Badartala

        "Mukundapur from Badartala"
        source = Badartala
        destination = Mukundapur

        "What about from there to Jadavpur?"
        source = there
        destination = Jadavpur

        If the query is not asking for a journey between
        two locations, return empty strings.

        Do not invent locations.
        """
    )

    source = response.source.strip()
    destination = response.destination.strip()

    query = state["user_query"].lower()

    # Resolve "there"
    if (
        any(phrase in query for phrase in [
            "from there",
            "there to",
            "from that place",
            "that place to"
        ])
        and state.get("last_destination")
    ):
        source = state["last_destination"]

    # Not a route query
    if not source or not destination:

        return {
            "source": "",
            "destination": "",
            "query_valid": False,
            "answer": (
                "I can help you find bus routes. "
                "Please provide a starting point and destination."
            )
        }

    return {
        "source": source,
        "destination": destination,
        "query_valid": True,
        "answer": ""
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

#-----------------------------
# Validate query
#-----------------------------
def validate_query(state: RouteState):

    query = state["user_query"].strip()

    if not query:
        return {
            "answer": (
                "Please enter a bus route query, "
                "for example: "
                "'How do I go from Badartala to Mukundapur?'"
            ),
            "query_valid": False
        }

    return {
        "query_valid": True
    }

def query_decision(state: RouteState):

    if state["query_valid"]:
        return "valid_query"

    return "invalid_query"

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

def extraction_decision(state: RouteState):

    if state["query_valid"]:
        return "valid"

    return "invalid"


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

#-----------------------------
# Related to intention detection
#-----------------------------
def intent_decision(state: RouteState):
    return state["intent"]

def greeting(state: RouteState):
    return {
        "answer": (
            "Hello! I can help you find bus routes. "
            "Tell me your starting point and destination."
        )
    }


def thanks(state: RouteState):
    return {
        "answer": "You're welcome! Safe travels."
    }


def goodbye(state: RouteState):
    return {
        "answer": "Goodbye! Safe travels."
    }


def other(state: RouteState):
    return {
        "answer": (
            "I can help you find bus routes. "
            "Please provide a starting point and destination."
        )
    }

# -----------------------------
# Build LangGraph
# -----------------------------

builder = StateGraph(RouteState)

builder.add_node(
    "extract_locations",
    extract_locations
)
builder.add_node(
    "validate_query",
    validate_query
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
builder.add_node("detect_intent", detect_intent)
builder.add_node("greeting", greeting)
builder.add_node("thanks", thanks)
builder.add_node("goodbye", goodbye)
builder.add_node("other", other)

## Start building the graph


builder.add_edge(
    START,
    "validate_query"
)
builder.add_conditional_edges(
    "validate_query",
    query_decision,
    {
        "valid_query": "detect_intent",
        "invalid_query": END
    }
)
builder.add_conditional_edges(
    "detect_intent",
    intent_decision,
    {
        "route": "extract_locations",
        "greeting": "greeting",
        "thanks": "thanks",
        "goodbye": "goodbye",
        "other": "other"
    }
)
builder.add_edge("greeting", END)
builder.add_edge("thanks", END)
builder.add_edge("goodbye", END)
builder.add_edge("other", END)

builder.add_conditional_edges(
    "extract_locations",
    extraction_decision,
    {
        "valid": "resolve_stops",
        "invalid": END
    }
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