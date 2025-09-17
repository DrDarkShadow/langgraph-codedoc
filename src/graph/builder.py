from langgraph.graph import StateGraph, END
from src.graph.state import DocumentationState
from src.agents import (initial_cloner, doc_generator, doc_updater, 
                        git_monitor, diff_parser, snippet_generator)
from src.utils.logger import logger

def decide_workflow(state: DocumentationState):
    """
    Checks the state to decide which path to take. This is the core routing logic.
    """
    logger.info("--- 🧭 Making a decision based on repository state ---")
    
    # --- FIX: ALWAYS USE .get() TO SAFELY ACCESS THE STATE DICTIONARY ---
    # Yeh sunishchit karega ki hum hamesha state se sahi value padhein.
    if state.is_incremental_update is True:
        logger.info("  [DECISION] -> Path: Incremental Update")
        return "git_monitor"
    else:
        logger.info("  [DECISION] -> Path: Initial Documentation")
        return "doc_generator"

def build_graph():
    """Builds and compiles the LangGraph workflow."""
    workflow = StateGraph(DocumentationState)

    # --- Nodes Define Karein ---
    workflow.add_node("initial_cloner", initial_cloner.initial_clone_and_read)
    workflow.add_node("git_monitor", git_monitor.git_monitor)
    workflow.add_node("diff_parser", diff_parser.diff_parser)
    workflow.add_node("snippet_generator", snippet_generator.snippet_generator)
    workflow.add_node("doc_generator", doc_generator.document_generator)
    workflow.add_node("doc_updater", doc_updater.doc_updater)

    # --- Edges (Flow) Define Karein ---
    workflow.set_entry_point("initial_cloner")

    # Conditional routing ab aache se kaam karega
    workflow.add_conditional_edges(
        "initial_cloner",
        decide_workflow,
        {
            "git_monitor": "git_monitor",
            "doc_generator": "doc_generator"
        }
    )
    
    # Initial run wala raasta
    workflow.add_edge("doc_generator", "doc_updater")
    
    # Incremental update wala raasta
    workflow.add_edge("git_monitor", "diff_parser")
    workflow.add_edge("diff_parser", "snippet_generator")
    workflow.add_edge("snippet_generator", "doc_updater")

    # Aakhri node
    workflow.add_edge("doc_updater", END)

    app = workflow.compile()
    
    try:
        app.get_graph().draw_mermaid_png(output_file_path="graph_visualization.png")
    except Exception:
        pass # Ignore if graphviz is not installed

    return app