# Recepție locală 040 · 18 decembrie 2026

Sursa de execuție este `c5977f7cc87b84fa66936b12bd903c497df48ad6`. Versiunea locală deschide două fragmente de campanie. [Pornire, comenzi și revenire](SESIUNE-NATIVA.md). [Evidențe pe ediții](../evidence/native-play-040.json).

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Lansator | **BW · 2 replici** rămâne alegerea inițială. S-a ajuns la pasul 304. Variantele cu 3, 4, 5, 6 și 7 replici au limitele 308, 401, 474, 489 și 529 la pași manuali. **BW · 12 replici** ajunge la nouă replici înainte de prima comandă video. |
| Dialog | În lansator, F5 la 180 a păstrat poziția 55.424. A doua salvare, la 312, a păstrat pozițiile 18.561 și 8.320. După F9 am citit 20.737 și 10.495. Ambele surse s-au încheiat. SYS203 a oprit scena la pasul 606, script 185, PC 46056. |
| Reluare | În procesul nativ cu intrare audio nominală, redeschiderile din 410, 499, 554 și 575 au dat același jurnal final ca execuția continuă la 606, după 81.771 de instrucțiuni. La 499 pozițiile au fost 55.126 și 22.051. Două comenzi și două jurnale modificate au fost refuzate. Generația precedentă a rămas disponibilă. |
| Cameră | Controalele 611–614 verifică așezarea părinților și întoarcerea spre băiat, inclusiv reluarea la 435 și 465. În 620 și 621 s-au citit 2 și 69 poziții. Comparația nativă a acoperit 50, cu faza dedusă din date. Trecerea spre negru s-a reluat la 549 și 575. Opacitatea intermediară este o estimare. |
| Gesturi și sunet | Cele 17 animații locale au 491 de cadre și 10.802 matrici. La 444 și 446 încep gesturile 334 și 335. Godot a verificat semnalul digital și reluarea perechii 4415/4416. La avansul manual cu așteptarea sunetului, imaginea se întunecă de la 539 și oprirea este la 580, cu 78.371 de instrucțiuni. C redeschide camera liberă. |
| Limite vizibile | În cadrul apropiat la 492, înălțimea desenată a plajei este 2,01, iar camera se află la 1. Asta ascunde părinții. Corecția pentru 041 se verifică separat. Balenele, apa, iluminarea și redarea gesturilor sunt aproximative. În 040 filmul lipsește. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Reluarea scripturilor | Secvențele 607 și 608 au 63 și 45 de operații măsurate. În 615 și 616 diferă momentul reluării în funcție de activitatea celuilalt lucrător. |
| Construcție | În 609, 610 și 617 corespund câte 249 de operații și 342 de instrucțiuni. Clădirea 232, tip 2/42, aparține localității 11. Se afișează sănătatea de 30% și poziția orizontală. Înălțimea exactă a fundației nu este aplicată în 040. |
| Transferuri | În 618, 619, 622 și 623 s-au verificat 563, 603, 603 și 606 operații. Cele zece clădiri 233–242 trec la 10 și păstrează proveniența din 8 sau 9. Tab și click pot selecta separat clădirile și steagurile. |
| Salvare | Punctul terminal din 039 avansează în interiorul pasului 17. Două modificări au fost refuzate. Am verificat revenirea la generația veche și reluarea în lansator pe profil separat. |
| Limită | În proba calibrată coincid 3.478 de operații cu observația 167, inclusiv primele 344 dintre cele 490 din pasul 17. Oprire la scriptul 302, sarcina 36, PC 102300, operand 102465, după 6.398 de instrucțiuni. Generatorul inițial, economia și viața orașului rămân incomplete. |

## Pachete și regresii

| Kit privat | SHA-256 |
| --- | --- |
| Linux x64 | `787efe3d75a027329e5c8aafaf16c0629b5baff02361da13dc4180940b30f828` |
| Windows x64 | `56811038e7324000d13e36f2becd014b0ff0370b5b85f6aef7b1592542790579` |

Candidatul ec957d8 a fost exclus după eșecul traseului sintetic scurt. Am refăcut pachetele din clona curată c5977f7. Verificarea a trecut pentru cele 76 de fișiere din fiecare listă, 536 de teste Linux, 25 de teste ale editorului și modulelor, 12 amprente și 24 de comparații temporale. Am verificat traseele vechi, revenirea, editorul, vizualizatorul, schimbarea hărții, reperul și obiectivul. Exportul Qt și cel din linia de comandă sunt identice. Win64 a rulat prin Wine cu ferestre și sunet de test, în ambele sensuri pentru transferul salvărilor. Recepția pe Windows fizic și audiția la difuzoare sunt deschise.

Instalarea este în `~/.local/share/black-and-white/native/040-c5977f7`. Directorul `pachete` conține arhivele fără datele comerciale. Păstrează separat lumile, salvările și instalările originale. Pentru revenire folosește `../039-cecf451/Lansează.desktop` și copia salvării precedente. Cele trei rezultate ale mandatului rămân deschise.
