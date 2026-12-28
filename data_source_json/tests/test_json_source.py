import json
from datetime import date
from pathlib import Path

import pytest
from graph_api import DataSourcePlugin, Graph, VisualizerPlugin
from graph_platform import GraphService, PluginLoader

from json_source.parser import JsonGraphError, build_graph
from json_source.plugin import JsonDataSource

DATA = Path(__file__).parent.parent / "data"


def edge_set(graph):
    """Grane kao skup (izvor, odrediste, labela)."""
    return {(e.source.node_id, e.target.node_id, e.get_attribute("label")) for e in graph.edges}


def has_cycle(graph):
    """DFS po usmerenim granama; vraca True ako postoji ciklus."""
    outgoing = {n.node_id: [] for n in graph.nodes}
    for edge in graph.edges:
        outgoing[edge.source.node_id].append(edge.target.node_id)
    state = {}  # 1 = u obradi, 2 = gotov
    for start in outgoing:
        if start in state:
            continue
        stack = [(start, iter(outgoing[start]))]
        state[start] = 1
        while stack:
            node, children = stack[-1]
            for child in children:
                if state.get(child) == 1:
                    return True
                if child not in state:
                    state[child] = 1
                    stack.append((child, iter(outgoing[child])))
                    break
            else:
                state[node] = 2
                stack.pop()
    return False


def write_json(tmp_path, document, name="doc.json"):
    path = tmp_path / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return str(path)


# ---------- plugin ----------

def test_plugin_describes_itself():
    plugin = JsonDataSource()

    assert isinstance(plugin, DataSourcePlugin)
    assert plugin.identifier() == "json_source"
    assert plugin.name() == "JSON"
    required = {p.name: p.required for p in plugin.parameters()}
    assert required == {"path": True, "id_key": False, "ref_key": False}


def test_load_reads_file_and_returns_graph(tmp_path):
    path = write_json(tmp_path, {"Name": "Tom", "Age": 30})

    graph = JsonDataSource().load(path=path)

    assert isinstance(graph, Graph)
    assert graph.directed is True
    assert graph.get_node("$").attributes == {"Name": "Tom", "Age": 30}


def test_load_without_path_raises():
    with pytest.raises(JsonGraphError):
        JsonDataSource().load()


def test_load_missing_file_raises(tmp_path):
    with pytest.raises(JsonGraphError, match="ne moze da se otvori"):
        JsonDataSource().load(path=str(tmp_path / "nema.json"))


def test_load_invalid_json_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ ovo nije json", encoding="utf-8")

    with pytest.raises(JsonGraphError, match="nije ispravan JSON"):
        JsonDataSource().load(path=str(path))


def test_load_accepts_file_with_bom(tmp_path):
    path = tmp_path / "bom.json"
    path.write_text('{"a": 1}', encoding="utf-8-sig")

    graph = JsonDataSource().load(path=str(path))

    assert graph.get_node("$").attributes == {"a": 1}


def test_load_with_custom_id_and_ref_keys(tmp_path):
    document = {"key": "root", "child": {"key": "kid", "up": {"link": "root"}}}
    path = write_json(tmp_path, document)

    graph = JsonDataSource().load(path=path, id_key="key", ref_key="link")

    assert edge_set(graph) == {("root", "kid", "child"), ("kid", "root", "up")}
    assert graph.get_node("root").attributes == {}


def test_empty_optional_parameters_use_defaults(tmp_path):
    path = write_json(tmp_path, {"@id": "a", "self": {"@ref": "a"}})

    graph = JsonDataSource().load(path=path, id_key="", ref_key="")

    assert edge_set(graph) == {("a", "a", "self")}


def test_plugin_works_through_graph_service(tmp_path):
    class Viz(VisualizerPlugin):
        def identifier(self):
            return "viz"

        def name(self):
            return "Viz"

    loader = PluginLoader()
    loader.register_data_source(JsonDataSource())
    loader.register_visualizer(Viz())
    service = GraphService(loader)
    path = write_json(tmp_path, {"Name": "Tom", "child": {"Name": "Ana"}})

    graph = service.load_graph("json_source", path=path)
    html = service.render_graph(graph, "viz")

    assert len(graph.nodes) == 2
    assert 'data-node-id="$"' in html


# ---------- cvorovi i grane ----------

def test_nested_objects_become_nodes_connected_to_parent():
    graph = build_graph({"Name": "root", "child": {"Name": "kid", "grandchild": {"Name": "g"}}})

    assert {n.node_id for n in graph.nodes} == {"$", "$.child", "$.child.grandchild"}
    assert edge_set(graph) == {
        ("$", "$.child", "child"),
        ("$.child", "$.child.grandchild", "grandchild"),
    }


def test_list_of_objects_becomes_nodes_labeled_with_the_key():
    graph = build_graph({"children": [{"Name": "a"}, {"Name": "b"}]})

    assert edge_set(graph) == {
        ("$", "$.children[0]", "children"),
        ("$", "$.children[1]", "children"),
    }
    assert graph.get_node("$.children[1]").attributes == {"Name": "b"}


def test_root_list_creates_one_top_level_node_per_object():
    graph = build_graph([{"Name": "a"}, 5, {"Name": "b"}])

    assert {n.node_id for n in graph.nodes} == {"$[0]", "$[2]"}
    assert graph.edges == []


def test_graph_is_directed():
    assert build_graph({"a": 1}).directed is True


def test_root_must_contain_an_object():
    with pytest.raises(JsonGraphError):
        build_graph(5)
    with pytest.raises(JsonGraphError):
        build_graph([])
    with pytest.raises(JsonGraphError):
        build_graph(["a", "b"])


# ---------- tipovi atributa ----------

def test_scalars_keep_their_types():
    graph = build_graph({"Name": "Tom", "Age": 30, "Height": 1.75, "Born": "1995-07-15"})

    attributes = graph.get_node("$").attributes
    assert attributes == {"Name": "Tom", "Age": 30, "Height": 1.75, "Born": date(1995, 7, 15)}
    assert type(attributes["Age"]) is int
    assert type(attributes["Height"]) is float
    assert type(attributes["Born"]) is date


def test_invalid_date_and_numeric_strings_stay_strings():
    graph = build_graph({"Date": "2020-13-45", "Code": "12345", "Text": "2020-01-01 10:00"})

    assert graph.get_node("$").attributes == {
        "Date": "2020-13-45", "Code": "12345", "Text": "2020-01-01 10:00",
    }


def test_booleans_become_strings_and_null_is_skipped():
    graph = build_graph({"Active": True, "Deleted": False, "Nothing": None})

    assert graph.get_node("$").attributes == {"Active": "true", "Deleted": "false"}


def test_list_of_scalars_becomes_one_attribute():
    graph = build_graph({"Tags": ["a", "b", 3], "Empty": []})

    assert graph.get_node("$").attributes == {"Tags": "a, b, 3"}


# ---------- identifikatori i reference ----------

def test_id_is_used_as_node_id_and_is_not_an_attribute():
    graph = build_graph({"@id": "p1", "Name": "Tom", "child": {"@id": 7, "Name": "Ana"}})

    assert {n.node_id for n in graph.nodes} == {"p1", "7"}
    assert graph.get_node("p1").attributes == {"Name": "Tom"}


def test_duplicate_id_raises():
    document = {"@id": "x", "child": {"@id": "x"}}

    with pytest.raises(JsonGraphError, match="isti identifikator"):
        build_graph(document)


def test_string_equal_to_an_id_is_a_reference():
    graph = build_graph({"@id": "a", "friend": {"@id": "b", "other": "a"}})

    assert edge_set(graph) == {("a", "b", "friend"), ("b", "a", "other")}
    assert graph.get_node("b").attributes == {}


def test_reference_can_point_to_an_object_defined_later():
    graph = build_graph({
        "@id": "root",
        "first": {"@id": "a", "next": "b"},
        "second": {"@id": "b"},
    })

    assert ("a", "b", "next") in edge_set(graph)


def test_list_of_ids_becomes_edges_and_other_values_stay_attributes():
    graph = build_graph({
        "@id": "a",
        "friends": [{"@id": "b"}, {"@id": "c"}],
        "knows": ["b", "c", "somebody"],
    })

    assert {("a", "b", "knows"), ("a", "c", "knows")} <= edge_set(graph)
    assert graph.get_node("a").attributes == {"knows": "somebody"}


def test_string_equal_to_own_id_stays_an_attribute():
    graph = build_graph({"@id": "alice", "Name": "alice"})

    assert graph.edges == []
    assert graph.get_node("alice").attributes == {"Name": "alice"}


def test_ref_object_creates_edge_instead_of_node():
    graph = build_graph({"@id": "a", "child": {"@id": "b", "back": {"@ref": "a"}}})

    assert len(graph.nodes) == 2
    assert edge_set(graph) == {("a", "b", "child"), ("b", "a", "back")}


def test_ref_to_unknown_id_raises():
    with pytest.raises(JsonGraphError, match="nepostojeci"):
        build_graph({"@id": "a", "back": {"@ref": "nema"}})


def test_spec_example_with_cycle_between_parent_and_children():
    document = {
        "@id": "28dd",
        "name": "I'm parent",
        "children": [
            {"@id": "6616", "name": "I'm first child", "parent": "28dd"},
            {"@id": "940e", "name": "I'm second child", "parent": "28dd"},
        ],
    }

    graph = build_graph(document)

    assert len(graph.nodes) == 3
    assert edge_set(graph) == {
        ("28dd", "6616", "children"), ("28dd", "940e", "children"),
        ("6616", "28dd", "parent"), ("940e", "28dd", "parent"),
    }
    assert has_cycle(graph)


def test_document_without_references_has_no_cycle():
    graph = build_graph({"a": {"b": {"c": {}}}, "d": [{}, {}]})

    assert not has_cycle(graph)


# ---------- skupovi podataka za odbranu ----------

def test_acyclic_dataset_has_over_200_nodes_and_no_cycle():
    graph = JsonDataSource().load(path=str(DATA / "organization_acyclic.json"))

    assert len(graph.nodes) >= 200
    assert not has_cycle(graph)


def test_cyclic_dataset_has_over_200_nodes_and_a_cycle():
    graph = JsonDataSource().load(path=str(DATA / "organization_cyclic.json"))

    assert len(graph.nodes) >= 200
    assert has_cycle(graph)


@pytest.mark.parametrize("name", ["organization_acyclic.json", "organization_cyclic.json"])
def test_datasets_contain_typed_attributes(name):
    graph = JsonDataSource().load(path=str(DATA / name))
    employee = next(n for n in graph.nodes if "Salary" in n.attributes)

    assert type(employee.attributes["Age"]) is int
    assert type(employee.attributes["Salary"]) is float
    assert type(employee.attributes["Hired"]) is date
    assert type(employee.attributes["Name"]) is str
