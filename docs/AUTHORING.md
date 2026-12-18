# Probă de asamblare pe date sintetice · 15 decembrie 2026

[Exemplul propriu](../examples/authoring/arithmetic.asm) conține cinci instrucțiuni pentru o adunare și eliminarea rezultatului. [Raportul](../evidence/authoring.json) provine din două utilitare Java independente, compilate local din sursele publice. Proba măsoară fidelitatea conversiei între ASM și CHL. Nu execută instrucțiunile, jocurile sau o mașină virtuală CHL.

## Reproducere pe Fedora

Sunt necesare Python 3.10+, Git recent cu suport pentru clonare parțială, JDK cu țintă Java 11 și Bubblewrap cu spații de nume de utilizator disponibile. Comenzile pornesc din rădăcina proiectului.

```sh
timeout 90s python3 tools/check_authoring.py --fetch
timeout 35s python3 tools/check_authoring.py | diff -u evidence/authoring.json -
```

Prima comandă cere de la GitHub metadatele reviziilor fixate, sursele utilitarelor și resursele text din `src`, plus licențele. Git păstrează obiectele separat în `~/.local/share/black-and-white/authoring/source-cache`. A doua comandă folosește doar copia locală. Pe un JDK diferit pot varia versiunile și amprentele claselor Java. Nicio comandă nu descarcă jocurile, arhivele de distribuție sau exemplele terțe.

Fiecare probă reconstruiește clasele în directoare temporare separate cu `javac -proc:none --release 11`. Compilatorul și utilitarele rulează cu `bwrap --unshare-all`, fără rețea sau acces la dosarul personal. Scriptul pornește `it.ld.bw.chl.Main` cu `-asmchl` pentru asamblare și `-chlasm` pentru dezasamblare. Rezultatele intermediare sunt șterse automat.

## Rezultate

| Utilitar și revizie | Surse Java | CHL | Octeți | Prima reasamblare | A doua reasamblare |
|---|---:|---:|---:|---|---|
| [Bază](https://github.com/Daniels118/blackandwhite/tree/11081d435b95de7d7710df5d0f489e5aa3d268b3/chlasm) | 59 | 7 | 182 | 5 octeți diferiți | identică |
| [Extensie](https://github.com/Daniels118/blackandwhite_ci/tree/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci) | 76 | 8 | 4308 | 5 octeți diferiți | identică |

Prima comparație păstrează toate diferențele. La pozițiile 32, 52, 72, 92 și 112, numerotate de la zero, valorile 7–11 corespund liniilor instrucțiunilor din exemplu. După dezasamblare liniile au devenit 12–16 la bază și 14–18 la extensie. Verificarea compară și textul celor cinci operații după îndepărtarea indentării și a comentariilor. A doua comparație măsoară stabilitatea formei produse de fiecare utilitar. Scriptul oprește proba la modificări neașteptate.

Ambele utilitare resping un cod de operație necunoscut, un apel nativ necunoscut și fișierul celuilalt profil, cu ieșire 1 și fără fișier rezultat. Avertismentele despre absența scripturilor de control sunt păstrate în raport. Această probă nu acoperă compilarea la nivel înalt, decompilarea, corpusul de joc, comportamentul, salvările sau Windows.

## Proveniență

Autorul identificat în antetele Java este Daniele Lombardi / Daniels118. Antetele [Main pentru bază](https://github.com/Daniels118/blackandwhite/blob/11081d435b95de7d7710df5d0f489e5aa3d268b3/chlasm/src/it/ld/bw/chl/Main.java) și [Main pentru extensie](https://github.com/Daniels118/blackandwhite_ci/blob/62fca538e99a72d635a17323a1e8eb868471f75b/chlasm_ci/src/it/ld/bw/chl/Main.java) indică GPLv3 sau o versiune ulterioară. Licențele sunt incluse în copia locală. Proiectul nu redistribuie aceste utilitare. În ambele fișiere `build.xml` selecția pentru pachet caută `COPYING.TXT`, în timp ce sursa conține `LICENSE.TXT`. La o eventuală împachetare, verifică explicit includerea licenței.
