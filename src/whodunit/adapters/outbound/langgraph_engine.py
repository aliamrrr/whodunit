from collections.abc import Callable, Mapping
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from whodunit.ports.outbound import Workflow

MOST_TRANSITIONS = 80


class LangGraphEngine:
    def run(
        self, workflow: Workflow, state: Mapping[str, Any], on_state: Callable[[Mapping[str, Any]], None]
    ) -> Mapping[str, Any]:
        graph: StateGraph[Any, Any, Any, Any] = StateGraph(workflow.state_type)
        for name, node in workflow.nodes.items():
            action: Any = node
            graph.add_node(name, action)
        graph.add_edge(START, workflow.start)
        for source, target in workflow.steps.items():
            graph.add_edge(source, target)
        for source, (route, targets) in workflow.choices.items():
            graph.add_conditional_edges(source, route, list(targets))
        graph.add_edge(workflow.last, END)
        compiled = graph.compile(name="whodunit detective")
        latest = state
        options: RunnableConfig = {"recursion_limit": MOST_TRANSITIONS, "run_name": "detective"}
        for latest in compiled.stream(dict(state), options, stream_mode="values"):
            on_state(latest)
        return latest
