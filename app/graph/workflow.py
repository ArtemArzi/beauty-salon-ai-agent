from langgraph.graph import StateGraph, END
from app.state.schema import AgentState
from app.graph.nodes.guard import guard_node
from app.graph.nodes.supervisor import supervisor_node
from app.graph.nodes.wizard import wizard_node
from app.graph.nodes.slot_hunter import slot_hunter_node
from app.graph.nodes.booking_manager import booking_manager_node
from app.graph.nodes.advisor import advisor_node
from app.graph.nodes.speaker import speaker_node
from app.graph.nodes.wishlist import wishlist_node

from app.db.checkpointer import SupabaseCheckpointer

def create_graph():
    workflow = StateGraph(AgentState)

    # Add Nodes
    workflow.add_node("Guard", guard_node)
    workflow.add_node("Supervisor", supervisor_node)
    workflow.add_node("BookingWizard", wizard_node)
    workflow.add_node("SlotHunter", slot_hunter_node)
    workflow.add_node("BookingManager", booking_manager_node)
    workflow.add_node("Advisor", advisor_node)
    workflow.add_node("Wishlist", wishlist_node)
    workflow.add_node("Speaker", speaker_node)

    # Set Entry Point
    workflow.set_entry_point("Guard")

    # Guard Routing
    workflow.add_conditional_edges(
        "Guard",
        lambda state: state.get("next", "Supervisor"), # Default to Supervisor
        {
            "Supervisor": "Supervisor",
            "END": END
        }
    )

    # Supervisor Routing
    workflow.add_conditional_edges(
        "Supervisor",
        lambda state: state["next"],
        {
            "BookingWizard": "BookingWizard",
            "BookingManager": "BookingManager",
            "Advisor": "Advisor",
            "Speaker": "Speaker"
        }
    )

    # Booking Wizard Routing
    workflow.add_conditional_edges(
        "BookingWizard",
        lambda state: state["next"],
        {
            "SlotHunter": "SlotHunter",
            "Speaker": "Speaker"
        }
    )

    # Slot Hunter -> Speaker
    workflow.add_edge("SlotHunter", "Speaker")

    # Booking Manager -> Speaker
    workflow.add_edge("BookingManager", "Speaker")

    # Advisor -> Speaker
    workflow.add_edge("Advisor", "Speaker")

    # Wishlist -> Speaker
    workflow.add_edge("Wishlist", "Speaker")

    # Speaker -> End
    workflow.add_edge("Speaker", END)

    checkpointer = SupabaseCheckpointer()
    return workflow.compile(checkpointer=checkpointer)

app_graph = create_graph()
