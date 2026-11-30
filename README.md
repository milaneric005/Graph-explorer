# Graph Explorer

Platforma za vizualizaciju struktura tipa graf, zasnovana na plugin arhitekturi (Python, Django). *Data source* plugin-i parsiraju izvore podataka i grade graf, a *visualizer* plugin-i taj graf prikazuju u vidu HTML-a.

## Tim

- Milan Eric SV4/2024
- Jovan Mitrovic SV80/2024
- Vukasin Kalanj SV65/2024

## Struktura projekta

| Folder | Paket | Sadržaj |
|---|---|---|
| `api` | `graph_api` | Model grafa (`Node`, `Edge`, `Graph`) i apstrakcije plugin-a (`DataSourcePlugin`, `VisualizerPlugin`) |
| `platform` | `graph_platform` | `PluginLoader`, `GraphService`, pretraga i filtriranje grafa |
| `data_source_plugin-1`, `data_source_plugin-2` | | Data source plugin-i |
| `simple_visualizer`, `block_visualizer` | | Visualizer plugin-i |
| `graph_explorer` | | Django aplikacija |

Folder `platform` sadrži paket `graph_platform`, jer bi paket sa imenom `platform` zasenčio istoimeni modul standardne biblioteke.

## Instalacija

Potrebno je: Python 3.10+ i Git.

### Windows (PowerShell)

```powershell
git clone https://github.com/milaneric005/Graph-explorer.git
cd Graph-explorer
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\reinstall.ps1
```

Ako aktiviranje virtuelnog okruženja javi da su skripte onemogućene, jednom pokrenuti:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Linux / macOS

```bash
git clone https://github.com/milaneric005/Graph-explorer.git
cd Graph-explorer
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
for d in api platform data_source_plugin-1 data_source_plugin-2 simple_visualizer block_visualizer; do pip install ./$d; done
```

Redosled instalacije je bitan: `api` mora biti prvi, jer sve ostale komponente zavise od njega.

### Ponovna instalacija posle izmene koda

Izmene u komponentama se ne vide dok se komponenta ponovo ne instalira u virtuelno okruženje. Skripta `reinstall.ps1` briše instalirane pakete i build direktorijume i instalira sve komponente iznova:

```powershell
.\reinstall.ps1
```

## Testovi

```powershell
python -m pytest api\tests platform\tests
```

Testovi platforme koriste Stub plugin-e (`platform/tests/plugin_stubs.py`), pa ne zavise od pravih plugin-a.

## Pisanje plugin-a

Plugin je komponenta (sopstveni `setup.py`) koja zavisi od `graph-api` i registruje svoju klasu preko entry point-a:

| Tip plugin-a | Entry point grupa | Osnovna klasa |
|---|---|---|
| Data source | `graph.data_source` | `DataSourcePlugin` |
| Visualizer | `graph.visualizer` | `VisualizerPlugin` |

Klasa plugin-a mora imati konstruktor bez argumenata, jer je platforma tako instancira. Postojeće `setup.py` datoteke u folderima plugin-a su primer registracije.
