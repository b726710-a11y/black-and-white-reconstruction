# Statistici private CHL

Cititorul folosește copiile locale ale [utilitarelor Daniels118](AUTHORING.md). Pe Fedora, din rădăcina proiectului, indică fișierele individuale dintr-un singur profil. Comenzile presupun că variabilele conțin căi către fișierele proprii.

```sh
timeout 45s python3 tools/chl_stats.py --profile bw120 "$FISIER_BAZA"
timeout 45s python3 tools/chl_stats.py --profile ci "$FISIER_EXTENSIE"
```

Poți indica mai multe fișiere după profil. Fiecare argument contează o dată, inclusiv repetările. Se acceptă numai fișiere obișnuite cu extensia .chl, indiferent de majuscule. Legăturile simbolice finale sunt refuzate. Scriptul compilează offline cititorul și utilitarul din revizia fixată. Compilatorul nu vede fișierele private. Programul Java primește fișierele selectate prin montări individuale în regim de citire, cu nume numerotate și fără rețea. Nu scrie copii sau scripturi, nu dezasamblează și nu execută CHL.

Rezultatul JSON însumează scripturile, pozițiile globale, instrucțiunile și apelurile native statice. Numerele de operații și identificatori nativi distincți se calculează pe reuniunea intrărilor. Numărul de execuții și semnificația apelurilor rămân necunoscute. Un identificator prezent în [catalogul Java](AUTHORING-CATALOG.md) poate avea încă argumente fără tip precizat.

Cititorul respinge identificatorii nativi din afara catalogului și poziția rezervată NONE. Apelează validarea structurală disponibilă în utilitar. Mesajele NOTICE pentru lipsa scripturilor de control sunt numărate în `control_notices`, inclusiv când utilitarul de bază raportează doar această lipsă. Orice alt diagnostic de validare oprește proba. La eroare, procesul întoarce 2 fără rezultate parțiale. Numărul intrării începe de la 1. Memoria Java la citire este limitată la 384 MiB și fiecare proces la 20 s. O eroare de mediu poate necesita un lot mai mic.

Pentru comparația separată a instalărilor înainte și după actualizarea 1.20 vezi [al doilea cititor și verificarea încrucișată](MOTOR-CHL.md#citirea-separată-a-instalărilor-xp).

## Probă sintetică · 15 decembrie 2026

```sh
timeout 65s python3 tools/test_chl_stats.py -v
```

Proba generează doar fișierele de aritmetică documentate în AUTHORING.md. Pe fiecare profil, cele două intrări au produs două scripturi, zece instrucțiuni, patru operații distincte, zero apeluri native și două notificări de control. Modificarea unei copii sintetice pentru a indica o nativă inexistentă a oprit lotul la poziția 2. Hashurile intrărilor valide au rămas identice. O verificare separată a respins în ambele direcții fișierul celuilalt profil cu `UnsupportedVersionException`. Această probă sintetică nu acoperă apeluri native valide sau date comerciale. Rezultatele citirii separate a kiturilor sunt în [raport](RAPORT.md).
