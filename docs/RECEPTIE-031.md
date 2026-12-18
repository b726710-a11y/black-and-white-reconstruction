# Verificarea versiunii 031 · 18 decembrie 2026

**Versiune intermediară privată.** Am compilat C++20 și Godot 4.8 în clona curată `ddbabcfe28c2c0ba50bfd67828fcc6b715823af9`. Am verificat legarea modulelor de sesiune, citire și scripturi pentru ambele platforme, apoi cele 67 de fișiere ale fiecărui kit, înaintea arhivării și după extragere în directoare noi. Datele originale se importă separat.

[Comenzi, import și salvări](SESIUNE-NATIVA.md) · [Versiunea anterioară](RECEPTIE-030.md)

## Probe și limite

| Probă | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansator Fedora, fereastră izolată | Pauză la 8, V, C, deplasare și gesturi. F5 în timpul primei replici, F9 și continuare până la 252, apoi o nouă reluare | Profil separat, pauză la 7, avans manual și automat, salvare și reluare la 16, Tab la creatură și steag |
| Aplicația din ZIP, intrări automate | Selecție, efecte, două replici la 155 și 212. Șase comenzi de animație și 19 citiri de stare. Ascunderea personajului 55 la 159 a schimbat 6.449 de pixeli în cadrul Linux | Ascunderea indicatorului de aliniere a schimbat 2.946 de pixeli în cadrul Linux, iar a steagurilor 2.740 și 2.617 |
| Transfer Linux ↔ Win64 prin Wine | Aceeași salvare dă aceeași continuare până la 252. Reluarea vocii de la mijloc are probă separată pe Linux | Se refac fazele cadrelor, cele două localități solicitate, alinierea −0,7 și scara 1 |
| Limita în motor | După a doua replică, script 185, PC 45415, SYS349, modul 8. Fără selecție, 34.459 de instrucțiuni și 891 de citiri la 252 | La 16, script 313, PC 108468, 5.434 de instrucțiuni pentru fiecare dintre trei serii de faze de afișare. Fără cele două extrageri furnizate se oprește la 8 |
| Jurnale | Cel vechi cu cameră se redeschide la 212, cel manual la 159. Dialogul creează un slot separat. Au trecut și controalele de trecere de la 028 și 029 | Cu ceas, recuperare din 028 de la 15, păstrarea stării după salvare la 16 |
| Windows nativ interactiv | Neconfirmat | Neconfirmat |

## Dialog și salvare

Controlul independent 542 a încheiat 1.123 de instrucțiuni. Cele cinci interogări ale stării replicii au primit răspuns inactiv pe ieșirea silențioasă. A doua cerere și revenirea din pauză corespund pașilor 286 și 326 în control. Jocul original cu voce activă rămâne de măsurat.

La import s-au verificat băncile locale. Cele două mostre au 109.234 și 83.058 de cadre mono PCM16 la 22.050 Hz. În client, mixerul Dummy a produs semnal pentru fiecare. Când testul a menținut prima voce activă încă trei actualizări, a doua a început la 215 și limita s-a mutat la 255. Am reluat și poziția 19.000 după repornirea procesului C++. Alterarea poziției cu refacerea sumei exterioare a dus la refuzul jurnalului fără înlocuirea sesiunii deschise.

În prima probă prin lansator, dispozitivul ALSA null a consumat audio înaintea salvării. Am respins proba. La repetare am verificat că Godot folosește driverul Dummy pe ecranul izolat. La pasul 179 am salvat poziția 53.377. La următorul pas după reîncărcare poziția era 55.552. A doua replică a ajuns la poziția 82.049 înainte de a se încheia. Vocea se reia la precizia ultimei actualizări a simulării. Audiția la difuzoare, sincronizarea completă, animațiile și aspectul original rămân neconfirmate.

~~~sh
timeout 65s python3 -IB tools/check_voice_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$CAMERA_WORLD" "$DIALOGUE_WORLD"
timeout 16s python3 -IB tools/bw_speech_probe.py "$KIT/Linux/chl-engine" "$KIT/Linux/live" "$OBSERVED"
~~~

## Profiluri și terenuri

În fiecare ediție am trecut prin terenul inițial, cel editat și ambele reluări prin `sdk.play_client.main` cu un proces C++ în locul randării. S-au păstrat patru sloturi, opt generații și cele 24 de fișiere din directorul sursă. Înălțimea a trecut de la 20,69 la 28,81 în BW și de la 68,38 la 76,38 în CI. Ambele variante editate au fost verificate și în Godot. În 031, pentru un jucător nou verifică numele complet din casetă înainte de lansare. Un prefix scurt poate fi completat automat cu numele unui jucător existent. Un nume care începe cu cratimă este refuzat la pornire.

## Măsurători și pachete

În prima probă Linux, intervalul inițial a fost 2,743 s în BW și 1,444 s în CI. În cele 47 de intervale BW de început, mediana a fost 16,711 ms și maximul 27,895 ms. Este o probă scurtă, cu intrări automate.

| Kit x64 | SHA-256 |
| --- | --- |
| Linux | `191daff8c652559b8f14fa8f0220898bd3ef96dee46c83de55c72b07596826c4` |
| Windows | `f5929f04720bf5a63fad0cc580a6b2cb81a71d3aec74b260f138bfa3fc06a3b1` |

Au trecut 469 și 25 de teste, 12 amprente de arhive și 24 de comparații de timp. Probele adiacente au acoperit recuperarea, centrul, vizualizatorul, ambele terenuri și actualizarea sesiunii SDK. G1 rămâne blocată de cele 13 căi lipsă în fiecare mediu istoric. Nu există un numitor local validat pentru reconstrucția integrală sau o măsurare a echivalenței de ansamblu. Campaniile, creatura și modificarea regulilor comunității sunt incomplete.
