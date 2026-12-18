# Atelier de hărți · Linux

## Prima hartă

1. Pe Fedora deschide **Atelier de hărți** de pe Desktop sau din meniul KDE. Așteaptă să apară harta. În **Exemple** alege una din cele 12 hărți. Poți începe cu **Portul din zori**. **Nouă** creează o așezare pe terenul ales.
2. Selectează **Satul tău**. În dreapta poți schimba tribul, miracolul, numărul de locuitori, hrana și lemnul. Selectează **Pădure** în stânga, apoi apasă pe un loc liber. Indicatorul verde arată unde încape obiectul. Un marcaj roșu anunță apă, pantă sau suprapunere.
3. Trage simbolurile cu butonul stâng. Rotița mărește vederea, butonul drept deplasează harta și procentul revine la încadrarea inițială. Esc anulează plasarea. Ctrl+Z și Ctrl+Y anulează și refac modificările. Poți elimina obiectul ales cu Delete.
4. **Salvează** păstrează o ciornă JSON. Ctrl+Shift+S salvează o copie. Exemplele se deschid ca modele. **Exportă ZIP** include harta, rețeta și instrucțiunile. Poți redeschide ZIP-ul direct din editor. Nu este necesară dezarhivarea pe stația aceasta.
5. Pentru probă, lasă volumul de instalare montat și apasă **Joacă**. Se deschide o fereastră separată. Apasă Esc la sigle. La prima rulare scrie un nume, confirmă cu OK și lasă introducerea să ruleze. Jocul intră întâi în campanie. Când meniul devine accesibil, folosește Esc, **Quit Black & White**, **Yes**. Revino în editor și apasă din nou **Joacă**.
6. În lista Skirmish alege numele indicat jos de editor. Începe cu `A_` și se termină cu opt caractere care se schimbă odată cu proiectul. Apasă **Start Game**, verifică titlul și autorul și alege **Go!**. În joc poți trage terenul ca să deplasezi camera.
7. După ce satul a avut timp să se formeze, deschide **Esc → Statistics → Town Stats → Numeric**. Urmărește **Final Total Population** împreună cu nașterile și decesele. Prima citire poate fi prea devreme. Pentru întoarcere alege **Main Menu → Continue Game**. Pentru ieșire alege **Quit Black & White → Yes**.

### Ce instalare îți trebuie

| Terenuri | Exemple | Ce folosește harta |
|---|---|---|
| Primele opt | Portul din zori, Golful de chihlimbar, Creasta de jad, Insula norilor, Valea salciilor, Răsărit la golf, Stâncile reci, Câmpia cu izvoare | Black & White 1.20 |
| Ultimele patru, marcate CI | Laguna de corali, Arcul de piatră, Reciful verde, Insula mare | Black & White 1.20 și terenul din instalarea locală Creature Isle |

Joacă toate hărțile în Black & White 1.20. Hărțile marcate CI au nevoie de extensie instalată lângă joc. Când trimiți unul dintre aceste ZIP-uri, indică această cerință destinatarului. Pentru cele 12 hărți am verificat în joc imaginea 3D, camera, populația și ieșirea normală. La Golful de chihlimbar sunt 14 locuitori, iar pe celelalte hărți sunt câte 12.

Sunt hărți de construcție liberă, fără adversar sau obiectiv final programat. Editorul desenează o schemă de amplasare. Motorul Windows al instalării Black & White 1.20 rulează pe Fedora prin Wine și desenează lumea 3D. Nu s-a măsurat o echivalență vizuală cadru cu cadru. Campaniile, modificarea terenului, modelele 3D, animațiile și scripturile de misiune au fluxuri diferite de lucru.

## Lucrează cu mai multe copii

**Ctrl+S**, **Ctrl+E** și **F5** folosesc valoarea tocmai tastată, chiar dacă nu ai apăsat Enter. Dacă ai deschis același JSON în două ferestre și prima l-a salvat, a doua îți cere să păstrezi separat modificările cu **Ctrl+Shift+S**. Editorul verifică dacă proiectul de pe disc s-a schimbat înaintea unei salvări obișnuite.

În ediția portabilă apasă **Instalare…** sau **Ctrl+L** când ai ales un director greșit ori vrei să treci la o instalare completă. Proiectul și istoricul de anulare se păstrează. La verificarea din terminal, comanda `check` afișează amprenta fișierului primit. Pentru o arhivă nemodificată trebuie să fie aceeași cu amprenta de la `pack`.

## Unde găsești lucrurile

| Ce cauți | Unde se află |
|---|---|
| Proiectul și integrarea Fedora | `.` |
| Git-ul separat al editorului | `community` |
| Proiecte editabile salvate implicit | `~/.local/share/black-and-white/mods/projects/` |
| Cele 12 ZIP-uri pregătite pentru probă | `~/.local/share/black-and-white/mods/exports/` |
| Instantanee JSON pentru Joacă | `~/.local/share/black-and-white/mods/play/` |
| Profilul și jurnalul pentru Skirmish | `~/.local/share/black-and-white/play/skirmish/bw120/` |
| Campaniile instalate | `~/.local/share/black-and-white/play/bw120/` și `~/.local/share/black-and-white/play/ci/` |

Salvarea în editor păstrează proiectul. În meniul principal Skirmish am găsit Continue Game pentru sesiunea curentă. Am închis jocul fără o opțiune de salvare vizibilă în acel meniu. Reluarea după ieșire rămâne neverificată. Profilul Skirmish este comun hărților din atelier și separat de campaniile obișnuite. Jocul primește doar textul generat în sesiunea curentă. Fereastra lui poate rămâne deschisă după închiderea editorului.

## Schimb de hărți

Trimite numai ZIP-ul exportat cu acordul autorului. Nu include jocul, directorul Data, profiluri, executabile sau arhive de instalare. La deschidere editorul citește rețeta JSON, reconstruiește pachetul și verifică fiecare octet. O versiune recomprimată se respinge. În acest caz, cere rețeta JSON și export-o din nou. Un ZIP valid nu dovedește cine a creat harta.

Cu Git-ul separat folosește `python3 -I mods/launch.py` din rădăcina lui, alege directorul instalării care conține Data și, opțional, CreatureIsle și urmează [ghidul portabil](../community/README.md). Instalarea manuală constă în adăugarea singurului fișier text nou din Scripts/Playgrounds. Dacă numele există deja, păstrează fișierul existent. Pentru revenire scoate doar fișierul adăugat de tine. Ediția portabilă exportă ZIP și nu conține lansatorul de pe Fedora.

## Reproducerea verificărilor

Din directorul proiectului, cu Python de sistem și PySide6, folosește aceste comenzi după nevoie.

```bash
timeout 15s env QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest mods.test_core mods.test_editor -q
timeout 15s /usr/bin/python3 -m unittest discover -s tests -p test_mod_integration.py -q
timeout 42s /usr/bin/python3 -I play/check_editor.py
timeout 60s /usr/bin/python3 -I play/check_modkit.py
timeout 25s /usr/bin/python3 -m mods.cli check community/examples/portul-din-zori.json
timeout 45s /usr/bin/python3 -I play/start.py bw120 --check --scenario community/examples/golful-de-chihlimbar.json
timeout 45s /usr/bin/python3 -I play/start.py bw120 --check --scenario community/examples/arcul-de-piatra.json
```

`check_editor.py` verifică navigarea în scurtătura de pe stație. `check_modkit.py` generează ediția portabilă din HEAD într-un director temporar, îi oferă terenurile doar pentru citire și compară ZIP-urile cu amprentele pachetelor jucate. Nu pornește jocul.

La restaurare, reinstalează scurtăturile cu `timeout 15s /usr/bin/python3 -I play/install_editor.py` din directorul permanent. Materialele de instalare privată rămân cele din [ghidul Fedora](JOC-FEDORA.md). Rularea din surse se face cu `/usr/bin/python3 -I mods/launch.py`.

[Probele locale](../evidence/mod-workshop.json) sunt separate de [regulile formatului](../community/docs/BIBLIA.md). Comutatorul [Skirmish descris de comunitate](https://www.bwgame.net/threads/how-to-get-faster-to-the-online-lan-room.4896/) a fost verificat pe această instalare. Creature Isle afișează selecția hărții, apoi se închide la intrarea în scenă. Pentru extensie rămâne disponibil [lansatorul de campanie](JOC-FEDORA.md).
