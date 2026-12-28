import json
from typing import List

from graph_api import DataSourcePlugin, Graph, PluginParameter

from .parser import DEFAULT_ID_KEY, DEFAULT_REF_KEY, JsonGraphError, build_graph


class JsonDataSource(DataSourcePlugin):
    """Ucitava proizvoljan JSON dokument i pravi graf (pravila su u parser.py)."""

    def identifier(self) -> str:
        return "json_source"

    def name(self) -> str:
        return "JSON"

    def parameters(self) -> List[PluginParameter]:
        return [
            PluginParameter("path", "Putanja do JSON fajla", required=True),
            PluginParameter(
                "id_key",
                f"Atribut sa identifikatorom objekta (podrazumevano {DEFAULT_ID_KEY})",
                required=False,
            ),
            PluginParameter(
                "ref_key",
                f"Atribut za referencu na objekat (podrazumevano {DEFAULT_REF_KEY})",
                required=False,
            ),
        ]

    def load(self, **params) -> Graph:
        path = params.get("path")
        if not path:
            raise JsonGraphError("Putanja do JSON fajla nije zadata")
        id_key = params.get("id_key") or DEFAULT_ID_KEY
        ref_key = params.get("ref_key") or DEFAULT_REF_KEY

        try:
            with open(path, encoding="utf-8-sig") as file:
                document = json.load(file)
        except OSError as error:
            raise JsonGraphError(f"Fajl '{path}' ne moze da se otvori: {error.strerror}")
        except json.JSONDecodeError as error:
            raise JsonGraphError(f"Fajl '{path}' nije ispravan JSON: {error}")

        return build_graph(document, id_key, ref_key)
