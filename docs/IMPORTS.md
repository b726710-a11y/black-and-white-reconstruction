# Dependențe statice din metadatele PE

Pe Fedora, începe cu [inventarul privat](INVENTORY.md). Păstrează același director și același JSON pentru fiecare profil. Rulează separat comenzile care au intrări disponibile.

```bash
privat="$HOME/.local/share/black-and-white"
timeout 120s python3 tools/imports.py "$privat/inputs/bw120" "$privat/inventory/installed-bw120.json" --output "$privat/inventory/pe-installed-bw120.json"
timeout 120s python3 tools/imports.py "$privat/inputs/ci" "$privat/inventory/installed-ci.json" --output "$privat/inventory/pe-installed-ci.json"
```

Utilitarul recalculează întregul inventar, inclusiv SHA-256, înainte de inspecție. O diferență oprește verificarea. Selectează fișierele cu prefix MZ indiferent de nume și extensiile enumerate în `PE_SUFFIXES`, inclusiv EXE și DLL goale. Transmite fișiere deschise în citire către `/usr/bin/objdump -p` prin procfs, cu limită de cinci secunde pentru fiecare. Nu pornește aplicațiile și nu încarcă bibliotecile inspectate.

Raportul JSON privat, cu permisiuni 0600, păstrează profilul declarat, SHA-256 al JSON-ului original, versiunea utilitarului și rezultatele pe fișier. `import_count` numără numele distincte ale bibliotecilor din tabelul static, ignorând diferențele de majuscule. Un rezultat `null` indică o inspecție nereușită. Pentru încărcarea întârziată, `absent` înseamnă intrare de director nulă, `present_unresolved` indică prezența directorului fără identificarea numelor, iar `unknown` indică lipsa unei concluzii.

| Cod | Interpretare |
| --- | --- |
| 0 | Toate imaginile candidate au tabele statice citibile, iar directoarele de import întârziat sunt nule. |
| 1 | Raport parțial salvat. Verifică `incomplete_count`, `status`, `reason` și `delay_imports`. |
| 2 | Operație blocată. Verifică inventarul, fișierele, existența candidaților, utilitarul și destinația privată nouă. |
| 124 | A expirat timpul acordat prin comanda externă `timeout`. |

Cititorul recunoaște formatele GNU `pei-i386` și `pei-x86-64`. Fișierele goale, formatele diferite, avertismentele objdump sau tabelele neinterpretabile rămân marcate. Raportul nu acoperă încărcarea dinamică la rulare, dependențele tranzitive, conținutul arhivelor sau originea codului legat static. Nu atestă versiunea jocului, funcționarea sau independența executabilului.

Testele folosesc antete sintetice de date fără secțiuni de cod, create în directoare temporare.

```bash
timeout 20s python3 -m unittest discover -s tests -p test_imports.py -v
```
