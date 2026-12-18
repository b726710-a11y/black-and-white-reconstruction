# Recepția 033 · 18 decembrie 2026

Sursa de construcție `1b32b2f219119424924f96e973619e894e2130ca`. Versiune locală parțială pentru datele de joc ale proprietarului. Compilarea dintr-o clonă curată și pachetele extrase au fost verificate pe Fedora. Verificarea clientului Windows x64 folosește Wine. Niciuna dintre campanii nu a fost parcursă integral.

## Black & White 1.20

| Verificare | Rezultat |
|---|---|
| A doua deplasare, 551–556 | 304 vectori de poziție și 48 de citiri de viteză au coincis. La scrierea lui 0,3 după repaus, pasul intern devine 1966. Înălțimea cerută se păstrează până la ordinul următor. |
| Traseul spre mal, 552 | Din 100 de vectori de poziție, 33 prezentau erori pe verticală înaintea corecției. Interpolarea după filtrarea vârfurilor joase a eliminat diferențele. Sosirea pe traseul de control este la 788. Scena jucabilă rulează numai începutul acestei deplasări. |
| Închiderile în mers, 555 și 556 | La 93, poziția curentă și cea precedentă corespund predicției și ultimei deplasări. Cererea 379 păstrează destinația în încă două câmpuri. Martorul folosește 427. Cele patru închideri după sosire au acțiunea 385. |
| Animațiile, 559–562 | 416 citiri de stare. Comenzile 393 și 392 înlocuiesc gesturile 224 și 223. La o repetare sunt necesare 45 și 40 de actualizări. Cu −1, niciun răspuns pozitiv în 96 de citiri pe sătean. După gestul 407, așteptarea de 0,7 s se încheie la 118 și la 274. Două cedări înaintea așteptării în a doua probă sunt incluse în durată. |
| Client | Două replici în mixerul izolat, 11 comenzi de animație, 35 de citiri de stare și șapte pași spre mal. La 267, lumea pregătită pentru 268 include prima deplasare. Pozițiile și ținta camerei sunt păstrate, iar câmpul vizual de prezentare de 56° lasă loc deasupra capetelor. Revenirea la camera liberă restabilește 43°. |
| Limita actuală | Script 185, PC 45494, SYS278 la 274. Fără selecție, 37.508 instrucțiuni și 972 de citiri. Cu o selecție, 37.517 și 969. Cu sonorul prelungit trei actualizări, pasul 277 și 37.878 de instrucțiuni. |

Cu doar camera, limita rămâne 212 la verificarea vocii. Cu intrările manuale fără cameră, 159. Redirecționarea în mers, coliziunile, modelele și animațiile originale, ieșirea audio fizică și un martor original cu sunet activ rămân de verificat.

## Creature Isle

| Verificare | Rezultat |
|---|---|
| 537, 549, 550 | 96, 121 și 121 de operații în martor, lista normală și lista inversată. Cererile grupei 1 pe subtipul 16 se păstrează în ordinea trimisă. Prima creatură rămâne identică. |
| 557, 558 | Cele 233 și 188 de operații observate coincid pentru cele două programe de control. Modul 1 al ultimului END rămâne refuzat. S-a probat separat varianta cu numai modul final corectat la 0, inclusiv eliberarea referințelor. |
| Două ținte suplimentare | La vârsta nouă, 108 și 110 au scările 0,9 și 1 și alinierile +0,3 și −0,3. Grupa 0 conține 0, iar grupa 1 conține 21 și 22. Forțele inițiale sunt calculate numai pentru secvența măsurată. Stările de la pașii 550 și 1120 față de originea condiționată au fost verificate pe citirile vii. |
| Client și limită | Tab identifică separat țintele 108 și 110, companionul 212 cu cinci acțiuni și cele două steaguri. La pasul 16, script 313, sarcina 12, PC 108581, sunt 5.547 de instrucțiuni. Compararea cu prefixul 167 acoperă 2.999 de operații, inclusiv 137 din 272 în pasul 16. Urmează proprietatea 20 a obiectului 112. |

Fără fișierul de calibrare a forței sau cu starea deplasată, execuția se oprește la PC 108468. Fără cele două extrageri inițiale, limita este la pasul 8. Acțiunile sunt înscrise pe obiectele scriptului. Nu s-a verificat efectul lor comportamental. Câmpul de pe fișa închisă la +74 nu certifică scara 8. Controalele ulterioare 563 și 564 îl disting de această scară și aparțin etapei următoare.

## Continuitate și livrare

- 483 + 25 teste, 12 amprente de arhive și 24 de comparații de timp. Mapările de legare includ nucleul, cititorul și scriptul în ambele extensii. Pachetele extrase au câte 69 de fișiere verificate.
- În ambele ediții, Linux–Linux, Linux–Win64 și Win64–Linux au păstrat jurnalul, următoarea actualizare și starea târzie. În proba Linux cu BW, 47 de cadre de deschidere au avut mediana 16,732 ms și maximul 29,559 ms. Eșantionul scurt nu constituie o garanție de performanță.
- Verificările păstrează punctele de reluare din 028–032. Pentru 032, amprenta veche se verifică în momentul anterior primei operații suplimentare. Salvarea manuală păstrează copia precedentă. Cele trei migrații includ CI și două durate de dialog BW. Șase modificări de jurnal au fost respinse.
- Verificarea comenzii din lansator s-a făcut pe ecran virtual, cu date de test. La pasul 180, F5 a salvat cursorul 55.424, iar după F9 redarea a continuat până la limita 274. CI a păstrat separat jucătorii An și Ana și a ajuns la 16.
- Proba de modding prin Centru și procesul C++ a alternat terenul de bază cu modul, de două ori pe ediție, cu patru sloturi și opt generații. Înălțimile observate au trecut de la 20,69 la 28,81 în BW și de la 68,38 la 76,38 în CI. Testele grafice separate au deschis ambele variante. Regulile de joc create de comunitate și obiectivele de hartă rămân deschise.

[Reluare și comenzi](NEXT-SESSION.md) · [Ghid](SESIUNE-NATIVA.md) · [Evidențe](../evidence/native-play-033.json)
