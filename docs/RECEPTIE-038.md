# Recepție locală 038 · 18 decembrie 2026

Sursa `9dc1b0cbd6e16b9ed0fa5e6e1b15d59aa37edee9` a fost construită pe Fedora dintr-o clonă curată. Lansatorul **Black and White - Nativ** folosește clientul extras din kit, cu trei lumi private distincte. [Ghidul sesiunii](SESIUNE-NATIVA.md) acoperă alegerea lumii, comenzile și revenirea. [Importul sătenilor](IMPORT-SATENI.md) descrie cum se pregătesc modelele din instalarea proprie.

## Black & White 1.20

| Probă | Rezultat observat |
| --- | --- |
| Lansator, două replici | Cu C și Spațiu la prima pauză, F5 la 180 a păstrat poziția 53.377. După F9, primul avans a dat 55.552. Fără selecție, pasul 304 se oprește înainte de a porni textul 4414. Lumea cu trei replici ajunge la 308. |
| Lansator, patru replici | Selecția din Centru a pornit lumea cu cele trei modele. La 180, poziția primei replici a fost 55.424. A doua salvare la 311 a reținut pozițiile 14.465 și 6.273. După F9 s-au citit 16.640 și 8.448, iar la 372 ambele erau zero. M a centrat pe rând traseele 21 și 20. V a revenit la săteni. |
| Mișcarea | În 593, 594 și 596 coincid 274 de poziții și 280 de viteze. La 326 femeia pornește cu 384 și la 341 bărbatul cu 383. În 585 băiatul trece la 383 la viteza 0,6. Pentru cele două balene s-au verificat 196 de poziții în 599 și 14 în 600. Traseele sunt măsurate în primele 96 de actualizări. Siluetele și gesturile sunt aproximative. |
| Modelele | Textură și 22 de oase pentru fiecare rol. Femeia are 480 de vârfuri și 546 de triunghiuri, bărbatul 510 și 634, băiatul 308 și 398. Scările de afișare sunt 0,9, 1 și 0,7. Nu se livrează fișiere ale jocului. |
| Salvări 037 | Pentru fiecare lume, reluare până la pasul 304, 308 sau 326, patru refuzuri de date modificate și revenire. În lumea cu modele și patru replici am reluat și pasul 342, apoi am comparat mersul la 351. Retranscrierea păstrează copia precedentă. |
| Limita | Fără selecție, lumea cu patru replici ajunge la scriptul 185, PC 45705, SYS24 la 372, 50.589 de instrucțiuni. Repoziționarea băiatului încă lipsește. |

## Creature Isle

| Probă | Rezultat observat |
| --- | --- |
| Reperul 3/95 | În 597 și 598 s-au verificat 61 și 68 de operații, la 81 și 92 de instrucțiuni. A doua stare închisă păstrează decalajul de înălțime −3. Afișarea arată 45,91, scara 0,8 și orientarea −90°. Pe Linux, 2.328 de pixeli au diferențiat simbolul din prim-plan. |
| Cronometrele | Urma instrumentată coincide cu 3.134 de evenimente din 167 prin sfârșitul pasului 16, inclusiv 272 în ultimul pas. Sunt create obiectele 221 și 222. Proba 595 păstrează și cazul negativ de ceas. |
| Salvare | Oprirea din 037 trece la PC 22184 la 16 cu 5.844 de instrucțiuni. Două înregistrări modificate au fost respinse. Revenirea a trecut. Din Centru, profilul separat a salvat și redeschis pasul 17. Tab a trecut prin steaguri, casă și reper. |
| Limita | La 17, după 5.878 de instrucțiuni, sarcina 5 în scriptul 23 cere referința de la 3416. Sunt necesare cele două valori inițiale și starea măsurată înainte de calculul forței. Focul și distrugerea nu sunt simulate. |

## Platforme și integritate

Au trecut 516 teste de regresie și grupul separat de 25, 12 amprente și 24 de comparații de timp. Fiecare kit extras într-un director nou are 74 de fișiere verificate. S-au verificat recuperarea, centrul, vizualizatorul, ambele hărți, editarea în Qt și linia de comandă, reperul și obiectivul de două selecții. Modurile de altitudine păstrează progresul separat în ambele ediții. Transferul de bază a trecut în ambele sensuri între Linux și Win64 prin Wine. Cu trei replici am verificat Linux spre Win64, iar cu patru replici și modelele locale, Win64 spre Linux.

Într-o rulare BW pe Linux, mediana a 47 de intervale inițiale a fost 16,627 ms, maximul 28,609 ms. Cele 304 actualizări au avut mediana 404 µs. O salvare a durat 3.043 µs. Aceste măsurători provin dintr-o sesiune virtuală cu mixer Dummy.

| Kit local | SHA-256 |
| --- | --- |
| Linux x64 | `5f037cc4fb6e6af84bea44e20063ab1acb9f02856d34742402060109a957cfdd` |
| Windows x64 | `d8e9433ec1f8980e0905eac66d72085e4f97be9d99e5067fbce1e9f27dd6e3f2` |

G1 rămâne blocată de dependențele istorice. Lipsesc toate cele 13 intrări pentru fiecare ediție. G4 și G6 sunt neevaluate. G0, G2, G3, G5, G7 și G8 sunt parțiale. Nu avem procent local de echivalență. Rămân de verificat Windows nativ și difuzoarele, sesiunile lungi, mecanicile și campaniile, restaurarea completă, animațiile, comportamentul autonom al creaturii și funcțiile suplimentare de modding.
