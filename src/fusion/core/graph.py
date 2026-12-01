"""Entity graph: who stands behind a launch platform. Registered owners are often leasing firms linked to dozens of
assets, so links are scored by path strength and down-weighted by how connected the intermediate nodes are."""

from __future__ import annotations

import math
from collections.abc import Iterable
from itertools import pairwise

import networkx as nx

from fusion.core.schemas import EntityLink

CONTROL = ("manages", "director_of")   # link(a, b, "manages") reads: b manages a
EDGE_WEIGHT = {"owns": 0.6, "registered_owner": 0.4, "charters": 0.9, "rents": 0.9, "manages": 0.8, "director_of": 0.7,
               "shares_address": 0.5, "prior_incident": 0.9}


class EntityGraph:
    def __init__(self) -> None:
        self.g = nx.Graph()

    def add_entity(self, entity_id: str, kind: str, **attrs: object) -> None:
        self.g.add_node(entity_id, kind=kind, **attrs)

    def add_link(self, a: str, b: str, relation: str, evidence_id: str) -> None:
        if relation not in EDGE_WEIGHT:
            raise ValueError(f"unknown relation {relation}")
        self.g.add_edge(a, b, relation=relation, evidence=evidence_id, src=a)

    @classmethod
    def from_records(cls, entities: Iterable[dict[str, object]], links: Iterable[dict[str, object]]) -> EntityGraph:
        eg = cls()
        for e in entities:
            eg.add_entity(str(e["id"]), str(e["kind"]))
        for link in links:
            eg.add_link(str(link["a"]), str(link["b"]), str(link["relation"]), str(link["evidence"]))
        return eg

    def links_from(self, start: str, kinds: tuple[str, ...] = ("company",), max_hops: int = 3, top: int = 3) -> list[EntityLink]:
        """Companies reachable from a platform, scored by the strongest path. Each hop through a node with many links
        costs more: a leasing company that owns 30 boats says little about who used one of them."""
        if start not in self.g:
            return []
        best: dict[str, tuple[float, list[str]]] = {}
        for target in self.g.nodes:
            if target == start or self.g.nodes[target].get("kind") not in kinds:
                continue
            for path in nx.all_simple_paths(self.g, start, target, cutoff=max_hops):
                s = 1.0
                for a, b in pairwise(path):
                    s *= EDGE_WEIGHT[self.g.edges[a, b]["relation"]]
                for mid in path[1:]:
                    s /= 1 + math.log(max(1, self.g.degree[mid]))
                if target not in best or s > best[target][0]:
                    best[target] = (s, path)
        # front companies pass their weight to whoever controls them: the operator behind a shell is the answer
        scores = {k: v[0] for k, v in best.items()}
        paths = {k: v[1] for k, v in best.items()}
        for c in sorted(best, key=lambda k: -best[k][0]):
            for ctrl in self.controllers(c):
                if ctrl in scores:
                    scores[ctrl] += scores[c] * 0.9
                    scores[c] *= 0.1
        ranked = sorted(((k, (scores[k], paths[k])) for k in scores), key=lambda kv: -kv[1][0])[:top]
        if not ranked:
            return []
        total = sum(v[0] for _, v in ranked)
        return [EntityLink(entity_id=k, path=self._evidence_path(v[1]), score=round(v[0] / total, 3)) for k, v in ranked]

    def controllers(self, node: str) -> list[str]:
        return [m for m in self.g.neighbors(node) if self.g.edges[node, m]["relation"] in CONTROL and self.g.edges[node, m]["src"] == node]

    def _evidence_path(self, nodes: list[str]) -> list[str]:
        out = [nodes[0]]
        for a, b in pairwise(nodes):
            out += [f"{self.g.edges[a, b]['relation']}({self.g.edges[a, b]['evidence']})", b]
        return out
