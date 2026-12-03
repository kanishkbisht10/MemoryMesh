"""Phase 0: Cycle detection and prevention on the dependency graph."""

from __future__ import annotations

import networkx as nx


def _dependency_subgraph(graph: nx.Graph) -> nx.DiGraph:
    """Build a simple DiGraph containing only 'depends_on' edges (or all edges for plain DiGraphs)."""
    sub = nx.DiGraph()
    for node_id, attrs in graph.nodes(data=True):
        sub.add_node(node_id, **attrs)

    if graph.is_multigraph():
        for u, v, data in graph.edges(data=True):
            etype = data.get("edge_type", "depends_on")
            if etype == "depends_on":
                sub.add_edge(u, v)
    else:
        for u, v, data in graph.edges(data=True):
            etype = data.get("edge_type")
            if etype is None or etype == "depends_on":
                sub.add_edge(u, v)
    return sub


def would_create_cycle(graph: nx.Graph, src: str, dst: str) -> bool:
    """Return True if adding depends_on edge src -> dst would introduce a cycle."""
    if src == dst:
        return True
    sub = _dependency_subgraph(graph)
    if src not in sub or dst not in sub:
        return False
    return nx.has_path(sub, dst, src)


def find_cycles(graph: nx.Graph) -> list[list[str]]:
    """Return all simple cycles in the dependency subgraph."""
    sub = _dependency_subgraph(graph)
    return list(nx.simple_cycles(sub))
