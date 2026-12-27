from django.apps import apps
from django.test import TestCase
from django.urls import reverse
from graph_api import DataSourcePlugin, Edge, Graph, Node, PluginParameter, VisualizerPlugin
from graph_platform import GraphService, PluginLoader


class FakeDataSource(DataSourcePlugin):
    def identifier(self):
        return "fake_source"

    def name(self):
        return "Fake source"

    def parameters(self):
        return [
            PluginParameter("path", "Putanja do fajla", required=True),
            PluginParameter("limit", "Limit", required=False),
        ]

    def load(self, **params):
        graph = Graph(directed=True)
        a, b = Node("a", {"Name": "Alice"}), Node("b", {"Name": "Bob"})
        graph.add_node(a)
        graph.add_node(b)
        graph.add_edge(Edge("e1", a, b))
        self.last_params = params
        return graph


class BrokenDataSource(FakeDataSource):
    def identifier(self):
        return "broken_source"

    def name(self):
        return "Broken source"

    def load(self, **params):
        raise ValueError("pokvaren fajl")


class FakeVisualizer(VisualizerPlugin):
    """Koristi podrazumevani render() iz API-ja, samo identifier() i name()."""

    def identifier(self):
        return "fake_viz"

    def name(self):
        return "Fake visualizer"


class IndexViewTests(TestCase):
    def setUp(self):
        self.config = apps.get_app_config("explorer")
        self._saved = (self.config.service, self.config.graph,
                       self.config.data_source_id, self.config.visualizer_id)
        self.source = FakeDataSource()
        loader = PluginLoader()
        loader.register_data_source(self.source)
        loader.register_data_source(BrokenDataSource())
        loader.register_visualizer(FakeVisualizer())
        self.config.service = GraphService(loader)
        self.config.clear_graph()

    def tearDown(self):
        self.config.service = self._saved[0]
        self.config.set_graph(*self._saved[1:])

    def load(self, **overrides):
        data = {"data_source": "fake_source", "visualizer": "fake_viz", "param_path": "x.json"}
        data.update(overrides)
        return self.client.post(reverse("index"), data)

    def test_lists_data_sources_and_visualizers(self):
        response = self.client.get(reverse("index"))

        self.assertContains(response, "Fake source")
        self.assertContains(response, "Broken source")
        self.assertContains(response, "Fake visualizer")

    def test_shows_parameter_fields_of_selected_data_source(self):
        response = self.client.get(reverse("index"), {"data_source": "fake_source"})

        self.assertContains(response, 'name="param_path"')
        self.assertContains(response, "Putanja do fajla")
        self.assertContains(response, 'name="param_limit"')

    def test_notice_when_no_plugins_are_installed(self):
        self.config.service = GraphService(PluginLoader())

        response = self.client.get(reverse("index"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nijedan data source plugin nije ucitan")

    def test_load_graph_stores_it_and_renders_it_with_visualizer(self):
        response = self.load()

        self.assertRedirects(response, reverse("index"))
        self.assertEqual(len(self.config.graph.nodes), 2)

        page = self.client.get(reverse("index"))
        self.assertContains(page, 'data-node-id="a"')
        self.assertContains(page, 'data-edge-id="e1"')
        self.assertContains(page, "Cvorova: 2")
        self.assertContains(page, "usmeren graf")

    def test_empty_optional_parameter_is_not_passed_to_plugin(self):
        self.load(param_limit="")

        self.assertEqual(self.source.last_params, {"path": "x.json"})

    def test_missing_required_parameter_shows_error(self):
        response = self.load(param_path="")

        self.assertContains(response, "Nedostaju obavezni parametri")
        self.assertIsNone(self.config.graph)

    def test_plugin_that_fails_shows_error(self):
        response = self.load(data_source="broken_source")

        self.assertContains(response, "pokvaren fajl")
        self.assertIsNone(self.config.graph)

    def test_unknown_data_source_shows_error(self):
        response = self.load(data_source="nema_ga")

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.config.graph)
        self.assertContains(response, "nema_ga")

    def test_unknown_visualizer_shows_error(self):
        response = self.load(visualizer="nema_ga")

        self.assertContains(response, "nema_ga")
        self.assertIsNone(self.config.graph)

    def test_failed_load_keeps_previously_loaded_graph(self):
        self.load()
        previous = self.config.graph

        self.load(param_path="")

        self.assertIs(self.config.graph, previous)

    def test_graph_page_shows_markup_unescaped(self):
        self.load()

        page = self.client.get(reverse("index"))

        self.assertNotContains(page, "&lt;g class")
