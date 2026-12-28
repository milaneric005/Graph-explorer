# Komponente su svi folderi koji imaju setup.py ("api" je prvi, jer ostali zavise od njega).
$components = @("api") + (Get-ChildItem -Directory |
    Where-Object { $_.Name -ne "api" -and (Test-Path (Join-Path $_.FullName "setup.py")) } |
    ForEach-Object { $_.Name })

# Brise sve instalirane graph-* pakete (bez obzira na ime plugin-a).
$installed = pip list --format=freeze | ForEach-Object { ($_ -split "==")[0] } | Where-Object { $_ -like "graph-*" }
if ($installed) { pip uninstall -y $installed }

foreach ($c in $components) {
    foreach ($n in "build","dist") { Remove-Item -Recurse -Force (Join-Path $c $n) -ErrorAction SilentlyContinue }
    Get-ChildItem $c -Directory -Filter *.egg-info | Remove-Item -Recurse -Force
}

foreach ($c in $components) { pip install ".\$c" }
