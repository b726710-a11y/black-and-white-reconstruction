# Verificări de regresie pe Linux

## Centru și cititor dbd05b9

Din arhiva BW-Cititor extrasă, rulează `timeout 180s python3 -IB tools/verify_reader.py`. Sunt 739 de probe, inclusiv 26 pentru coada de apeluri și 41 pentru poziții. [Raportul cititorului](../evidence/sdk-queued-reader.json) păstrează amprentele pentru Linux și Win64 prin Wine 11.23. Cititorul Linux a fost construit cu g++ 14.3.1, cel Win64 cu MinGW 16.2.1.

Pentru [verificările Centrului](../evidence/sdk-center-compare.json), deschide un terminal în kitul extras, pe un ecran disponibil. Comenzile creează numai fișiere temporare pentru teste.

~~~sh
timeout 35s python3 -IB check_recovery.py .
timeout 55s python3 -IB tools/check_center_gui.py .
timeout 65s python3 -IB tools/check_viewer.py .
timeout 75s python3 -IB tools/check_creator.py . --markers --display
~~~

Pe Windows folosește `py -3 -IB -X utf8` în loc de `python3 -IB` și rulează fiecare comandă cu un termen de cel mult 120 s. Proba automată a ferestrelor nu este o evaluare umană. Pe Linux, verificarea a folosit Xwayland virtual și ALSA null. Prima încercare nu a găsit ieșire audio în profilul izolat. Am păstrat refuzul erorilor Godot, am configurat ieșirea doar pentru test și am repetat verificările. Sunetul fizic rămâne neverificat.

Regresia pe copia curată a acoperit 254 de teste principale, 25 de editor, opt de laborator, 33 de analiză și trei de atelier. Separat am verificat 12 amprente și 24 de comparații de timp. Nu aduna cele 739 de cazuri cu testele Linux. Unele suite sunt exercitate prin ambele căi.

## Cititorul cb5833d

În directorul extras, rulează `timeout 40s python3 -IB tools/check_world.py ./reader-linux` și `timeout 40s python3 -IB tools/check_level.py ./reader-linux`. Compară cele 142 și 53 de probe de lume și cele 44 plus 44 de probe de nivel cu [rezultatele](../evidence/sdk-scene-reader.json). Win64 a fost verificat prin Wine 11.23. Pe Windows se folosesc aceleași scripturi, cu `py -3 -IB -X utf8` și `reader.exe`. Confirmarea interactivă cere o sesiune Windows disponibilă.

Păstrează refuzurile pentru citiri inițiale folosite, stări neobservate, date trunchiate, zone ambigue și profiluri fără dovada unui import. Vezi [reluarea](NEXT-SESSION.md) pentru cele 12 programe de laborator, verificările de integritate și limitele. Comenzile de comparație PE sunt în [analiza privată](PRIVATE-PE.md).

## Cititorul 6b793ef

Din dosarul său, rulează `timeout 40s python3 -IB tools/check_world.py ./reader-linux` și `timeout 40s python3 -IB tools/check_level.py ./reader-linux`. În Windows folosește `py -3 -IB -X utf8` și `reader.exe`. Compară [cele 115 și 88 de probe](../evidence/sdk-reader.json). Reproducerea în sesiunea 0 validează execuția nativă în consola Windows. Afișarea și interacțiunea umană sunt verificări distincte.

## Kitul 48f2985

[Raportul SDK](../evidence/sdk-world.json) păstrează amprentele kiturilor, ale cititoarelor și ale rezultatelor. Din directorul kitului Linux folosește `timeout 40s python3 -IB tools/check_world.py Linux/chl-engine`. Pentru Windows din directorul extras rulează `py -3 -IB -X utf8 tools/check_world.py Windows/chl-engine.exe`. Repetă cu `check_level.py`. Cele 93 și 88 de probe se compară între platforme și rămân distincte de cele 268 de teste automate Fedora.

Pentru regresia de interfață, în copie și fără un profil personal, rulează `python -IB tools/check_center_gui.py .` cu PySide6. S-au verificat alegerea ediției, fila de salvări, dialogurile, restaurarea și refuzul unei copii corupte. Sesiunea Windows 0 a emis o avertizare pentru scalarea DPI. Pentru acceptarea umană pe un ecran disponibil, pornește `center.cmd`, repetă operațiile cu o copie, verifică redimensionarea, focusul și revenirea cu Ctrl+1. Notează ediția, versiunea, scala monitorului și rezultatul separat.

## Centru și copii ale progresului

Cu un kit de încredere, `timeout 125s python3 -IB tools/check_viewer.py "$KIT"` cere Pillow și un afișaj. Verifică fiecare ediție ca primă selecție, apoi cealaltă și revenirea. Datele de test și texturile BC2 sunt generate în director temporar. Testul refuză cadre goale, geometria modificată după revenire și erorile de ieșire. Pentru restaurare folosește `timeout 45s python3 -IB tools/check_recovery.py "$KIT"` fără date comerciale.

`timeout 25s python3 -B -m unittest discover -s tests -p test_profile.py` verifică păstrarea fișierelor necunoscute, a fișierelor și directoarelor goale, antetele și inventarul celor două ediții. Include o cale către un director redirecționat pe Windows, arhive alterate, ediție greșită, fișiere modificate în timpul citirii și eșecul publicării. Verifică separat întârzierile și conflictele prin `test_win_publish.py`.

`timeout 14s python3 -B -m unittest discover -s tests -p test_slots.py` acoperă selecția greșită, lipsurile, căile indirecte, alterarea arhivei, lipsa spațiului, modificarea în timpul citirii și refuzul suprascrierii. Testele motorului folosesc și cititorul compilat cu date sintetice. Testele Qt din `test_center.py` aparțin aceleiași suite.

Pentru scurtătura de încredere, rulează `timeout 53s python3 -IB tools/check_center.py "$DESKTOP" "$KIT" --archive "$ARCHIVE"`. Comanda folosește un afișaj Xwayland separat cu geometria implicită Fedora, trece prin file și editor, deschide terenul în clientul exportat, revine și închide centrul din tastatură. Fără arhivă se verifică doar traseul până la editor și înapoi.

## După o clonare

Din rădăcina proiectului, cu Python 3.11+, PySide6, Pillow, NumPy, CMake, un compilator C++20 g++, Make, GNU objdump și desktop-file-validate, rulează comanda de mai jos.

    timeout 348s python3 tools/anti_regression.py

Verificarea folosește un director personal temporar, fără kituri, conturi, salvări personale, Wine sau jocurile instalate. [Fluxul GitHub Actions](../.github/workflows/linux.yml) verifică fiecare integrare în `main` și fiecare cerere de integrare. Cifrele de mai jos provin din [rularea d2f6dca](https://github.com/b726710-a11y/black-and-white/actions/runs/49959089211). Verifică revizia exactă când compari alte rulări.

| Zonă | Probă de păstrat |
|---|---|
| Unelte, SDK și motor CHL | 600 de teste pentru inventar, citire, scripturi proprii, registru, teren, reluare între procese, lansatoare și coerența pachetului. |
| Hărți și provocări | 25 de teste, dintre care 20 apar și în [editorul de hărți](../community/README.md). Celelalte cinci provin din `island.test_editor`. Verifică și cele 12 amprente ZIP. Scrie o valoare și apasă direct Ctrl+S, Ctrl+E sau F5. Simulează un alt editor care a schimbat fișierul. |
| Motorul nativ | Compilează ținta check_time într-un director gol. Verifică două formate de script, șase frecvențe și două trasee de reluare. Rezultatul trebuie să coincidă cu secțiunea clock din raport. |

Folosește [regulile atelierului](../community/docs/BIBLIA.md) la o schimbare de format. Dacă o amprentă diferă, compară proiectul, textul generat și structura arhivei. Actualizează referința numai după ce ai verificat noul comportament în joc. Pentru pachetul standard, [sursa livezii](../examples/authoring/orchard.txt) și ambele programe proprii încorporate sunt verificate prin [amprentele de compilare](../evidence/engine.json).

## Analiza PE în GitHub Actions și local

Cele 279 de teste standard sunt urmate de 33 de teste pe date sintetice, în total 312. Folosește un mediu Python separat, cu [versiunile fixate](../tools/pe-requirements.txt). Din acel mediu rulează comanda de mai jos.

    timeout 28s python3 -B -m unittest discover -s tests -p pe_optional.py -q

## Verificări suplimentare pe stația Fedora

Laboratorul adaugă opt teste și Atelier CHL încă trei, în total 323 cu analiza PE. Amprentele, cele 24 de comparații de timp și probele grafice rămân separate. Cele 20 de teste ale editorului de hărți sunt deja incluse.

Pregătește [uneltele Java](AUTHORING.md#reproducere-pe-fedora), Bubblewrap, Cairo, epoxy și [SDL3](PLATFORM-SDK.md). Dacă folosești un director personal temporar, copiază acolo doar memoria locală a surselor Java în `~/.local/share/black-and-white/authoring/source-cache`. Când antetele SDL3 sunt în afara căilor standard, adaugă la configurarea `island` opțiunea `-DSDL3_INCLUDE_DIR="/cale/către/include"`. Directorul indicat trebuie să conțină `SDL3/SDL.h`.

    timeout 15s cmake -S engine -B build/native -DCMAKE_BUILD_TYPE=Release
    timeout 38s cmake --build build/native -j2
    timeout 15s cmake -S island -B build/island -DCMAKE_BUILD_TYPE=Release
    timeout 38s cmake --build build/island --target insula -j2

    timeout 20s /usr/bin/python3 lab/test_lab.py -q
    timeout 78s env QT_QPA_PLATFORM=offscreen /usr/bin/python3 workshop/test_atelier.py -q
    timeout 42s /usr/bin/python3 -I play/check_editor.py
    timeout 65s /usr/bin/python3 -I play/check_modkit.py
    timeout 95s /usr/bin/python3 -I island/check.py
    timeout 38s /usr/bin/python3 -I island/check_desktop.py
    timeout 38s /usr/bin/python3 -I island/check_editor.py
    timeout 68s /usr/bin/python3 -I island/check_workshop.py

Testele GIO pornesc scurtăturile reale pe afișaje separate. Cel pentru hărți verifică ultimul exemplu, al doilea și întoarcerea la primul, apoi salvează 7 locuitori din tastatură. Cel pentru livezi verifică recolta și o capacitate de 7. Testul de recuperare deteriorează exclusiv o copie temporară și verifică cele patru porniri, păstrarea fișierului defect, reluarea manuală și următoarea salvare automată. Testele grafice folosesc placa video și stări temporare.

Pentru [exportul Godot construit separat](../runtime/README.md), cu xdotool și ImageMagick, rulează `timeout 45s python3 -IB tools/check_landscape_view.py --client "$CLIENT" --display --controls`. Proba pornește vizualizatorul fără a-i impune rezoluția, verifică poziția și dimensiunea pe un afișaj izolat, apasă butoanele și compară imaginile după revenire. [Probele cu intrări private](VERIFICARE-REFERINTE.md) sunt separate.

La schimbarea integrării Wine, verifică [lansatoarele locale](JOC-FEDORA.md) și profilul separat Skirmish. Pentru fiecare hartă modificată verifică scena, camera, populația și ieșirea prin meniu. Un mesaj fatal de tip Unhandled page fault sau Unhandled exception din orice parte a jurnalului anulează rezultatul aparent reușit al procesului Wine. Comanda Continue Game dovedește doar continuarea sesiunii deschise.

## Predare și revenire

Folosește ramuri separate și verifică diferențele înainte de integrare. Generează pachetul într-un director nou după commit.

    timeout 25s /usr/bin/python3 -I tools/package_linux.py DIRECTOR_NOU
    (cd DIRECTOR_NOU && sha256sum -c SHA256SUMS)

Compară exportul realizat cu tools/export_modkit.py cu fișierele urmărite în Git-ul editorului. Într-un director separat verifică despachetarea, cele 12 hărți, cele patru provocări și rularea jocului. Păstrează în afara Git toate datele comerciale și de utilizator. Pentru o comparație cu versiunea precedentă folosește un worktree detașat la `modkit-v0.2.0` sau `v0.2.0` în depozitul portabil. Nu schimba starea utilizatorului în timpul verificării.
