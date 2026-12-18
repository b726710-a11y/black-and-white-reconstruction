# Atelier de hărți · 0.2.1

[Project Bible](docs/BIBLIA.md) · [Regression tests](docs/ANTI-REGRESSION.md) · [Verified scenarios](STATUS.json) · [Session handoff](docs/NEXT-SESSION.md)

Build a new Skirmish map for Black & White 1.20 on Linux. Start from twelve original scenarios or let the editor place a settlement. The editor uses your existing terrain to check locations. Its planning view is a schematic. Your own game provides the 3D world.

## Using this directory

In the full public repository, run the commands from the repository root and use `community/examples/` for the map recipes. For the standalone layout, first use `python3 tools/export_modkit.py NEW_DIRECTORY` from a clean Git checkout and run the commands inside that directory. The private binary release is separate.

## Actualizare de la 0.2.1

Poți păstra proiectele JSON, pachetele și terenurile existente. Formatul `bw-skirmish/1` și cele 12 exemple au rămas neschimbate. Pentru verificarea unei hărți, deschide copia proiectului JSON în Atelier. Pentru compararea unei salvări cu o arhivă `.bwprofile`, folosește fila **Profil complet** din Centrul local, dacă îl ai instalat separat. Editorul de hărți funcționează independent.

## Primii pași

Ai nevoie de Python 3.11 sau mai nou, PySide6 și jocul instalat local. Alege directorul Black & White sau Data/Landscape pentru cele opt terenuri de bază. Cele patru exemple cu marcajul CI au nevoie de extensia instalată în același joc. În acest caz alege directorul Black & White care conține Data și CreatureIsle. Din rădăcina acestui proiect rulează comanda de mai jos. Alege directorul când apare dialogul.

    python3 -I mods/launch.py

Cu **Ctrl+L** sau **Instalare…** poți schimba directorul fără să pierzi harta și istoricul de editare. Dacă altcineva ți-a modificat fișierul, **Ctrl+S** păstrează versiunea de pe disc. Apasă **Ctrl+Shift+S** pentru a salva proiectul tău sub un alt nume.

Deschide un exemplu din meniul **Exemple**. Alege **Pădure** și apasă pe o zonă verde liberă. În dreapta modifică numărul de arbori. **Salvează** păstrează proiectul editabil. **Exportă ZIP** pregătește pachetul. Deschide ZIP-ul direct în editor pentru a-l verifica. Într-o instalare obișnuită adaugă numai fișierul nou din Scripts/Playgrounds, apoi alege harta în Skirmish. Pentru dezinstalare elimină doar fișierul pe care l-ai adăugat.

## Using the editor

1. Use Python 3.11+ with PySide6 6.5+. With an existing virtual environment, install the GUI dependency with `python3 -m pip install "PySide6>=6.5,<7"`. The command line only needs the Python standard library.
2. Run the command above from this directory. Choose the installation root containing Data and, optionally, CreatureIsle. Selecting Data/Landscape still works for the eight base terrains. You can also use the example command below.
3. Open an example, drag a symbol, or select a tool and click a clear site. Green indicates a permitted position. Use the wheel to zoom, drag with the right button to pan, and click the percentage to reset. Esc cancels placement. Ctrl+Z and Ctrl+Y undo and redo changes.
4. Save an editable JSON draft with Ctrl+S or save a copy with Ctrl+Shift+S. Export a ready map with Ctrl+E. The ZIP contains the JSON, one new map text file and a short installation guide. Keep the original ZIP unchanged if another editor will open it.
5. On your own installation, add only that text file under Scripts/Playgrounds. Keep any existing file. In Skirmish select the new entry starting with A_, then Start Game and Go! Remove your added text file to uninstall. Keep backups of your own profiles. Never run programs from a map download.

The twelve examples are open-ended settlements without a scripted campaign, enemy god or victory sequence. Play all of them in Black & White 1.20. The last four (Laguna de corali, Arcul de piatră, Reciful verde and Insula mare) require terrain from the locally installed Creature Isle expansion. The expansion executable is unsupported for Skirmish. The recipes and ZIPs contain no landscape files.

## Commands

Set the directory once in your shell. Use fresh output names. The tools refuse to overwrite existing files.

    LAND="/path/to/Black & White"
    python3 -I mods/launch.py --landscapes "$LAND" examples/portul-din-zori.json
    python3 -m mods.cli --landscapes "$LAND" new delta settlement.json
    python3 -m mods.cli --landscapes "$LAND" check settlement.json
    python3 -m mods.cli --landscapes "$LAND" pack settlement.json settlement.zip
    python3 -m mods.cli --landscapes "$LAND" unpack settlement.zip recovered.json

The check command reports the SHA-256 of exactly the input file. A pack command reports the hash of the newly written ZIP. The tool never extracts a supplied ZIP to disk. It regenerates a deterministic package from the data and accepts an exact match. This checks the structure. It does not authenticate the author or prove that every possible configuration plays well.

See [the project Bible](docs/BIBLIA.md), [contributing](CONTRIBUTING.md) and [current checks](docs/NEXT-SESSION.md). The repository includes original tools and scenario recipes. Bring your own game. For public contributions, review the project rights and contribution policy in the parent repository.
