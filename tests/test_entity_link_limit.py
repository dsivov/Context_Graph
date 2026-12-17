"""Local search does not expand an entity linked to most of the library.

On the Clark library "Clark Township", "Union County" and "New Jersey" carry about 4,400 relations each.
Every question names them, so local search fetched every one of those relations (and their link counts)
to keep four.
"""
import asyncio

from lightrag.base import QueryParam
from lightrag.operate import _find_most_related_edges_from_entities


class Graph:
    def __init__(self, edges):
        self.edges = edges
        self.asked = []

    async def get_nodes_edges_batch(self, names):
        self.asked.append(list(names))
        return {n: self.edges.get(n, []) for n in names}

    async def get_edges_batch(self, pairs):
        return {(p["src"], p["tgt"]): {"weight": 1.0, "description": "d"} for p in pairs}

    async def edge_degrees_batch(self, pairs):
        return {p: 1 for p in pairs}


EDGES = {
    "Clark Township": [("Clark Township", f"E{i}") for i in range(1000)],
    "Angel Albanese": [("Angel Albanese", "Mayor")],
}
NODES = [{"entity_name": "Clark Township", "rank": 1000}, {"entity_name": "Angel Albanese", "rank": 1}]


def test_an_entity_over_the_limit_is_not_expanded():
    graph = Graph(EDGES)
    edges = asyncio.run(_find_most_related_edges_from_entities(NODES, QueryParam(max_entity_links=300), graph))
    assert graph.asked == [["Angel Albanese"]]
    assert [e["src_tgt"] for e in edges] == [("Angel Albanese", "Mayor")]


def test_without_a_limit_every_entity_is_expanded():
    graph = Graph(EDGES)
    edges = asyncio.run(_find_most_related_edges_from_entities(NODES, QueryParam(), graph))
    assert graph.asked == [["Clark Township", "Angel Albanese"]]
    assert len(edges) == 1001


def test_only_entities_over_the_limit_means_no_relations():
    graph = Graph(EDGES)
    edges = asyncio.run(_find_most_related_edges_from_entities(NODES[:1], QueryParam(max_entity_links=300), graph))
    assert edges == [] and graph.asked == []
