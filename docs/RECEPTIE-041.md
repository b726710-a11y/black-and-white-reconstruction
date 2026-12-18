# Recepție locală 041 · 18 decembrie 2026

Sursa de execuție este `44774030f537116eb6464c187757e29630f1ce9c`. Versiunea locală deschide două fragmente de campanie. Consultă [ghidul](SESIUNE-NATIVA.md) pentru pornire, comenzi și revenire.

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Lansator | **BW · 2 replici** rămâne alegerea inițială și a ajuns la pasul 304. Lista are opt opțiuni. Varianta **BW · 12 replici + film** folosește un director distinct și păstrează alegerea jucătorului și a hărții. |
| Gesturi și mal | Sunt disponibile 31 de animații locale cu 1.089 de cadre și 22 de articulații. La pasul 492 ambii părinți sunt vizibili în cadrul apropiat. Proba ascunde și readuce fiecare model, apoi compară pixelii la aceeași poziție a camerei. |
| Dialog | La 180, F5 a păstrat poziția 53.377. În pasul 311, cele două poziții erau 16.513 și 6.273. După F9 au ajuns la 18.688 și 8.448. La cererea filmului sunt încheiate nouă dintre cele douăsprezece replici. |
| Film și muzică | Probele 628 și 629, pe copii locale de laborator, au înregistrat 157 și 311 operații. Au cerut filmul la 578 și s-au închis normal la 636. În aplicația nativă, cu timpi de redare măsurați separat, filmul începe la 580 cu avans manual sau 606 cu mixer nominal. Muzica 54 este cerută la 8. |
| Salvare | În lansator, F5 a păstrat cadrul 272, F9 l-a redeschis în pauză, apoi Spațiu a continuat până la 1.601 fără salt de timp în lume. Proba automată separată a verificat cadrele 0, 820, 1.600 și confirmarea 1.601. La reluare jurnalul final este identic cu cel continuu. Sunt refuzate trei jurnale modificate, șapte comenzi incompatibile și două resurse alterate. |
| Limită | După film, eliberarea balenelor și mutarea actorilor, scenariul 185 cere efectul SYS326 la PC 46150. Sunetele au fost verificate pe mixer de probă. Sincronizarea muzicii, faza gesturilor, balenele provizorii și corespondența vizuală completă rămân de verificat. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Înălțime | Șapte controale pe patru poziții și trei configurații de teren pentru modelul 2/42. Cu datele opționale de fundație, clădirea 232 primește înălțimea 23,5136585. Poziția pe orizontală și legăturile cu localitățile se păstrează. |
| Lucrători | Controalele 626 și 632 au executat 621 și 637 de operații. 627 și 633 au executat 366 și 402, inclusiv citirea și rescrierea proprietăților 32 și 35. Trecerea de la lucrătorul 36 la 37 lasă cererea de acțiune 248 în așteptare. |
| Limită | La 17, cu valorile inițiale măsurate, sarcina 37 din 309 ajunge la SYS72, PC 105229, după 6.494 de instrucțiuni. 3.505 operații executate se potrivesc cu observația de referință. Cele patru argumente ale cererii următoare au fost comparate separat. La 17 sunt 371 de operații executate și patru argumente în așteptare din 490. |
| Reluare | În aceeași lume calibrată am deschis salvările din 038, 039 și 040. Au trecut revenirea și refuzul a șase jurnale corupte. Tab și click permit selectarea fundației și a celor zece clădiri transferate. Probele nu demonstrează construcția până la capăt sau un generator autonom de joc. |

## Pachete, moduri și revenire

| Kit privat | SHA-256 |
| --- | --- |
| Linux x64 | `7baa5c406c9e4c29a14d0d580e705213a1ffb2ef6f8f8bef58e1a053d89046cf` |
| Windows x64 | `ffb2527688052fcbb2ae91c02c4dd3990921f3eeaabccd38d9e907a22fcd6d4f` |

Am verificat câte 80 de fișiere după extragere, 551 și 25 de teste Linux, 12 amprente de arhive și 24 de comparații de timp. Ambele sensuri de schimb Linux și Win64 prin Wine au păstrat selecția, următorul pas și starea observată. În prima serie toate cele șase verificări au trecut, însă serviciul a depășit timpul de oprire după ieșirea procesului principal. Am reluat proba cu film, așteptând explicit închiderea Wine. Două porniri independente au produs amprente diferite. Intrările consemnează faza reală a camerei. Am verificat că schimbarea exclusivă a fazei produce o altă amprentă și că ambele salvări se reconstruiesc exact cu datele proprii. Testul s-a închis normal. Nu există recepție pe Windows nativ sau pe difuzoare fizice.

În ambele ediții, terenul de bază și cel modificat păstrează stări distincte la comutare. Editorul și CLI au produs aceeași arhivă BW cu patru înălțimi, reper și obiectiv cu două selecții. Windows prin Wine a putut continua obiectivul început pe Linux. Reimportul unei hărți modificate păstrează filmul, muzica, fundația și animațiile. Editorul general de scenarii și campaniile complete rămân în lucru.

Instalarea este în `~/.local/share/black-and-white/native/041-4477403`. Directorul `pachete` conține arhivele fără resursele comerciale. Pentru revenire păstrează copiile de dinainte de F5 și folosește `../040-c5977f7/Lansează.desktop` din directorul instalării. Nu suprascrie o salvare din altă lume.
