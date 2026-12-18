# Modificări între două capturi XP

`tools/compare_install.py` compară local patru [inventare de directoare](INVENTORY.md) în format JSON v1. Fiecare captură se află într-un director separat, cu `installed-bw120.json` pentru rădăcina jocului de bază și `installed-ci.json` pentru rădăcina extensiei. La inventarierea bazei, separă integral subdirectorul `CreatureIsle`. Nu modifica instalarea sau capturile originale.

În rădăcina proiectului, folosește căile celor două directoare private în ordine cronologică. Pentru verificarea raportului deja depus, setează variabilele `INAINTE` și `DUPA` și rulează comenzile de mai jos.

```bash
set -o pipefail
timeout 15s python3 tools/compare_install.py "$INAINTE" "$DUPA" | diff -u evidence/changes-xp.json -
```

Pentru un raport nou, rulează comanda până la semnul `|`, fără comparația cu fișierul existent. Codul 0 al utilitarului confirmă că a putut calcula diferențele, inclusiv atunci când există modificări. Codul 2 indică o eroare de intrare și nu produce un raport parțial. La compararea prin `diff`, codul 1 semnalează diferențe între rapoarte.

## Capturile din 15 decembrie 2026

Din proiect, pe Fedora, comanda următoare citește numai capturile autonome ale laboratorului. Folosește 7-Zip, GNU objdump și copia locală verificată a pachetului pefile. Fiecare imagine trebuie să fie protejată la scriere și să corespundă listei sale SHA-256. Se citesc fișierele din cele două directoare în memorie, fără lansare. Programul publică rezultatul într-un director privat nou după verificarea ambelor capturi.

```bash
lot=$(mktemp -d "$HOME/.local/share/black-and-white/verificare.XXXXXXXX") || exit 1
catalog=$(timeout 150s /usr/bin/python3 -m lab.catalog "$lot") || exit 1
INAINTE="$lot/$catalog/before"
DUPA="$lot/$catalog/after"
diff -u evidence/installation-xp.json "$lot/$catalog/installation-xp.json"
diff -u evidence/changes-xp.json "$lot/$catalog/changes-xp.json"
```

| Director | Înainte | Adăugate | Eliminate | Modificate | Identice | După | Octeți după |
|---|---:|---:|---:|---:|---:|---:|---:|
| Black & White fără extensie | 987 | 29 | 3 | 13 | 971 | 1.013 | 526.155.365 |
| Creature Isle | 240 | 0 | 0 | 0 | 240 | 240 | 309.404.347 |

[Diferențele](../evidence/changes-xp.json) includ și copiile de siguranță din directoarele de instalare. Denumirea `bw120` indică ținta comparației inclusiv pentru prima captură, făcută înainte de actualizare. [Raportul](../evidence/installation-xp.json) păstrează separat SHA-256 al fiecărui inventar, citirile PE și reperul de versiune. După actualizare, comparația tabelelor de import a dat 35 acorduri din 37 la bază și 27 din 28 la extensie. Pentru trei fișiere .sys, objdump a raportat avertismente și comparația a rămas indisponibilă. Nu am măsurat ce se încarcă în timpul jocului.

## Interpretare

Fiecare profil are propriile totaluri de fișiere și octeți în `before` și `after`. Se compară căile relative cu normalizare Unicode NFC, fără distincția dintre majuscule și minuscule și fără spațiile și punctele finale din componente. Identitatea conținutului se bazează pe SHA-256. O mutare la o altă cale după normalizare apare ca eliminare și adăugare.

- Înainte, numărul de fișiere este suma `removed + changed + unchanged`.
- După, numărul de fișiere este suma `added + changed + unchanged`.
- `bytes_by_change` arată câți octeți revin fiecărei categorii pe fiecare parte. Suma pe fiecare parte trebuie să coincidă cu `total_bytes` al inventarului corespunzător.
- `by_kind` grupează numărătorile după extensii cunoscute. Fișierele LND, L3D, ANM și SAD intră în categoriile teren, model, animație și audio. Extensiile necunoscute intră în `other`. Etichetele sunt indicative, fără decodare.

Inventarele detaliate rămân private. Raportul include doar valori agregate, fără căi, extensii necunoscute sau amprente individuale. Utilitarul refuză profiluri amestecate detectabile, inventare de arhivă, legături simbolice și metadate contradictorii. El citește numai inventarele. Originea lor și ordinea temporală se verifică separat. Diferențele nu stabilesc cauza modificărilor și nu demonstrează funcționarea jocurilor.

Testul din proiect folosește exclusiv directoare și date sintetice temporare.

```bash
timeout 20s python3 -m unittest discover -s tests -p test_compare_install.py -v
```
