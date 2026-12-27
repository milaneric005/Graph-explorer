from django.apps import apps
from django.shortcuts import redirect, render
from graph_platform import GraphServiceError, PluginNotFoundError

PARAM_PREFIX = "param_"


def _config():
    return apps.get_app_config("explorer")


def _find(plugins, identifier):
    for plugin in plugins:
        if plugin.identifier() == identifier:
            return plugin
    return None


def _read_params(plugin, posted):
    """Vrednosti parametara iz forme; prazna polja se ne prosledjuju plugin-u."""
    params = {}
    for parameter in plugin.parameters():
        value = posted.get(PARAM_PREFIX + parameter.name, "").strip()
        if value:
            params[parameter.name] = value
    return params


def _load_graph(config, posted):
    """Ucitava graf preko GraphService-a. Vraca poruku o gresci ili None."""
    service = config.service
    source_id = posted.get("data_source", "")
    visualizer_id = posted.get("visualizer", "")
    try:
        plugin = service.plugin_loader.get_data_source(source_id)
        service.plugin_loader.get_visualizer(visualizer_id)
        graph = service.load_graph(source_id, **_read_params(plugin, posted))
    except (PluginNotFoundError, GraphServiceError) as error:
        return str(error)
    config.set_graph(graph, source_id, visualizer_id)
    return None


def index(request):
    config = _config()
    service = config.service
    data_sources = service.data_sources()
    visualizers = service.visualizers()
    error = None
    posted = request.POST if request.method == "POST" else None

    if posted is not None:
        error = _load_graph(config, posted)
        if error is None:
            return redirect("index")

    source_id = (
        (posted or {}).get("data_source")
        or request.GET.get("data_source")
        or config.data_source_id
    )
    selected_source = _find(data_sources, source_id) or (data_sources[0] if data_sources else None)
    selected_visualizer_id = (
        (posted or {}).get("visualizer")
        or config.visualizer_id
        or (visualizers[0].identifier() if visualizers else None)
    )

    parameters = []
    if selected_source is not None:
        for parameter in selected_source.parameters():
            parameters.append({
                "name": PARAM_PREFIX + parameter.name,
                "label": parameter.label,
                "required": parameter.required,
                "value": (posted or {}).get(PARAM_PREFIX + parameter.name, ""),
            })

    graph_html = None
    if config.graph is not None and error is None:
        try:
            graph_html = service.render_graph(config.graph, config.visualizer_id)
        except (PluginNotFoundError, GraphServiceError) as render_error:
            error = str(render_error)

    context = {
        "data_sources": data_sources,
        "visualizers": visualizers,
        "selected_source": selected_source,
        "selected_visualizer_id": selected_visualizer_id,
        "parameters": parameters,
        "error": error,
        "graph": config.graph,
        "graph_html": graph_html,
    }
    return render(request, "explorer/index.html", context)
