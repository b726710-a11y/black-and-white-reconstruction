# Inventarul privat de fișiere

Rulează pe Fedora cu Python 3.10 sau mai nou. Folosește câte o copie stabilă pentru fiecare profil. Comanda citește fișierele în blocuri de 1 MiB și verifică din nou metadatele arborelui la sfârșit. Nu lansează executabile, nu deschide arhive și nu modifică fișierele sursă.

Din rădăcina proiectului, pentru directoarele private pregătite pe stație, rulează separat cele două comenzi.

```bash
privat="$HOME/.local/share/black-and-white"
timeout 300s python3 tools/inventory.py "$privat/inputs/bw120" --profile bw120 --output "$privat/inventory/installed-bw120.json"
timeout 300s python3 tools/inventory.py "$privat/inputs/ci" --profile ci --output "$privat/inventory/installed-ci.json"
```

Directorul rezultatului trebuie să existe, să fie în afara sursei și a depozitelor Git, pe un sistem de fișiere cu permisiuni POSIX și legături fizice. Folosește un nume nou la fiecare reluare. Rezultatul se publică local cu mod 0600. Numele relative și amprentele rămân private, inclusiv în timpul testelor pe date reale. La întrerupere poate rămâne un fișier temporar privat `.inventory-*` în același director.

- Codul 0 indică inventar salvat. Codul 2 indică o eroare de intrare sau ieșire. Un timeout întoarce de regulă 124.
- Un director lipsă sau fără fișiere, o legătură simbolică, un fișier special, nume ambigue la normalizare sau o modificare detectată opresc operația. Reia pe o copie stabilă. Două citiri ale metadatelor nu garantează un instantaneu atomic.
- JSON v1 conține `schema`, `profile`, `file_count`, `total_bytes` și lista `files`, ordonată după `path`. Fiecare rând conține calea relativă cu separator `/`, mărimea `size` în octeți, `sha256`, `sha1` pentru comparații istorice și `kind` dedus din extensie. De exemplu, `.obj` poate desemna și geometrie. `other` păstrează fișierele necunoscute.
- Profilul este eticheta aleasă de operator. Autenticitatea, versiunea executabilului și compatibilitatea conținutului necesită verificări separate.

Verificarea prin CLI folosește exclusiv fișiere temporare sintetice.

```bash
timeout 20s python3 -m unittest discover -s tests -p test_inventory.py -v
```

## Comparația locală cu metadatele publice

[Rezultatul din 15 decembrie](SURSE.md) și [registrul de amprente](../metadata/media.json) corespund celor două pagini indicate. Căile din comenzi reprezintă fișiere proprii. Comenzile funcționează offline. Ele citesc octeții containerelor, fără extragere, montare sau execuție.

```bash
timeout 90s python3 tools/compare_media.py --profile bw120 "$ZIP_BAZA"
timeout 90s python3 tools/compare_media.py --profile ci "$CCD" "$CUE" "$IMG" "$SUB"
```

Opțiunea facultativă `--metadata FISIER_JSON` compară metadatele salvate din adresa `metadata_url` cu valorile fixate. Se păstrează doar identificatorul și cele patru câmpuri de comparație pentru fiecare tip de fișier. Codul 0 cere dimensiune, CRC32, MD5 și SHA-1 identice pentru toate tipurile așteptate. Codul 1 semnalează diferențe, fișiere lipsă sau formate incomparabile. Codul 2 semnalează o eroare, un tip repetat sau un reper public modificat. Rezultatul nu atestă versiunea unei instalări. Amprentele istorice nu constituie semnături digitale.

## Verificarea directă a unei instalări

```bash
privat="$HOME/.local/share/black-and-white"
timeout 300s python3 tools/check_install.py "$privat/inputs/bw120" --profile bw120
timeout 300s python3 tools/check_install.py "$privat/inputs/ci" --profile ci
```

Se poate specifica orice director stabil din afara surselor. Comanda recitește toate fișierele la fiecare apel. Implicit lucrează în memorie și afișează numai date agregate și numele de referință. Pentru a salva și inventarul detaliat, adaugă `--output` cu o cale nouă privată, în afara instalării. Directorul părinte trebuie să existe deja. Aceleași reguli se aplică și pentru `inventory.py`. Nu publica inventarul detaliat.

Pentru bază se afișează separat patru versiuni. Extensia are propriul manifest. Codul 0 cere toate cele cinci intrări ale țintei la rădăcina selectată. Codul 1 indică o nepotrivire. Un director gol, un fișier special, un nume nesigur sau o eroare de acces produce codul 2.

| Stare | Interpretare |
|---|---|
| matched | O singură intrare nevidă la rădăcină cu amprenta SHA-1 cerută |
| missing | Nu a fost găsit numele de referință ori aliasul acceptat |
| different | Fișierul are altă amprentă |
| empty | Fișierul are lungimea zero |
| nested | Singurul candidat apare într-un subdirector |
| ambiguous | Există mai mulți candidați, inclusiv copii în subdirectoare |

Pentru verificarea retrospectivă, `tools/assess.py --require-installed` refuză manifestele de arhivă folosite drept inventar de instalare, căile ambigue, raportările incompatibile și rapoartele auxiliare fără inventar. Compararea istorică pe straturi rămâne separată. Un manifest vechi, chiar dacă este coerent, nu confirmă starea curentă a discului.
