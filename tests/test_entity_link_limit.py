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


class RankedGraph(Graph):
    """Relation E{i} has i links and weight (i % 5); details reads are recorded."""

    def __init__(self, n):
        super().__init__({"Fence": [("Fence", f"E{i:03d}") for i in range(n)]})
        self.detail_reads = []

    @staticmethod
    def _i(a, b):
        return int((a if a.startswith("E") else b)[1:])

    async def get_edges_batch(self, pairs):
        self.detail_reads.append(len(pairs))
        return {(p["src"], p["tgt"]): {"weight": float(self._i(p["src"], p["tgt"]) % 5), "description": "d"}
                for p in pairs}

    async def edge_degrees_batch(self, pairs):
        return {p: self._i(*p) // 2 for p in pairs}            # pairs of relations share a link count


def test_only_the_best_linked_relations_are_read_and_the_top_is_unchanged():
    nodes = [{"entity_name": "Fence", "rank": 250}]
    full = asyncio.run(_find_most_related_edges_from_entities(nodes, QueryParam(), RankedGraph(250)))
    graph = RankedGraph(250)
    capped = asyncio.run(_find_most_related_edges_from_entities(
        nodes, QueryParam(max_relations_read=20), graph))
    assert graph.detail_reads == [20]
    assert [e["src_tgt"] for e in capped] == [e["src_tgt"] for e in full[:20]]


def test_ties_at_the_cut_are_read_too():
    nodes = [{"entity_name": "Fence", "rank": 250}]
    graph = RankedGraph(250)
    capped = asyncio.run(_find_most_related_edges_from_entities(
        nodes, QueryParam(max_relations_read=21), graph))
    assert graph.detail_reads == [22]                           # the 21st shares its link count with the 22nd
    assert capped[0]["rank"] == 124


def test_only_entities_over_the_limit_means_no_relations():
    graph = Graph(EDGES)
    edges = asyncio.run(_find_most_related_edges_from_entities(NODES[:1], QueryParam(max_entity_links=300), graph))
    assert edges == [] and graph.asked == []
