from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from src.agentic_rag.agents.state import AgentState
# from src.agentic_rag.agents.nodes.planner import planner_node
# from src.agentic_rag.agents.nodes.retriever import retrieve_node
# from src.agentic_rag.agents.nodes.responder import generate_node

from src.agentic_rag.agents.nodes import planner_node, retriever_node, responder_node



import sqlite3
from langgraph.checkpoint.sqlite import SqliteSaver


workflow=StateGraph(AgentState)


workflow.add_node("planner", planner_node)
workflow.add_node("retriever",retriever_node)
workflow.add_node("responder",responder_node)


def route_planner(state:AgentState):
    """
    Routes the workflow based on the planner's decision.
    """

    query = state.get("current_query", "")
    if query.strip().upper() == "CONVERSATIONAL":
        return "responder"
    return "retriever"


workflow.set_entry_point("planner")


workflow.add_conditional_edges(
    "planner",
    route_planner,
    {
        "retriever":"retriever",
        "responder":"responder"
    }
)


workflow.add_edge("retriever","responder")
workflow.add_edge("responder",END)



conn = sqlite3.connect(
    "checkpoints.db",
    check_same_thread=False
)


checkpointer = SqliteSaver(conn)

rag_agent=workflow.compile(checkpointer=checkpointer)