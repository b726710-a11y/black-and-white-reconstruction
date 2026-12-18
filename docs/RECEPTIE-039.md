# Recepție locală 039 · 18 decembrie 2026

Sursa de execuție este `cecf451ac44ab39d010d09ab496308b6d2fac422`, construită din clonă curată. Lansatorul **Black and White - Nativ** și intrarea de meniu folosesc aceeași instalare. Vezi [comenzile](SESIUNE-NATIVA.md), [importul de pe disc](IMPORT-SATENI.md) și [limitele anterioare](RECEPTIE-038.md). Ambele campanii rămân incomplete.

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Lansator, două replici | Cu C și Spațiu la prima pauză, F5 la 180 a păstrat poziția 53.377. După F9, primul avans a dat 55.552. Scena a ajuns la 304. Lumea cu trei replici ajunge la 308. |
| Lansator, patru replici | La 311 cele două poziții memorate au fost 16.513 și 8.320. După F9 am citit 18.688 și 10.495. Am urmat camera până la 401, apoi am ales ambele balene cu M. |
| Repoziționare | În 601 și 602 poziția și orientarea băiatului coincid la 372. Au fost citite 96 de stări de repaus și refuzate șapte variații invalide. În 602, programul izolat cere controlul camerei. Deschiderea completă a scenei îi oferă acest control. |
| Cameră | În 605 și 606 am verificat câte 37 de poziții, inclusiv după redirecționare. La 606 eroarea maximă crește de la 0,0001221 la 3,2554 dacă viteza este anulată. În traseul nativ 605 am comparat 174 de componente pentru 373–401, cu timp dedus din măsurători. Cinci axe coincid exact, eroarea maximă pe Y la punctul urmărit este 0,000001431. |
| Modele și înot | Ambele execuții ale probei de transfer au raportat 15 animații locale pe cele trei modele și 5.470 de pixeli la proba de vizibilitate a înotătorului. Importul include 435 de cadre, 22 de oase și 9.570 de transformări. Cadența, siluetele balenelor, marea, poziția fețelor și reflexiile rămân aproximative. |
| Salvare 038 | Reluare de la 372, a doua salvare la 382, închiderea procesului și reluare până la 401 cu același jurnal ca în execuția continuă. Trei modificări au fost respinse, inclusiv cu suma finală recalculată. Revenirea în 038 a trecut. |
| Limita | Fără selecție, în lumea cu patru replici se cer la 401 textul 4417 și SYS340, scriptul 185, PC 45781. Sunt executate 54.551 de instrucțiuni. Durata înotului nu este stabilită complet. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Pontoane | Șase căutări cu rezultat unic și o căutare fără rezultat. Patru inventare 526–529, 83 de operații în programul izolat și 138 de instrucțiuni. Protecțiile sunt urmărite ca atribute. Persistența lor originală nu este demonstrată pentru pontoane. |
| Alte clădiri | În 603 și 604 coincid cinci poziții în salvările închise. Cele două trasee au câte 158 și 178 de operații, respectiv 219 și 249 de instrucțiuni. Clădirea 4 are o protecție la daune distinctă de interzicerea aprinderii. |
| Afișare | După reperul 220, Tab a centrat pe rând 223–228, 229, 18, 4, 19 și 230. În cazul 18 simbolul vizibil este ridicat la suprafață. Poziția logică rămâne cea a clădirii. Aceste reprezentări sunt provizorii. |
| Salvare și oprire | Reluarea punctului de la 17 din 038 avansează în același pas. Două înregistrări modificate au fost refuzate și revenirea a trecut. Cu profilul de laborator, 3.265 de evenimente coincid cu urma 167, inclusiv primele 131 din 490 la 17. După 6.099 de instrucțiuni apare handler_context în sarcina 12, scriptul 313, PC 109413. |
| Limita | Sunt necesare cele două valori inițiale, ceasul și calibrarea forței din laborator. Focul, distrugerile și viața orașului nu au fost reproduse. |

## Platforme și integritate

| Kit local | SHA-256 |
| --- | --- |
| Linux x64 | `2039280bda1e14110c773c3c06320721e8e872f658e107a487a0bdcb1e482462` |
| Windows x64 | `d8673efd591a646a03815354f16805634fad289c719d34ee32437c0736218c8a` |

Fiecare arhivă extrasă într-un director nou are 75 de fișiere în lista verificată. Hărțile de legare includ nucleul C++ al sesiunii. Suita Linux a trecut 526 de teste, suita editorului încă 25, apoi au fost verificate 12 amprente și 24 de comparații de timp. Centru, recuperare, vizualizator, teren modificat pentru ambele ediții, editor Qt și export prin linia de comandă au trecut. Reperul și obiectivul persistă după transfer. Cele două sensuri Linux ↔ Win64 prin Wine au trecut pe ambele ediții. Proba cu animațiile și patru replici a plecat din Win64 prin Wine și a continuat în Linux.

Afișajul virtual, tastatura simulată și mixerul Dummy verifică execuția automată. Lipsesc recepția pe Windows nativ, audiția fizică și verificarea campaniilor. Importul unei salvări originale pentru a continua jocul rămâne deschis. G1 rămâne blocat la dependențele istorice, G4 și G6 neevaluate. Pentru revenire păstrează o copie a slotului înainte de F5 în 039 și deschide lansatorul din 038 cu acea copie. Arhivele nu includ datele originale ale jocului.
