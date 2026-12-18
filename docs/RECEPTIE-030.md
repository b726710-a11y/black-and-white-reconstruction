# Verificarea versiunii 030 · 18 decembrie 2026

**Versiune intermediară privată.** Am compilat C++20 și Godot 4.8 din clona curată `66c123825af4d2c315add0a44565d97888b134a6`. Am verificat legarea modulelor de sesiune, citire și scripturi pentru ambele platforme, apoi cele 66 de fișiere ale fiecărui kit înaintea arhivării și după extragere în directoare noi. Datele originale se importă separat.

[Comenzi, import și salvări](SESIUNE-NATIVA.md) · [Versiunea anterioară](RECEPTIE-029.md)

## Probe și limite

| Probă | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansator Fedora, fereastră izolată | Pauză la 8, V, C, deplasare și gesturi până la 212, F5 și F9 | Profil separat, pauză la 7, avans manual și automat, salvare și reluare la 16, Tab la creatură și steag |
| Aplicația din ZIP, intrări automate | Selecție, efecte, o voce la 155, a patra orientare la 159. Ascunderea personajului 55 la 159 schimbă 6.449 de pixeli în cadrul Linux. Gestul este activ la 174 și încheiat la 212 | Ascunderea indicatorului de aliniere a schimbat 2.946 de pixeli în cadrul Linux, iar a steagurilor 2.740 și 2.617 |
| Transfer Linux ↔ Win64 prin Wine | Aceeași salvare dă aceeași continuare până la 212. Momente diferite ale cadrelor pot produce poziții diferite | Se refac fazele cadrelor, cele două localități solicitate, alinierea −0,7 și scara 1 |
| Limita în motor | La 212, script 185, PC 45383, SYS458. 29.190 de instrucțiuni fără selecție și 29.199 cu o selecție, 745 și 742 de citiri, zero și o ștergere a selecției | La 16, script 313, PC 108468, 5.434 de instrucțiuni pentru fiecare dintre trei serii de faze de afișare. Fără cele două extrageri furnizate se oprește la 8 |
| Jurnale | Salvarea 029 de la 173 continuă. Oprirea de la 174 e refuzată. Revenirea la generația anterioară păstrează fișierele până la salvarea explicită. Lumea manuală din 028 păstrează oprirea la 159 | Lumea 029 este păstrată. Pentru vechea oprire de la 16 din 028, proba a recuperat pasul 15 și a verificat noua stare după salvare |
| Windows nativ interactiv | Neconfirmat | Neconfirmat |

Comanda extrasă din fișierul desktop a rulat pe un ecran virtual, cu director personal temporar. Testul sunetului a capturat ieșirea mixerului Dummy. Audiția la difuzoare, sincronizarea completă și fidelitatea vizuală rămân neconfirmate. Gestul trunchiului și brațelor este o mișcare proprie. Animațiile și modelele originale rămân deschise.

## Așteptări și animații

În BW, un copil care revine din propria așteptare este admis numai dacă părintele lui așteaptă același emitent. Cazul sintetic a trecut de a 19-a revenire la actualizarea 117 și s-a încheiat normal la 124. Cazul cu 33 de intervale s-a reluat din 1.209 și s-a încheiat la 1.281. În diagnosticul strict se păstrează limita de 32. Limita totală de 4.096 a jurnalului interactiv nu a fost epuizată în test.

Am comparat 401 rezultate ale întrebării despre încheierea animației. Pentru două personaje staționare, o repetare a durat 53 de actualizări și două au durat 106. În controalele 539 și 540 am exclus din execuția portabilă citirile celui de-al treilea personaj, care schimbă animația. Au rămas 136 și 246 de rezultate comparabile. În 541, același program integral a dat 529 de instrucțiuni și 19 citiri. Estimarea inițială de 511 omitea câte o instrucțiune la fiecare dintre cele 18 reveniri. Predicția de timp a fost corectă. Ultimul răspuns negativ este cel de la 211, iar primul pozitiv la 212.

În scena BW, efectul din 188 și a patra cerere de animație din 194 preced interogarea vocii. Răspunsul la SYS458 necesită starea audio. Pentru CI, valoarea forței din urmă se poate explica retrospectiv prin mai multe avansuri ale generatorului. Proba nu identifică independent numărul de avansuri din constructor. Nu am introdus această valoare în motor.

## Moduri și revenire

În ambele ediții am rulat prin `sdk.play_client.main` succesiunea teren inițial, teren modificat, teren inițial, teren modificat. Verificarea a folosit un jucător temporar, patru sloturi și opt generații păstrate identic, inclusiv continuarea după reluare. În BW, la pasul 9 înălțimea obiectului 9 trece de la 20,69 la 28,81 și revine. În CI, la pasul 8 obiectul 1 trece de la 68,38 la 76,38 și revine. Inventarul celor 23 de fișiere sursă include subdirectoarele cu audio. Comanda a fost predată binarului C++ din kit în această probă. Ferestrele și pozițiile finale ale ambelor variante au fost testate separat în Godot.

~~~sh
timeout 55s python3 -IB tools/check_play_mod_entry.py "$KIT" "$REFERENCE" "$WORLD" "$BW_MOD" "$CI_MOD"
timeout 55s python3 -IB tools/check_writer_upgrade.py "$OLD/Linux/live" "$KIT/Linux/live" "$WORLD"
~~~

## Măsurători și pachete

La prima probă Linux, intervalul inițial raportat a fost 2,275 s pentru BW și 1,506 s pentru CI. În rularea automată BW au fost 47 de intervale între cadre cu mediana 16,64 ms și maximul 27,83 ms. În CI au fost 42 de intervale cu mediana 16,62 ms și maximul 17,91 ms. Eșantioanele sunt scurte. Stabilitatea în sesiuni lungi rămâne de măsurat.

| Kit x64 | SHA-256 |
| --- | --- |
| Linux | `60b36ef93435bb86aa318ceb3b7664fdb32f0b8e11a5cd55759d17401a5cf18e` |
| Windows | `8d9961b2d607390a9c7159492228860ea3a76644aec71fa705d539295856cfd7` |

Au trecut 464 și 25 de teste, 12 amprente de arhive și 24 de comparații de timp. Probele adiacente au acoperit recuperarea, centrul, vizualizatorul, ambele terenuri modificate și actualizarea urmată de revenirea SDK 029 → 030 → 029.

G1 rămâne blocată prin lipsa celor 13 căi de dependențe istorice pentru fiecare mediu. Numitorul local pentru reconstrucția integrală rămâne necunoscut. Registrul urmărește 44 de poziții de subsisteme. Nicio proporție de potrivire binară ori echivalență integrală nu a fost stabilită. Tutorialele și campaniile, mâna completă, AI și învățarea, salvările de lume complete, toate categoriile de modding, verificarea Windows nativă și evaluarea umană sunt deschise.
