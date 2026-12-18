# Verificarea versiunii 032 · 18 decembrie 2026

**Versiune intermediară privată.** Am compilat C++20 și Godot 4.8 în clona curată `2a956249b68a8baaa8e4f4eb84010efe42aabc50`. Am verificat legarea modulelor de sesiune, citire și scripturi pentru ambele platforme, apoi cele 68 de fișiere ale fiecărui kit înaintea arhivării și după extragere în directoare noi. Datele originale se importă separat.

[Comenzi, import și salvări](SESIUNE-NATIVA.md) · [Versiunea anterioară](RECEPTIE-031.md)

## Probe și limite

| Probă | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansator Fedora, fereastră izolată | Pauză la 8, V, C, deplasare și gesturi. F5 în timpul primei replici, F9 și continuare până la 267. Redeschidere și ieșire | Profil «An» în prezența profilului «Ana». Pauză la 7, avans manual și automat, salvare și reluare la 16, Tab la creatură și steag |
| Aplicația din ZIP, intrări automate | Selecție, efecte, două replici la 155 și 212. Șapte comenzi de animație și 35 de citiri de stare. Ascunderea personajului 55 la 159 a schimbat 6.449 de pixeli în cadrul Linux | Ascunderea indicatorului de aliniere a schimbat 2.946 de pixeli în cadrul Linux, iar a steagurilor 2.740 și 2.617 |
| Transfer Linux ↔ Win64 prin Wine | Aceeași salvare dă aceeași continuare până la 267. Reluarea vocii de la mijloc are probă separată pe Linux | Se refac fazele cadrelor, cele două localități solicitate, alinierea −0,7, scara 1 și forța 1 |
| Limita în motor | La 267, script 185, PC 45438, SYS22, schimbarea vitezei după încheierea deplasării. Fără selecție, 36.570 de instrucțiuni și 946 de citiri. Cu o selecție, 36.579 de instrucțiuni și 943 de citiri | La 16, script 313, PC 108477, SYS68. Cu profilul măsurat, 5.443 de instrucțiuni pentru fiecare dintre trei serii de faze de afișare. Fără ceasul constructorului se oprește la PC 108468, iar fără cele două extrageri furnizate se oprește la 8 |
| Windows nativ interactiv | Neconfirmat | Neconfirmat |

## Salvarea și gestul vorbitorului

În sesiunea BW de pe lansator, F5 a păstrat la pasul 180 poziția 55.424 din prima replică. După F9, următoarea actualizare a ajuns la poziția 57.599. A doua replică a ajuns la poziția 82.049 înainte de a se încheia. În proba separată cu trei actualizări suplimentare de redare, a doua voce începe la 215 și ultima comandă se mută la 270. Am folosit mixerul Dummy. Audiția la difuzoare, sincronizarea completă, animațiile și aspectul original rămân neconfirmate.

La încărcarea ultimului punct al versiunii 031, motorul recalculează starea exact înaintea cererii de schimbare a modului și verifică jurnalul complet. Niciun fișier nu se schimbă până la F5. După salvare, programul din 031 poate folosi generația precedentă. Am verificat cele două variante cu și fără selecție, refuzul a șase jurnale modificate și reluarea în ambele programe. Au trecut și probele mai vechi de compatibilitate pentru 028–030.

În controlul 543 am comparat patru schimbări de mod și câte o citire a scării după fiecare. Controlul 547 a dat 123 de citiri ale stării gestului. Prima pozitivă a apărut la 111, cu 15 actualizări după cerere. Am prezis astfel pasul 267 pentru controlul 548, care folosește o așteptare din script. Toate cele 16 citiri din acel control au coincis. Cei trei martori s-au încheiat cu 151, 892 și 658 de instrucțiuni. În joc am redat o înclinare provizorie a trunchiului.

~~~sh
timeout 65s python3 -IB tools/check_detail_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$WORLD"
timeout 23s python3 -IB tools/bw_played_probe.py --speaker "$KIT/Linux/chl-engine" "$KIT/Linux/live" "$OBSERVED"
~~~

## Forța creaturii

Am folosit programe proprii cu activitate selectată din secvența măsurată. Controlul 544 a confirmat șase extrageri anticipate în locul creării. Pentru acel traseu, între ultima extragere de deschidere și starea dinainte de creare există un singur interval de 1.508 avansuri în bugetul de 4.096. Controalele 545 și 546 au confirmat separat calculul forței și schimbarea valorii la introducerea unei extrageri înaintea creării.

Motorul verifică ordinea activității și folosește o calibrare privată separată pentru a calcula proprietatea inițială. Scriptul o setează ulterior la 1. Numai creatura denumită de scenariu primește această valoare. Pentru calculul cu intervale simulate de 100 ms au coincis 2.914 operații de stivă din referință, inclusiv 52 din 272 în actualizarea 16. Starea de la pornire și toate avansurile interne din jocul integral rămân necunoscute. Cu o calibrare omisă sau cu ambele stări decalate coerent, motorul păstrează refuzul anterior. O intrare invalidă nu schimbă sesiunea deschisă.

## Profiluri și terenuri

În fiecare ediție am trecut prin terenul inițial, cel editat și ambele reluări prin `sdk.play_client.main` cu un proces C++ în locul randării. S-au păstrat patru sloturi, opt generații și cele 25 de fișiere din directorul sursă. Înălțimea a trecut de la 20,69 la 28,81 în BW și de la 68,38 la 76,38 în CI. Ambele variante editate au fost verificate și în Godot.

În captura de la pasul 267, meniul de sus acoperă parțial capetele celor doi săteni apropiați. În CI creatura este încă un reper, cu alinierea, scara și forța vizibile în bara de jos.

Am verificat în Qt prefixul «An», cratima inițială, diacriticele și indexul profilului după revenire. Lista de sugestii intermediară consuma primul clic pe pornire într-o fereastră X11. Cu selecția din lista obișnuită, un singur clic lansează jocul. Editorul avertizează la schimbarea sursei de pe disc. Am verificat revenirea la editor, exportul separat și păstrarea autorului, licenței și punctelor.

## Măsurători și pachete

În prima probă Linux, intervalul inițial a fost 2,429 s în BW și 1,476 s în CI. În cele 47 de intervale BW de început, mediana a fost 16,641 ms și maximul 28,480 ms. Este o probă scurtă, cu intrări automate.

| Kit x64 | SHA-256 |
| --- | --- |
| Linux | `36e20b50d48649ee2831728d95d8667e11244b4908adb94878c558d7acf7dd25` |
| Windows | `8b6ac7ad50c81ee4006e4599555445d4be10b73df7dcdcc2ca5a1d3b7fbd6b14` |

Au trecut 477 și 25 de teste, 12 amprente de arhive și 24 de comparații de timp. Probele adiacente au acoperit recuperarea, centrul, vizualizatorul, ambele terenuri și actualizarea sesiunii SDK. G1 rămâne blocată de cele 13 căi lipsă în fiecare mediu istoric. Nu există un numitor local validat pentru reconstrucția integrală sau o măsurare a echivalenței de ansamblu. Campaniile, creatura și modificarea regulilor comunității sunt incomplete.
