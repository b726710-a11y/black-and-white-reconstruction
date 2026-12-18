# Verificarea versiunii 028 · 18 decembrie 2026

**Versiune intermediară privată.** Ambele pachete sunt generate din clona curată `9d3b833d1f97ec587191989afafd95e3226128be`, cu C++20 și Godot 4.8. Verificarea hărților de legare a confirmat folosirea modulelor compilate pentru sesiune, citire și scripturi. Am verificat cele 64 de fișiere ale fiecărui kit înainte de arhivare și după extragere. Datele de joc se importă separat.

## Utilizare

Deschide **Black & White + Creature Isle · Nativ** și apasă **Pornește sesiunea**. La prima pauză din BW, apasă **V** de trei ori și **Spațiu**. Camera urmărește săteanul 55 până la întâlnire. **R** revine la hartă. În CI, continuă după apariția florilor și folosește **Tab** pentru a ajunge la cele două steaguri. **F5** salvează și **F9** reia. [Ghidul sesiunii](SESIUNE-NATIVA.md) include importul, profilurile, editorul și revenirea.

## Probe și limite

| Probă | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansatorul Fedora, comandă reală într-o sesiune grafică izolată | Pauză la pasul 8, V, urmărire până la 159, salvare și reîncărcare | Profil separat, pauză la 7, avans manual și automat, salvare la 16, reîncărcare și Tab la steag |
| Aplicația din ZIP, intrări automate | Selecție, efecte, o voce la 155 și trei săteni. Orientarea lui 55 spre 54 verificată din poziții. 4.951 de pixeli diferiți la ascunderea figurii în fereastra Linux | Trei flori, două repere de creaturi, două steaguri. Ascunderea acestora a modificat 2.740 și 2.617 pixeli în cadrele Linux |
| Transfer Linux ↔ Win64 prin Wine | Starea, selecția și continuarea până la întâlnire coincid în ambele sensuri | Starea, timpul cadrelor și continuarea până la ambele steaguri coincid în ambele sensuri |
| Motorul din kit | La 159, script 185, PC 45354. 22.072 de instrucțiuni fără selecție și 22.081 cu selecție | La 16, script 313, PC 108451. 5.417 instrucțiuni pe fiecare din trei serii de faze de afișare. Deschiderea fără extrageri furnizate se oprește la 8 |
| Jurnale din 027 | Reluare până la pasul 158, refuz controlat la vechea oprire 159 | Reluare până la pasul 15, refuz controlat la vechea oprire 16 |
| Mod importat din editor | Altitudinea primei ținte trece de la 20,69 la 28,81 | Altitudinea primei ținte trece de la 68,38 la 76,38 |
| Windows nativ interactiv | Neconfirmat | Neconfirmat |

În ambele cazuri de divergență, alegerea generației precedente a refăcut exact noua stare. Fișierele au rămas neschimbate înaintea salvării explicite. Redeschiderea după salvare a trecut într-un proces separat. Fără o generație anterioară compatibilă, păstrează kitul 027 pentru jurnalul vechi.

În BW, scriptul cere la întâlnire trei orientări și trei animații. Mersul vizibil este o reprezentare provizorie a traseului. Redarea animațiilor originale și modificarea țintei în timpul zborului camerei rămân deschise. Dispozitivul audio de test a primit semnal. Audiția la difuzoare rămâne neverificată.

În CI, patru programe de control proprii executate în laborator au verificat crearea, găsirea și eliberarea localităților, transferul parametrilor și cedarea inițială a celor două sarcini. Aceste măsurători sunt separate de cele 2.896 de operații comparate pe prefixul condiționat din deschiderea reală. Steagurile arată cererile active. Populația și clădirile, continuarea sarcinilor și citirea alinierii creaturii rămân deschise. Cele două extrageri inițiale sunt furnizate din laborator.

## Durate observate

Pe Fedora, în fereastra izolată de 1.276 × 750, prima deschidere BW a dat 29 de intervale între cadre pe parcursul rulării automate. Mediana a fost 16,68 ms și maximul 850,73 ms. La următoarea rulare Linux, din 40 de intervale mediana a fost 16,68 ms și maximul 31,30 ms. Cauza întârzierii inițiale rămâne de izolat. În CI, prima deschidere a dat 34 de intervale, cu mediana 16,69 ms și maximul 17,28 ms. Eșantioanele sunt scurte.

Pe aceeași pereche inițială, costul median al unei actualizări sincrone cu pregătirea afișării a fost 0,299 ms pentru BW și 0,182 ms pentru CI. Cererea de salvare a durat 2,525 și 2,155 ms. Vârful raportat de grupul de procese pentru verificarea încrucișată a fost 947,6 MiB. Contorul de memorie statică Godot a returnat zero și nu a fost folosit. Stabilitatea în sesiuni lungi, memoria GPU și performanța în restul campaniilor rămân nemăsurate.

## Pachete și regresie

| Kit x64 | SHA-256 |
| --- | --- |
| Linux | `7e421d9db09489a96adbb3fcfc0c65d2fffbc5dfe269230ecf71823f362108e0` |
| Windows | `c13d51184d7820fd0795a9ad909ce28216a497e034bb3f074ed59f490f1ee5b6` |

Au trecut 451 și 25 de teste, 12 amprente de arhive și 24 de comparații de timp. Probele adiacente au acoperit recuperarea, centrul, vizualizatorul, ambele terenuri modificate și actualizarea urmată de revenirea SDK 027 → 028 → 027.

G1 rămâne blocată prin lipsa celor 13 căi de dependențe istorice pentru fiecare mediu. Numitorul local pentru reconstrucția integrală rămâne necunoscut. Registrul urmărește 44 de poziții de subsisteme. Nicio proporție de potrivire binară ori echivalență integrală nu a fost stabilită. Tutorialele și campaniile, mâna completă, AI și învățarea, salvările de lume complete, toate categoriile de modding, verificarea Windows nativă și evaluarea umană sunt deschise.
