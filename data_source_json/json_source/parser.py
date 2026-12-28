"""Pretvara JSON dokument u graf (graph_api.Graph).

Pravila preslikavanja:

* Svaki JSON objekat je cvor. Grane idu od roditelja ka ugnezdenom objektu
  (labela grane je naziv atributa) i od objekta ka objektu na koji referencira.
* Skalarne vrednosti su atributi cvora i cuvaju pravi tip: int, float, str.
  Stringovi u formatu YYYY-MM-DD postaju date, true/false postaju "true"/"false",
  a null se preskace.
* Lista skalara postaje jedan atribut (vrednosti spojene zarezom).
* Identifikator objekta je vrednost atributa `id_key` (podrazumevano "@id").
  Objekti bez njega dobijaju identifikator po putanji ($, $.children[0], ...).
* Referenca na objekat (to omogucava cikluse) moze biti:
    - string koji je jednak nekom "@id" (npr. "parent": "28dd..."), ili
    - objekat koji ima samo atribut `ref_key` (npr. {"@ref": "28dd..."}).
  Referenca moze da pokazuje i na objekat koji se pojavljuje kasnije u dokumentu.
"""
import re
from datetime import date
from typing import Any, Dict, List, Optional, Set, Tuple

from graph_api import AttributeValue, Edge, Graph, GraphError, Node

DEFAULT_ID_KEY = "@id"
DEFAULT_REF_KEY = "@ref"

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class JsonGraphError(ValueError):
    """JSON dokument ne moze da se pretvori u graf."""


def convert_scalar(value: Any) -> Optional[AttributeValue]:
    """Pretvara JSON skalar u tip koji model podrzava (None znaci: preskoci)."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        if _ISO_DATE.match(value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                return value
        return value
    return str(value)


class _Builder:
    def __init__(self, id_key: str, ref_key: str):
        self.id_key = id_key
        self.ref_key = ref_key
        self.graph = Graph(directed=True)
        self.explicit_ids: Set[str] = set()
        self._edge_count = 0
        # reference na objekat koje se razresavaju tek kad su svi cvorovi napravljeni
        self._hard_refs: List[Tuple[Node, str, str]] = []
        self._soft_refs: List[Tuple[Node, str, List[AttributeValue], bool]] = []

    # ---- dodavanje cvorova i grana ----
    def add_object(self, obj: Dict[str, Any], path: str,
                   parent: Optional[Node] = None, label: Optional[str] = None) -> Node:
        node_id, used_id = self._node_id(obj, path)
        node = Node(node_id)
        try:
            self.graph.add_node(node)
        except GraphError:
            raise JsonGraphError(f"Vise objekata ima isti identifikator '{node_id}'")
        if used_id:
            self.explicit_ids.add(node_id)
        if parent is not None:
            self._add_edge(parent, node, label)
        for key, value in obj.items():
            if used_id and key == self.id_key:
                continue
            self._add_member(node, key, value, f"{path}.{key}")
        return node

    def _node_id(self, obj: Dict[str, Any], path: str) -> Tuple[str, bool]:
        raw = obj.get(self.id_key)
        if isinstance(raw, (str, int)) and not isinstance(raw, bool) and str(raw) != "":
            return str(raw), True
        return path, False

    def _is_reference(self, value: Any) -> bool:
        if not isinstance(value, dict) or len(value) != 1 or self.ref_key not in value:
            return False
        target = value[self.ref_key]
        return isinstance(target, (str, int)) and not isinstance(target, bool)

    def _add_edge(self, source: Node, target: Node, label: Optional[str]) -> None:
        self._edge_count += 1
        attributes = {"label": label} if label else None
        self.graph.add_edge(Edge(f"e{self._edge_count}", source, target, attributes))

    def _add_member(self, node: Node, key: str, value: Any, path: str) -> None:
        if isinstance(value, dict):
            if self._is_reference(value):
                self._hard_refs.append((node, key, str(value[self.ref_key])))
            else:
                self.add_object(value, path, node, key)
        elif isinstance(value, list):
            scalars: List[AttributeValue] = []
            for index, item in enumerate(value):
                item_path = f"{path}[{index}]"
                if isinstance(item, dict) or isinstance(item, list):
                    self._add_member(node, key, item, item_path)
                else:
                    converted = convert_scalar(item)
                    if converted is not None:
                        scalars.append(converted)
            if scalars:
                self._soft_refs.append((node, key, scalars, True))
        else:
            converted = convert_scalar(value)
            if converted is not None:
                self._soft_refs.append((node, key, [converted], False))

    # ---- razresavanje referenci ----
    def resolve_references(self) -> None:
        for node, key, target_id in self._hard_refs:
            target = self.graph.get_node(target_id)
            if target is None:
                raise JsonGraphError(
                    f"Referenca '{key}' pokazuje na nepostojeci objekat '{target_id}'"
                )
            self._add_edge(node, target, key)

        for node, key, items, is_list in self._soft_refs:
            remaining: List[AttributeValue] = []
            for item in items:
                is_reference = (isinstance(item, str) and item in self.explicit_ids
                                and item != node.node_id)
                if is_reference:
                    self._add_edge(node, self.graph.get_node(item), key)
                else:
                    remaining.append(item)
            if not remaining:
                continue
            if is_list:
                node.set_attribute(key, ", ".join(str(item) for item in remaining))
            else:
                node.set_attribute(key, remaining[0])


def build_graph(document: Any, id_key: str = DEFAULT_ID_KEY,
                ref_key: str = DEFAULT_REF_KEY) -> Graph:
    """Pretvara parsirani JSON dokument u usmeren graf.

    Baca JsonGraphError ako dokument ne sadrzi nijedan objekat ili ima
    neispravne reference.
    """
    builder = _Builder(id_key, ref_key)
    if isinstance(document, dict):
        builder.add_object(document, "$")
    elif isinstance(document, list):
        for index, item in enumerate(document):
            if isinstance(item, dict):
                builder.add_object(item, f"$[{index}]")
    else:
        raise JsonGraphError("Koren JSON dokumenta mora biti objekat ili lista objekata")

    if not builder.graph.nodes:
        raise JsonGraphError("JSON dokument ne sadrzi nijedan objekat")
    builder.resolve_references()
    return builder.graph
