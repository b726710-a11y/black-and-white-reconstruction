# Recepție locală 042 · 18 decembrie 2026

Sursa de execuție este `60c38f0fc702e72cab1602ba5468fca9ee90f987`. Instalarea conține două începuturi de campanie. Consultă [ghidul](SESIUNE-NATIVA.md) pentru pornire, import și revenire.

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Lansator | Opt variante. Două replici implicit, până la pasul 304. Pentru scena cea mai lungă, alege **BW · 12 replici + film + efect** și apasă **C**, apoi **Spațiu** la prima pauză. |
| Import | Din Centru, cu sau fără ZIP pe lângă instalarea ambelor ediții, am obținut 45 de fișiere identice însumând 82.214.192 de octeți. Cele două importuri au trecut și din arhiva Linux extrasă. Salvările de referință și imaginea de instalare au rămas intacte. |
| Film | Nouă replici, 31 de animații disponibile, film de 1.601 cadre. În lansatorul de test am salvat la pașii 180, 312 și în film la cadrul 277. După F9, Spațiu și finalul filmului am salvat la 695. Cadrul terminal 1.601 a rămas în pasul filmului. |
| Limită vizuală | F9 în film restabilește camera liberă. După ultimul cadru apasă **C** pentru revenirea la scenariu. În proba separată cu camera scenariului am comparat imaginea efectului activ cu cea având efectul ascuns. |
| Sunet și efect | Probele 636–639 verifică eliberarea camerei și modul interfeței. 648/649 verifică 192/1.092 operații. Cei doi indicatori audio sunt 101 și 152, cu 90.111 și 41.919 eșantioane. După reluare poziția redării folosește timpul nominal. Nu s-au verificat difuzoarele. |
| Prag | La pași manuali camera se eliberează la 625, iar 101 apare la 640. Cererea mâinii la 669 precede al doilea sunet. Cu faza de 90.000 µs, 152 apare la 669 și mâna la 670. Cauza opririi este lipsa modelului mâinii. |
| Salvări | Din 041 cadrul intermediar 820 rămâne în film, iar oprirea la 46.150 continuă cu efectul în același pas. Două alterări au fost refuzate. |

## Creature Isle

Lumea cu timpi calibrați rămâne distinctă de un import obișnuit. Perechile 634/635 și 640/641 verifică separat cererea actorului 108 și distanța la clădirea 232. Au fost 563/567, respectiv 604/608 operații. Conversia stivei din inspecția a patru capturi externe păstrează cele șapte valori existente. Cazul este testat și cu date modificate.

| Lume calibrată | Rezultat la pasul 17 |
| --- | --- |
| Fără geometrie | Actorul 108 primește 248 către 232. Scriptul 309 cere poziția fundației la PC 105318 după 6.589 de instrucțiuni. Am verificat 3.530 de operații executate cu calibrarea inclusă și separat un argument încă neconsumat. |
| Cu geometrie | Actorul 110 primește 75 pe el însuși. Scriptul 301 se oprește la PC 102230 după 6.607 instrucțiuni. Sunt 3.547 de operații cu calibrarea inclusă, dintre care 413 din 490 în pasul 17. Finalizarea muncii nu a fost observată. |

Am verificat reluarea din 038, 039, 040 și 041. Din 041 am verificat ambele lumi, inclusiv revenirea la generația precedentă și refuzul a două modificări pe caz.

## Pachete, regresii și modding

Din clona curată s-au construit pachetele Linux x64 și Windows x64, cu câte 84 de fișiere verificate prin SHA-256. Prima suită a depășit limita de 200 s cu alte sarcini active. Am extins doar limita de timp la 268 s în procesul de verificare. Cele 569 de teste au trecut în 173,7 s. Au trecut și cele 25 de teste ale editorului și modurilor, 12 amprente și 24 de comparații temporale. Cele șase probe ale clienților au inclus transferuri Linux și Win64 prin Wine în ambele direcții, cu profil, selecție, audio de test și pasul următor.

Am verificat modificarea înălțimii în ambele ediții. În BW, editorul și linia de comandă au produs aceeași arhivă pentru patru cote, un reper și un obiectiv cu două ținte. Reperul și obiectivul se păstrează după încărcare. La reimport am verificat și păstrarea componentelor după film. Rămân de verificat plasarea generală, regulile extinse și salvările de durată.

[Registrul](../metadata/progress/games.json) are 146 de observații cu [dovezile 042](../evidence/native-play-042.json). G1 este blocat de lanțul istoric. G4 și G6 sunt neevaluate. Celelalte șase criterii rămân parțiale. Nu există un procent nou de potrivire binară ori o campanie încheiată. Windows nativ interactiv și acceptanța umană rămân deschise.

## Revenire

Pe stația de lucru folosește directorul privat `~/.local/share/black-and-white/native/041-4477403`, lansatorul lui și salvarea de dinaintea avansului. Păstrează generația precedentă înainte de o nouă scriere. Instalările originale sunt separate.
