# Verificarea versiunii 029 · 18 decembrie 2026

**Versiune intermediară privată.** Sursa compilată este `5b164c059bd3f5064417fdf14e6c06f7db743e88`. Am folosit o clonă curată, C++20 și Godot 4.8. Am verificat legarea modulelor de sesiune, citire și scripturi pentru ambele platforme, apoi cele 64 de fișiere ale fiecărui kit înaintea arhivării și după extragere în directoare noi. Datele originale se importă separat.

## Utilizare

Deschide **Black & White + Creature Isle · Nativ** și apasă **Pornește sesiunea**. La prima pauză din BW apasă **C**, apoi **Spațiu**. Camera urmărește întâlnirea. Cu **V** urmărești pe rând cei trei săteni. **R** revine la hartă. În CI, continuă după apariția florilor și apasă **Tab** pentru a ajunge la creatura numită și la cele două steaguri. **F5** salvează și **F9** reia. [Ghidul sesiunii](SESIUNE-NATIVA.md) explică importul, profilurile, editorul și revenirea.

## Probe și limite

| Probă | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansator Fedora, comandă din fișierul desktop într-o sesiune izolată | Pauză la 8, V, C, deplasare până la 174, salvare și reîncărcare | Profil separat, pauză la 7, avans manual și automat, salvare și reluare la 16, Tab la creatură și steag |
| Aplicația din ZIP, intrări automate | Selecție, efecte, o voce la 155, a patra orientare la 159. Săteanul 55 se întoarce spre 53. Ascunderea figurii a schimbat 6.449 de pixeli în cadrul Linux | Ascunderea indicatorului de aliniere a schimbat 2.946 de pixeli în cadrul Linux, iar a steagurilor 2.740 și 2.617 |
| Transfer Linux ↔ Win64 prin Wine | Aceeași salvare dă aceeași continuare până la 174. Momente diferite ale cadrelor pot produce poziții diferite | Se refac fazele cadrelor, cele două localități solicitate, alinierea −0,7 și scara 1 |
| Limita în motor | La 174, sarcina 20, script 216, PC 53291, salt la 53031. 24.167 de instrucțiuni fără selecție și 24.176 cu o selecție | La 16, script 313, PC 108468, 5.434 de instrucțiuni pentru fiecare dintre trei serii de faze de afișare. Fără cele două extrageri furnizate se oprește la 8 |
| Jurnale din 028 | Lumea manuală se reia identic la 159. Jurnalele de cameră separate reiau fazele 0 și 96.321 microsecunde, apoi oprirea la 174 | Reluare până la 15, refuz al terminalului divergent de la 16, revenire la generația precedentă și salvare explicită |
| Mod importat din editor | Altitudinea primei ținte trece de la 20,69 la 28,81 | Altitudinea primei ținte trece de la 68,38 la 76,38 |
| Windows nativ interactiv | Neconfirmat | Neconfirmat |

Lansatorul a folosit ferestre reale pe un ecran virtual și un director personal temporar. Testul automat al sunetului a capturat ieșirea mixerului Dummy. Audiția la difuzoare, sincronizarea completă și fidelitatea vizuală rămân neconfirmate. Sătenii, indicatoarele și cerul sunt reprezentări provizorii.

## Comparații cu înregistrări închise

În BW, controalele 533 și 534 au schimbat ținta camerei înainte de capătul zborului anterior. Am folosit X pentru inferența timpului. Cele 230 de comparații independente au rămas în toleranța 0,0005. Erorile maxime pe cele două serii au fost 0,000244140625 și 0,00006103515625. Controlul 538 a dat 807 instrucțiuni. După compararea pozitivă, așteptarea de 3,5 s a consumat 35 de actualizări. După patru cedări anterioare, a consumat 31. Trezirea la pasul 194 aparține controlului. Scena 510 se oprește mai devreme.

În CI, controalele 530–532 au dat 75, 78 și 78 de operații comparate, cu aliniere 0, −0,7 și +0,25. În 535–537, numai primele 71 din 90, 74 din 93 și 74 din 96 de operații sunt confirmate pe programele integrale. Scara citită din script în ultimele două controale este 1 și copiile închise păstrează 0,25. Extragerea inițială a forței rămâne neconfirmată. Prefixul condiționat din intrarea 452 cu timp de laborator a atins 2.908 operații, dintre care 46 din 272 în actualizarea 16.

## Măsurători scurte

Pregătirea grafică se face la încărcare. La prima probă Linux, intervalul inițial raportat a fost 3,033 s pentru BW și 1,646 s pentru CI. În rularea automată BW au fost 47 de intervale între cadre, cu mediana 16,54 ms și maximul 33,21 ms. Maximul anterior de 850,73 ms din 028 nu a reapărut în cele două probe Linux. În CI au fost 41 de intervale, cu mediana 16,68 ms și maximul 18,09 ms. Actualizarea sincronă mediană a durat 0,498 și 0,304 ms. Eșantioanele scurte și cacheurile diferite limitează comparația. Stabilitatea în sesiuni lungi rămâne de măsurat.

## Pachete și regresie

| Kit x64 | SHA-256 |
| --- | --- |
| Linux | `1c1a8c6da26d6c49361de5185e742163a657cde4e3e4fa66218467aaf30e6a5f` |
| Windows | `5b8c5cfefb95bd22334da69d9c84b56b376c53916108eb0921c4c43e327933bc` |

Au trecut 459 și 25 de teste, 12 amprente de arhive și 24 de comparații de timp. Probele adiacente au acoperit recuperarea, centrul, vizualizatorul, ambele terenuri modificate și actualizarea urmată de revenirea SDK 028 → 029 → 028. Verificatorul separat `tools/check_play_mod.py` din 029 funcționează cu intrările de test fără audio. Pe o lume care include directorul audio încearcă să citească acel director ca fișier. Importul jocului și proba grafică a terenurilor cu sunet au rulat separat.

G1 rămâne blocată prin lipsa celor 13 căi de dependențe istorice pentru fiecare mediu. Numitorul local pentru reconstrucția integrală rămâne necunoscut. Registrul urmărește 44 de poziții de subsisteme. Nicio proporție de potrivire binară ori echivalență integrală nu a fost stabilită. Tutorialele și campaniile, mâna completă, AI și învățarea, salvările de lume complete, toate categoriile de modding, verificarea Windows nativă și evaluarea umană sunt deschise.
