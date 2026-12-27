from django.apps import AppConfig


class ExplorerConfig(AppConfig):
    """Web aplikacija koja koristi platformu (GraphService) i plugin-e.

    Stanje aplikacije (ucitani graf) cuva se na instanci ove klase. Posto u
    aplikaciji radi najvise jedan korisnik, nisu potrebne sesije.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "explorer"

    service = None          # GraphService: jedina veza sa platformom i plugin-ima
    graph = None            # trenutno ucitani graf (graph_api.Graph) ili None
    data_source_id = None   # plugin kojim je graf ucitan
    visualizer_id = None    # plugin kojim se graf prikazuje

    def ready(self) -> None:
        from graph_platform import GraphService

        self.service = GraphService.create_default()

    def set_graph(self, graph, data_source_id: str, visualizer_id: str) -> None:
        self.graph = graph
        self.data_source_id = data_source_id
        self.visualizer_id = visualizer_id

    def clear_graph(self) -> None:
        self.graph = None
        self.data_source_id = None
        self.visualizer_id = None
