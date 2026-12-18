# Insula izvoarelor

Deschide **Insula izvoarelor** de pe Desktop. Începi cu zece unități de apă și șase parcele. Umple patru coșuri cu mere pentru a termina runda. Pe această stație, demonstrația rulează direct pe Fedora, inclusiv fără volumul de instalare. Pentru campaniile din Black & White sau Creature Isle, deschide [scurtăturile celor două jocuri](JOC-FEDORA.md).

![Patru pomi gata de recoltă în scena 3D originală, randată pe Fedora](insula.png)

## Prima rundă

1. Apasă pe un **+** pentru a planta un pom.
2. Apasă pe picătura care apare pe aceeași parcelă. După cinci secunde poți culege merele. Poți lucra la mai multe parcele în același timp.
3. Apasă pe pictograma cu măr pentru a umple un coș. Fiecare pom produce un coș pe rundă. Moara reface rezerva la fiecare șase secunde cât timp rezervorul are loc.

| Comandă | Efect |
|---|---|
| 1–6 | Lucrezi pe parcela aleasă. Numără de la stânga la dreapta, întâi rândul dinspre case, în vederea inițială. |
| Click dreapta și trage, A sau D | Rotești camera. |
| Rotița mouse-ului, R | Apropii sau depărtezi imaginea. R readuce camera la poziția inițială. |
| Spațiu, F1, Esc | Pauză, ajutor și revenire. |
| F5, F9 | Salvezi manual sau încarci ultima salvare manuală. |
| N, apoi Enter | Începi o rundă nouă. Esc anulează confirmarea. |
| Ctrl+Q sau închidere normală | Salvezi automat și ieși. Jocul va relua automat runda. |

Cu clic dreapta pe scurtătură poți alege și **Joacă varianta cu scripturi CHL 8**. Versiunea implicită folosește CHL 7. Ambele includ aceeași livadă. Datele sunt în `~/.local/share/black-and-white/insula/<amprenta-scriptului>/` sau în directorul echivalent din XDG_DATA_HOME. Fiecare variantă are propriile fișiere auto.sav și manual.sav. O a doua instanță cu același script nu poate scrie peste prima. Dacă salvarea automată e deteriorată, jocul păstrează o copie cu numele auto.sav.damaged și adaugă un număr când există o copie mai veche. Încearcă apoi salvarea manuală. La ieșirea normală scrie din nou o salvare automată validă. Când nu poate conserva originalul, oprește scrierea automată și recomandă F5.

## Creează o provocare

Deschide **Atelier de livezi** pe Desktop. Încearcă **O singură sămânță** pentru o primă recoltă în două secunde. Cu **Secetă pe coastă** o udare consumă trei unități, iar moara adaugă câte una. Schimbă regulile și urmărește sus câți pomi poți uda imediat.

![Editorul instalat cu provocarea Secetă pe coastă](atelier-livezi.png)

**F5** pornește jocul din editor. În joc același buton salvează. **Ctrl+S** exportă provocarea și **Ctrl+O** o deschide din nou. Poți trimite doar fișierul `.livada` altui jucător. Regulile identice pe același profil reiau aceeași rundă. Pentru a o lua de la început apasă **N**, apoi **Enter**. Salvările jocului deschis fără provocare își păstrează directorul inițial.

[Exemplele](../examples/insula/) folosesc câte o linie ASCII cu spații simple și LF final. Exemplul `LIVADA1 10 4 5 6 1 1` dă capacitatea rezervorului (2–30), obiectivul (1–6 coșuri), secundele de creștere și de reumplere (1–60), costul udării și aportul morii (1 până la capacitate). Editorul păstrează copii de joc în `~/.local/share/black-and-white/insula/provocari/runde/`. Pentru CLI folosește `build/island/insula --livada examples/insula/ploaie.livada`.

## Modificarea regulilor cu CHL

În **Atelier CHL**, selectează profilul dorit. În **Motor** apasă **Livada**, apoi **Ctrl+Enter**, **F5** și **Joacă în 3D**. [Sursa proprie](../examples/authoring/orchard.txt) folosește trei scripturi.

- Orchard pornește automat și transmite numărul de acoperișuri și de zile uscate către Collect. Valoarea finală groves stabilește obiectivul între 1 și 6.
- Collect calculează waterYield, capacitatea rezervorului între 2 și 30.
- AdjustWater primește nivelul curent, capacitatea și o modificare de −1 sau +1. Motorul verifică toate rezultatele la pornire. Nivelul trebuie să scadă la udare și să crească la alimentare, fără să depășească limitele. Apoi simularea aplică valorile calculate de script la pas fix de 1/60 s.

Pentru proba din [raport](../evidence/island.json), înlocuiește `groves = 3` cu `groves = 4` și `unitsNow + unitDelta` cu `unitsNow + unitDelta * 2`. Compilează din nou. Vei avea nouă unități de apă și o țintă de cinci coșuri. Prima udare lasă șapte unități. Apasă F5 în atelier pentru a verifica variabilele sau F5 în fereastra insulei pentru a salva runda.

## Reconstrucția pe Fedora

Sunt necesare CMake, Ninja, un compilator C++20, antetele și biblioteca SDL3, libepoxy, Cairo și OpenGL 3.3. Python verifică sursa și cele două programe CHL proprii din island/fixtures înainte de încorporare. Construcția implicită funcționează fără SDK-ul privat. Dacă modifici orchard.txt, adaugă opțiunea `-DINSULA_RECOMPILE_CHL=ON` la configurarea CMake pentru a folosi [compilatoarele Java locale](AUTHORING.md). Cu opțiunea oprită, o sursă schimbată oprește compilarea, pentru a evita folosirea unui program învechit. La rulare sunt necesare bibliotecile de sistem și un afișaj grafic. Scurtătura pornește direct executabilul instalat în `~/.local/lib/black-and-white/insula/insula`.

Din rădăcina permanentă a proiectului rulează comenzile de mai jos. Instalarea actualizează doar intrările pentru insulă.

```bash
timeout 15s cmake -S island -B build/island -G Ninja -DCMAKE_BUILD_TYPE=Release -DPython3_EXECUTABLE=/usr/bin/python3
timeout 90s cmake --build build/island -j3
timeout 10s /usr/bin/python3 -I island/install.py
timeout 35s cmake --build build/island --target check_time -j2
timeout 10s build/island/check_time
timeout 95s /usr/bin/python3 -I island/check.py
timeout 38s /usr/bin/python3 -I island/check_desktop.py
timeout 65s /usr/bin/python3 -I island/check_workshop.py
timeout 35s /usr/bin/python3 -I island/check_editor.py
```

Proba check_time verifică ordinea evenimentelor și starea după pauză. Proba check.py folosește Bubblewrap, placa video și socketul Wayland, cu directoare temporare goale și fără acces la rețea, proiect sau volumele jocurilor. check_desktop.py pornește scurtătura prin GIO pe un afișaj Xwayland separat și reia salvările într-un proces nou. check_workshop.py folosește butoanele Qt ale atelierului, pornește scena cu scriptul CHL 8 modificat și citește valorile din salvare. check_editor.py pornește Atelier de livezi prin GIO și verifică recolta din joc și salvările. Probele cu interfață necesită PySide6, PyGObject, xdotool, Xwayland și motorul CHL compilat conform [ghidului](MOTOR-CHL.md). Pentru a păstra imaginile de control, folosește un director inexistent.

```bash
lot=$(mktemp -d)
timeout 15s build/island/insula --ci --check "$lot/proba"
```

## Limite

Insula 1.1.1 folosește o singură scenă originală cu patru provocări editabile. Geometria, animațiile și regulile sunt proprii. Nu are sunet, campanii, creaturi sau import de salvări din cele două jocuri. [Motorul de scripturi](MOTOR-CHL.md) este portabil. Aplicația 3D a fost construită și probată pe Fedora x86_64.
