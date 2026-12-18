# Motorul de scripturi CHL pe x64

## Argumentul obiect și apelurile simultane

`timeout 40s python3 -IB tools/check_handoff.py ./build/chl-engine` verifică un transfer de localitate către o sarcină asincronă, două apeluri sincrone care se suprapun și identificarea clădirilor după două suspendări. [Contractul în engleză](NATIVE-LEVEL.md) precizează limitele. Când rădăcina așteaptă separat, `root_waiting_for` indică sarcina de care depinde. Operația necunoscută lasă stiva intactă, iar comanda de diagnostic se încheie cu codul 3.

## Citirea unei sarcini dintr-o salvare

`probe-wake` poate calcula separat câte actualizări mai sunt până se termină așteptarea unei singure sarcini. [Proba cu repornire completă](NATIVE-LEVEL.md) compară predicția cu semnalul primit după reîncărcare. Nu schimbă salvarea sau ceasul lumii.

După `inspect-save`, comanda `probe-task PROFIL ID_SARCINĂ Script_N.sav` folosește programul de la intrarea standard. Lucrează numai pe copii. Datele rămân private, inclusiv valorile stivei din rezultat. [Proba în lot](NATIVE-LEVEL.md) verifică trecerea de la poziția salvată și refuzul de a relansa o sarcină suspendată. Fiecare încercare folosește un proces nou. Nu se scrie în salvare și nu se execută simultan celelalte sarcini.

## Pornirea cu declarațiile nivelului

`probe-level PROFIL INTRARE NIVEL.txt --session=0000,dialogue` primește programul CHL la intrarea standard. [Contractul, probele și bugetele](NATIVE-LEVEL.md) descriu clasele de obiecte, coordonatele, starea de dialog și rezervarea camerei. Cele patru cifre sunt răspunsuri explicite despre profil. În laborator, ambele profiluri noi au dat 0000. Fără opțiune, interpretul cere o politică de sesiune când ajunge la aceste întrebări.

Cu declarațiile locale și acele răspunsuri, 1.20 a executat 213 instrucțiuni până la SYS 341, iar ci a executat 61 până la SYS 1. Rezultatele se referă la traseul de pornire. Pentru o comparație independentă a cititorului folosește `python3 -IB tools/check_level.py "$ENGINE"`.

## Serviciile de pornire din kitul 0195644

`chl-engine probe-entry PROFIL auto|ID` folosește aceeași convenție de intrare și ieșire ca `begin` și o tabelă nouă de obiecte la fiecare proces. Cele două ediții au identificatori de apel diferiți. Codul acceptă numai crearea reperelor cu tipul 1 și subtipul 0, citirea proprietății X și, în extensie, cererea 139 cu valoarea pozitivă zero. Ultima cerere alocă o identitate. Trecerea timpului și expirarea rămân nesusținute. Limita de 4.096 înregistrări și 4.096 răspunsuri limitează memoria. Coordonatele orizontale sunt restrânse la intervalul de test 0–4.096. Poziția verticală rămâne o cerere, fără corecția în funcție de teren.

Pentru intrările furnizate, testul automat 1.20 a ajuns la END în 17 pași, cu un reper. Intrarea externă a ajuns la apelul 254 după 54 de pași. Pentru ci nu există intrare automată. Intrarea externă a executat 22 de pași și a cerut serviciul 48. Ambele încercări externe au ieșit cu codul 3. Niciuna nu pornește lumea. `begin` păstrează refuzul tuturor apelurilor SYS.

Am refuzat citirea ambiguă CHL 8 a unui identificator cu operand de tip 2 după ce, într-un experiment, gazda a întors zero. Pentru citire folosim tipul 7 și un indice întreg reprezentat ca binary32. [Verificarea prin gazda originală](OBSERVATIONS.md) compară identitățile păstrate la ieșire, interogările și comenzile pe date proprii.

Contorul `steps` păstrează traseul principal. `handler_steps` include instrucțiunile executate la reluare până la ITEREXCEPT inclusiv. `instructions` adună cele două valori, iar `yields` numără cedările explicite. Ambele trasee consumă același buget. Controlul cu trei reluări introduce o interogare observabilă la fiecare revenire. Intrarea locală acceptă un singur bloc de tratare la începutul fiecărui cadru și o stivă goală la cedare și revenire. Un apel, salt sau bloc imbricat în tratare oprește proba la poziția respectivă.

## Reconstrucția stării de script

`load_script_state` din [interfața C++](../engine/script_state.hpp) cere programul de referință, copia stării și versiunea 7 sau 8. Păstrează biții variabilelor globale și locale, contoarele stivelor, ordinea sarcinilor, indicatoarele de instrucțiune, dependențele, temporizatoarele, fanioanele, destinațiile de tratare a erorilor și contoarele finale. Pentru CHL 8 prefixul programului se termină înainte de tabelul inițializatorilor. Starea este refăcută din prefixul verificat al programului și câmpurile decodate. Octeții trebuie să coincidă înainte ca funcția să returneze date.

Pentru verificarea în două procese folosește un director privat de lucru, un program și o copie din aceeași ediție. Păstrează destinația în afara profilului.

~~~sh
set -eC
out=$(mktemp -d)
timeout 10s "$ENGINE" rebuild-save "$PROFILE" "$COPY" < "$PROGRAM" > "$out/rebuilt.sav"
cmp "$COPY" "$out/rebuilt.sav"
timeout 10s "$ENGINE" inspect-save "$PROFILE" "$out/rebuilt.sav" < "$PROGRAM"
~~~

Am verificat sloturile 19, 20 și încă o salvare la ieșire din fiecare profil de laborator, toate identice. Fiecare proces de reconstrucție pe Fedora a durat 0,03–0,05 s și a atins 23.576–25.484 KiB RSS. Sunt șase măsurători locale, câte una pe fișier. Cititorul păstrează limitele de 16 MiB pe intrare, 4.096 sarcini și 1.024 destinații pe sarcină. Bugetul cumulat de 250.000 de variabile locale limitează alocările în memorie și corespunde bugetului de declarații al programului. În aceste fișiere am observat între 144 și 272 de variabile locale. Nu deducem o limită a formatului din buget.

`inspect-save` raportează `state_roundtrip` și frecvențele codurilor de operație de la cursoarele salvate. Un cursor nu stabilește singur momentul execuției următoare. Stivele nevidate sunt refuzate. Valorile de obiect rămân opace. Această operație nu restaurează relațiile dintre obiectele din fișierul lumii și starea scriptului.

## Pornirea unei intrări fără serviciile lumii

Comanda `chl-engine begin PROFIL auto` primește programul CHL prin stdin. Poți înlocui `auto` cu un ID de script observat independent, din câmpul privat `entry_script` produs de [verificatorul pornirii](OBSERVATIONS.md). Fără o singură intrare automată, alegerea `auto` este refuzată. Numerele nu sunt portabile între programe. Corelează întâi amprenta programului.

Intrarea rulează în C++ până la încheiere, la prima instrucțiune nesusținută sau la limita de siguranță. Valorile de pe stivă sunt perechi de tip și cuvânt de 32 de biți. Un operand de tip coordonată păstrează biții unei singure componente. Pentru CHL 8, numele și numărul inițializatorilor trebuie să corespundă. Pentru CHL 7 valorile inițiale sunt zero în acest experiment. Sunt permise intrări fără argumente, apeluri sincrone fără argumente și doar traseul obișnuit din blocul de tratare a excepțiilor. Se aplică limite de 32 de cadre, 128 de operanzi pe cadru și 100.000 de instrucțiuni. Funcția nu modelează durata apelurilor.

| Ieșire | Observație |
|---|---|
| 0 | Intrarea a ajuns la END cu stivă goală. Nu dovedește terminarea lumii sau campaniei. |
| 2 | Parametru, program, stare sau buget invalid. |
| 3 | Execuție incompletă. JSON cu `completed=false`, motivul, scriptul, poziția, linia și operanzii din punctul de oprire. Instrucțiunea blocată rămâne neexecutată. |

Pe referințele private, pornirea automată 1.20 și intrarea externă observată au executat fiecare câte 12 instrucțiuni. Una a intrat într-un apel sincron. Ambele au ajuns la cererea de creare a unui obiect. Intrarea externă din extensie a executat șase instrucțiuni până la cererea unui temporizator. Extensia a refuzat corect pornirea automată. Aceste opriri sunt măsurate local. Nu avem dovada echivalenței stivei din jocul complet. Nu există un substitut automat pentru apelurile nelegate.

## Conversia completă a structurii CHL 7 și 8

`lift` emite reprezentarea textuală [CHLIR 1](CHLIR.md). `assemble` reconstruiește fișierul numai din acest text. Sunt păstrate numele ca octeți, modul, tipul, valoarea operandului, linia, indicii punctelor de intrare și datele auxiliare. Ambele operații verifică legăturile. Niciuna nu pornește scripturi. Comanda `decompile` rămâne traducătorul în limbaj de nivel înalt pentru subsetul implementat.

Cu variabilele ARCHIVE, REF și WORK din [ghidul referințelor](VERIFICARE-REFERINTE.md), folosește un director privat pentru raport. Păstrează și fișierele .chlir în afara Git și a kiturilor.

~~~sh
timeout 44s python3 -IB tools/chl_static.py "$ARCHIVE" --reference "$REF/report/chl.json" --engine "$WORK/chl-engine" --roundtrip > "$WORK/static.json"
~~~

Pe Fedora, am verificat 35 de câmpuri pentru prima ediție și 37 pentru extensie. După reconstrucție am regăsit toți octeții din ambele intrări, inclusiv instrucțiunile din afara subsetului executabil. Cele 514 și 452 de scripturi nu reprezintă sursele C++ ale executabilelor de joc.

## Coordonata X a unui reper propriu

Comanda `python3 -B -m sdk marker-x --profile ci repere.tsv 7 0` citește coordonata X dintr-un fișier separat. Un rând conține ID-ul pozitiv, un tab și numărul zecimal. În surse adaugă `--reader build/native/chl-engine`. Vezi [exemplul complet](../sdk/README.md#read-stored-marker-coordinates).

Am observat în fiecare ediție Wine un program propriu pe un profil temporar. Gazda a citit mai întâi referința, apoi proprietatea. Rezultatul pentru X are tipul float32 la ambele codificări. Cuvintele coincid exact cu poziția citită pe un reper de control plasat la aceeași coordonată. Un obiect nul a dat zero pozitiv. Un ID nenul absent este refuzat de motorul propriu, deoarece gazda originală nu a fost verificată în acest caz. [Procedura de măsurare](OBSERVATIONS.md#marker-property-experiment) păstrează separat citirea și crearea reperelor. Rezultatul static al `check-uses` și refuzul apelurilor în `run` rămân valabile.

## Tipul codificat și instrucțiunea următoare

Pentru o interogare de proprietate, fiecare catalog de referință descrie două forme de rezultat numeric. Alege ID-ul din catalogul ediției corespunzătoare, apoi compară toate locurile din program într-un director privat.

~~~bash
timeout 15s cmake -S engine -B build/native -DCMAKE_BUILD_TYPE=Release
timeout 38s cmake --build build/native --target check-uses -j2
timeout 10s build/native/check-uses "$PROFILE" "$ID" < "$PROGRAM" > "$WORK/sites.json"
~~~

Cititorul grupează după mod, tip codificat, operația următoare și tipul ei. Modul -1 marchează o valoare din afara celor două moduri urmărite pentru ediție. Un salt sau handler care poate ajunge direct la instrucțiunea următoare dă categoria `join`, chiar dacă se vede un POP. Un POP adiacent și o conversie CAST sunt raportate separat. Orice altă continuare rămâne `undetermined`. Programul integral poate conține mai multe apariții decât subgraful pornirii.

Pentru ambele intrări furnizate, totalul coincide cu inventarul independent. Tipul 0 apare înainte de POP cu tipul 2, iar tipul 2 apare înainte de POP cu tipul 1 sau CAST cu tipul 6. Aceste perechi indică o poziție utilă de comparație. Singure nu stabilesc tipul returnat și efectul asupra stivei. Rezultatul păstrează `return_type_verified=false`. Raportul detaliat rămâne în spațiul privat.

## Gazdă C++ pentru apeluri de test

[Exemplul opțional](NATIVE-HOST.md) folosește două variante ale aceleiași operații proprii. Păstrează cheia profil și ID nativ, apoi selectează varianta exactă de mod și tip. Declarațiile, implementările și valorile stivei se verifică separat. În caz de eroare, stiva rămâne intactă. Proba nu înregistrează funcții de joc în interpretor.

Am verificat cataloagele corespunzătoare amprentelor din referință. Cele două cazuri cu tip diferit corespund interogării unei proprietăți cu rezultat declarat întreg sau real. Tipul efectiv pentru o anumită proprietate, ordinea operațiilor și răspunsul la un obiect invalid cer probe separate. Exemplul propriu nu prescrie rezultatul acestor interogări.

## Dependențe după pornire

`chl-engine dependencies ci entries.tsv < program.chl` folosește același format de intrare ca `classify`. Înlocuiește profilul cu `bw120` pentru CHL 7. Fără listă explicită, numai rădăcinile din autorun pot alimenta graful. Rezultatul păstrează distinct sursele `autorun`, `event`, `init`, `external` și reuniunea lor fără dubluri în `combined`.

Pentru fiecare SYS nelegat, cititorul indică numărul de locuri din scripturile accesibile, o poziție la cea mai mică distanță de o rădăcină și, dacă modul sau tipul diferă, o a doua poziție cu altă codificare. Distanța numără muchii ale instrucțiunii 24. Scripturile aflate pe același nivel sunt departajate prin poziția din program. Marcajul `mixed_encoding` cere verificarea ambelor forme înaintea unei legături. Analiza nu urmărește condițiile din interiorul scripturilor și nu determină ordinea reală, semnătura argumentelor sau efectul nativ. Graful se parcurge iterativ. Fiecare script este vizitat o singură dată pe sursă, inclusiv în cicluri.

[Comparatorul de pornire](OBSERVATIONS.md) aplică această analiză intrării nominale observate. Include lista automată doar în reuniune și păstrează diagnosticele detaliate în raportul privat.

## Pornirea configurată și pornirea observată

Într-o [probă separată de laborator](OBSERVATIONS.md), după încărcare și AutoStart, ambele executabile Windows prin Wine au furnizat explicit un nume către StartScript înainte de primul LookIn. Căutarea a identificat un singur script în fiecare CHL. Perechea sarcină și script din salvarea de ieșire s-a regăsit după repornire. În fiecare ediție, diferența dintre cele două contoare salvate coincide exact cu numărul de actualizări observate după RestoreState. Nu rezultă o frecvență universală a simulării.

Comanda `inspect-save` funcționează numai în citire. Verifică prefixul comun cu programul, numele variabilelor, pozițiile sarcinilor și așteptările. Refuză datele suplimentare, stivele locale nevide și formele neverificate ale stivei globale. Rapoartele detaliate sunt private.

Pentru CHL 8, o stare fără sarcini active poate păstra până la șapte argumente globale de tip 2. Numărul trebuie să fie egal cu totalul depunerilor, fără extrageri. Trei controale cu cereri externe au confirmat aceeași ordine între jurnal și salvare. `pending_global_floats` indică numărul lor. Reconstrucția păstrează biții, iar comenzile de execuție refuză explicit o stivă nevidă. Niciun obiect din fișier nu primește automat identitatea unui obiect nou.

`chl-engine lookup ci NAME` citește un CHL de la intrarea standard și listează doar ID-urile cu nume exact, inclusiv lista goală dacă nu există potriviri. Nu pornește niciun script. [Verificatorul de configurare](../tools/check_bootstrap.py) citește numai din captura XP protejată. Pe Fedora cu laboratorul local configurat se poate rula separat.

```bash
timeout 65s python3 -IB tools/check_bootstrap.py "$ARCHIVE" --engine "$BUILD/chl-engine"
```

Ambele configurații observate provin din instalarea extensiei. Una indică resursele de bază. Am verificat legăturile dintre configurație, hartă, fișierul de inițializare și teren, plus candidatul CHL din directorul de misiuni. Pentru fiecare ediție octeții terenului și ai candidatului CHL corespund intrărilor furnizate. La profilul de bază nu am găsit SET_STARTUP în harta de pornire. Extensia declară o valoare care nu corespunde exact niciunui nume de script. Nu am convertit-o într-un ID. Lista restrânsă de directive căutate nu a identificat un eveniment ori un apel extern în cele două hărți și niveluri. Acest control nu stabilește dacă sau când motorul livrează asemenea apeluri. Nu folosi un număr SYS drept adresa unei funcții fără declarație și semnătură confirmate.

## Ce poți face acum

În KDE, deschide **Atelier CHL**. Selectează un profil. În fila **Motor** apasă **Exemplu cu buclă**, apoi **Ctrl+Enter**. Cu **F5** vezi rezultatul în fila Motor. Exemplul [Reservoir](../examples/authoring/control.txt) încheie patru treceri prin buclă cu `indexValue = 5` și `scoreValue = 17`. Înlocuiește limita 5 cu 6 și recompilează. Rezultatul calculat ar trebui să fie 27.

După compilare, **Decompilează** recuperează expresiile și fluxul de control din octeții CHL. **Editează** aduce textul recuperat în ciornă. **Ctrl+Z** revine la textul precedent. Poți recompila cu **Ctrl+Enter**. Pentru expresiile ASM fără variabile apare pseudocod cu `discard`. Acesta se citește în fila Motor. Editarea rămâne disponibilă în fila ASM.

**Inspectează CHL** verifică doar structura unui fișier extern. Fila Motor permite execuția doar pentru ultimul rezultat compilat în atelier. O modificare în editor anulează rezultatul. O modificare externă a fișierului CHL este detectată prin SHA-256 înainte de pornire. Comenzile de decompilare și execuție din filă rulează separat, cu limita de trei secunde. Scena interactivă are propria fereastră.

## Ce s-a verificat pe 16 decembrie 2026

[Rezultatele celor opt combinații](../evidence/engine.json) provin exclusiv din patru exemple proprii. Executabilul Linux x86_64 și executabilul Windows x64 prin Wine au produs aceiași octeți pentru inspecție, decompilare și execuție. Verificarea pe un sistem Windows nativ rămâne deschisă.

| Exemplu | Instrucțiuni în fișier CHL 7 / 8 | Pași executați CHL 7 / 8 | Rezultat | Recompilarea textului recuperat |
|---|---:|---:|---|---|
| Medie | 16 / 18 | 15 / 17 | points = 25 | identică pe ambele profiluri |
| Buclă și două ramuri | 47 / 53 | 114 / 130 | indexValue = 5, scoreValue = 17 | identică pe ambele profiluri |
| Livada, trei scripturi | 72 / 80 | 39 / 43 la pornire | groves = 4, waterYield = 10 | identică pe ambele profiluri |
| Diferență ASM | 5 / 5 | 5 / 5 | 30,5 | numai pseudocod |

În cele șase cazuri text am comparat **toți octeții**, inclusiv numerele de linie. Este un traseu diferit de reasamblarea din fila ASM, care poate modifica aceste câmpuri. În proba de reluare am oprit procesul după instrucțiunea executată numărul 22, când stiva mai conținea o valoare. În CHL 8 exista și o atribuire în curs către poziția 2. Pentru fiecare profil, cele două platforme au produs aceiași octeți de stare. Toate cele opt reluări în procese noi, inclusiv în ambele sensuri între Linux și Wine, au reprodus rezultatul și numărul total de pași ale rulării continue.

**Apeluri între scripturi.** În [Livada](../examples/authoring/orchard.txt), a doua intrare din tabel pornește automat. Orchard execută Collect cu argumentele 4 și 3. Prologul primește argumentele în ordinea declarată. După 13 pași, primul parametru a fost preluat, iar al doilea a rămas pe stiva apelului. Starea CHS2 cu două cadre a trecut încă opt reluări între Linux și Win64 prin Wine. Am verificat pe Linux și reluarea după revenire la pasul 34, inclusiv valorile ultimului apel. Împreună cu proba buclei sunt 16 reluări în matricea celor două platforme.

Exemplul conține și AdjustWater. Se apelează separat prin interfața C++ `chl::invoke` la construirea regulilor [scenei 3D](INSULA.md). CLI-ul `run` pornește numai intrarea automată. Pentru trei cadre imbricate, testele unitare verifică ID-uri neconsecutive, pozițiile de retur și limita de recursie. Fișierele cu un singur script fără apeluri păstrează formatul CHS1. O amprentă validă nu scutește verificarea fiecărui cadru.

## Duratele în livada proprie

Scriptul de intrare poate lăsa în variabilele locale `growthSeconds` și `refillSeconds` valori întregi de la 1 la 60. În lipsa lor se folosesc 5 și 6 secunde. În modul [provocări](INSULA.md) cele șase valori provin din fișierul de date. Regula AdjustWater este evaluată pentru fiecare nivel de apă.

`engine/timing.hpp` transformă timpul în pași de 1/60 s cu rest întreg și limitează avansul la 200 ms pe cadru după o suspendare. În lumea livezii, la termene simultane se reumple rezervorul, apoi se finalizează creșterea în ordinea parcelelor. Pauza păstrează progresul. În [proba repetabilă](../island/check_time.cpp) am comparat 24 de rulări, cu și fără reîncărcare, pentru CHL 7 și 8 la 24, 30, 60, 90, 120 și 144 cadre simulate pe secundă. Toate au generat aceleași evenimente. Acest ceas aparține simulării proprii. Instrucțiunile de așteptare din campaniile comerciale rămân în afara interpretorului.

## Citirea separată a instalărilor XP

[Raportul](../evidence/chl-xp.json) identifică trei conținuturi diferite în șapte fișiere din două capturi. Am recitit amprentele capturilor. Am comparat versiunea, numărul de scripturi, pozițiile globale, instrucțiunile, apelurile native, operațiile distincte și identificatorii nativi distincți cu uneltele Java fixate. Toate cele șapte măsurători coincid pentru fiecare conținut. Cititorul C++ a verificat și limitele scripturilor, destinațiile salturilor, referințele la alte scripturi și secțiunile finale.

| Fișier principal | Scripturi | Poziții globale | Instrucțiuni | Apeluri native / ID-uri distincte | Salturi | Apeluri între scripturi |
|---|---:|---:|---:|---:|---:|---:|
| Bază înainte de actualizare | 514 | 394 | 156.778 | 31.460 / 323 | 12.808 | 995 |
| Bază după actualizarea 1.20 | 514 | 398 | 157.160 | 31.510 / 327 | 12.876 | 996 |
| Creature Isle, ambele capturi | 452 | 681 | 145.171 | 24.368 / 268 | 11.022 | 866 |

Copia de rezervă din baza actualizată coincide cu fișierul principal anterior. În Creature Isle, cele două intrări au conținut identic și zero scripturi în tabela de pornire automată. Din acest rezultat nu rezultă mecanismul de pornire al extensiei. Numerele sunt statice. Citirea a folosit doar `audit`, fără execuția sau recuperarea sursei campaniilor.

## Construcție și probe

Motorul [C++20](../engine/CMakeLists.txt) folosește biblioteca standard. Pentru Linux folosește CMake 3.20+, Ninja și un compilator C++20. Comenzile pornesc din rădăcina proiectului. Pentru probele Java și Qt vezi [atelierul](ATELIER-CHL.md).

```bash
timeout 15s cmake -S engine -B build/native -G Ninja -DCMAKE_BUILD_TYPE=Release
timeout 45s cmake --build build/native -j2
timeout 30s /usr/bin/python3 -m unittest discover -s tests -q
timeout 95s /usr/bin/python3 workshop/test_atelier.py -v
timeout 120s /usr/bin/python3 tools/check_engine.py
```

Pe stația Fedora setul MinGW verificat se află în directorul privat de mai jos. Pentru altă instalare, setează `bin` la directorul care conține compilatorul și windres. Păstrează prefixul Wine separat de jocuri și de profilul uzual.

```bash
privat="$HOME/.local/share/black-and-white/motor.991yxXmI"
bin="$privat/cross/usr/bin"
timeout 20s cmake -S engine -B build/win64 -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_CXX_COMPILER="$bin/x86_64-w64-mingw32-g++" \
  -DCMAKE_RC_COMPILER="$bin/x86_64-w64-mingw32-windres"
timeout 55s cmake --build build/win64 -j2
export WINEPREFIX="$(mktemp -d "$privat/test-wine.XXXXXXXX")"
export WINEDLLOVERRIDES='mscoree,mshtml=' WINEDEBUG=-all
timeout 35s wineboot --init
timeout 10s wineserver -w
timeout 10s wineserver -p75
timeout 150s /usr/bin/python3 tools/check_engine.py --wine
```

Pentru verificarea privată a celor două capturi, cu Java, Bubblewrap, 7z și /dev/shm disponibile, folosește comenzile de mai jos. Cititorul Java primește fișiere temporare individuale în memorie. În Git rămân doar contoarele și amprentele.

```bash
set -o pipefail
timeout 90s /usr/bin/python3 -m lab.chl_audit | diff -u evidence/chl-xp.json -
```

## Probe fără editor

```bash
lot=$(mktemp -d) || exit 1
timeout 45s python3 tools/author.py --profile ci --output "$lot/out" examples/authoring/control.txt
exe=build/native/chl-engine
timeout 3s "$exe" audit ci < "$lot/out/script.chl"
timeout 3s "$exe" decompile ci < "$lot/out/script.chl" > "$lot/recovered.txt"
timeout 3s "$exe" run ci < "$lot/out/script.chl"
timeout 3s "$exe" pause ci 22 < "$lot/out/script.chl" > "$lot/pause.chs"
timeout 3s "$exe" resume ci "$lot/pause.chs" < "$lot/out/script.chl"
```

Utilitarul acceptă și profilul `bw120`. Pe Windows x64, din cmd.exe, folosește `chl-engine.exe run ci < script.chl` cu un exemplu propriu compilat pentru profilul respectiv. Codul 2 indică o eroare. Starea CHS1 păstrează profilul, poziția, pașii, ultimul rezultat, adresa în curs, variabilele și stiva. Amprentele FNV-1a detectează nepotriviri accidentale. Folosește doar stări proprii de încredere. CHS1 nu este un format de salvare al jocului.

## Limite

Citirea structurală acceptă cel mult 16 MiB, 500.000 de instrucțiuni și nume de cel mult 1.024 de octeți. **Decompilarea și execuția prin CLI** acceptă maximum 64 de scripturi, o singură intrare automată fără parametri, 8.192 de instrucțiuni în total, 16 parametri și 256 de variabile locale pe script, 128 de valori pe stivă, 32 de niveluri de blocuri, 32 de cadre și 100.000 de pași per execuție. Sunt recunoscute atribuiri scalare pe 32 de biți, operații aritmetice elementare, comparații, `if/else`, `while`, secvențele de referință simple CHL 8 și blocurile de excepție goale generate de compilatoarele folosite. Nu se recuperează comentariile sau formatarea inițială.

Traducerea respinge secvențele necunoscute inclusiv pe ramuri neexecutate. Lipsesc globalele la execuție, apelurile native ale jocului, execuția asincronă, temporizarea CHL, obiectele comerciale și salvările campaniilor. Testele acoperă intrări trunchiate, profil greșit, referințe invalide, operații neacceptate, depășirea bugetului, împărțirea la zero și stări deteriorate ori pentru alt script. [Jocul prin Wine](JOC-FEDORA.md) și [probe cu executabilele XP](COMPATIBILITATE-WINE.md) au rapoarte separate.

## Diagnostice și bugete pe intrări proprii

La revizia `d4d5c157`, pentru ambele profiluri, `audit` accepta 64 de scripturi, 65 de scripturi și un script fără intrare automată. La ultimele două cazuri, `decompile` și `run` raportau aceeași eroare despre pornire. Acum procesul se oprește la prima cauză, scrie o linie pe `stderr`, lasă `stdout` gol și întoarce 2. Pentru intrări valide, formatul rezultatului se păstrează. [Testele](../tests/test_chl_engine.py) includ patru stări sintetice CHS1 și CHS2 emise de `d4d5c157`, verifică reluarea lor și compară octeții scriși din nou la pasul 3.

```text
CHL profile=bw120 version=7 stage=verify cause=scripts observed=65 limit=64 Prea multe scripturi pentru interpretor.
CHL profile=ci version=8 stage=verify cause=autorun observed=0 limit=1 Este necesară o singură intrare automată.
```

`profile` și `version` descriu profilul selectat. La o nepotrivire, `cause=version` dă versiunea găsită în `observed` și versiunea cerută în `limit`. Pentru alte condiții, `limit` indică plafonul, valoarea exactă, intervalul inclusiv sau condiția cerută. Pentru un flux prea lung, `observed` este prima depășire constatată. Procesul nu mai citește restul fluxului. Comenzile pentru autori pot interpreta aceste câmpuri fără să depindă de textul explicației.

| Etapă | Ce s-a verificat | Motivul limitării |
|---|---|---|
| `read` | 16 MiB pe fișier, nume de 1.024 de octeți, 500.000 de instrucțiuni, câte 65.536 de elemente în tabelele uzuale, 250.000 de locale în total, 65.537 de inițializări CHL 8 | Limitează memoria pentru intrarea brută, tabele și șiruri. Primul octet în exces este respins înaintea măririi tamponului. |
| `verify` în `audit` | ID-uri, intervale, salturi, legături între scripturi, intervalul ID-urilor native | Operează pe structuri. Un ID din catalog nu conferă o implementare apelabilă. |
| `verify` înainte de execuție sau decompilare | 64 de scripturi, 8.192 de instrucțiuni, identificatori de 64 de octeți, câte 16 parametri și 256 de locale, 128 de operanzi, 32 de blocuri, expresii de 4.096 de octeți și 256 KiB pentru corpurile traduse | Limitează căutarea liniară a apelurilor, recursia traducătorului și volumul de text generat. Verifică și scripturile neapelate. `SYS` și operațiile nesuportate sunt refuzate explicit. |
| `execute` | 32 de cadre, 128 de operanzi pe cadru, 100.000 de pași în total | Limitează memoria recursiei și durata buclelor. Pasul 100.001 este refuzat înainte de executare, inclusiv după reluare din pasul 99.999. |
| `read` și `verify` la reluare | Sub 160 KiB pentru CHS, profil, amprenta scriptului, cadrele, pozițiile de retur și reprezentarea canonică | Încadrează cele 32 de cadre cu locale, stive și rezultatul ultimului apel. Verificarea detectează nepotriviri accidentale. |

În modul `run` interpretorul cere o intrare automată fără parametri, zero globale, zero octeți de date și zero variabile de sarcină. Acceptă o singură inițializare pentru CHL 8 și niciuna pentru CHL 7. Păstrăm aceste limite până la probe de semantică și consum pentru fiecare extindere. Inspecția unui fișier mai mare rămâne posibilă în limitele cititorului.

### Reproducerea măsurătorilor

Din rădăcina unei clone Git pe Linux, cu Python 3.10+, g++ C++20 și GNU time în `/usr/bin/time`, rulează comenzile următoare. A doua comandă construiește temporar utilitarul, generează intrările și scrie un raport JSON la ieșirea standard.

```bash
timeout 35s python3 -m unittest discover -s tests -p 'test_chl*.py' -v
timeout 90s python3 tools/chl_budgets.py
```

[Raportul](../evidence/chl-budgets.json) păstrează separat CHL 7 și 8. `source_base` identifică ultima revizie a directorului `engine` înaintea modificării. Amprentele SHA-256 identifică exact sursele măsurate, generatorul, binarul și fiecare intrare. Pentru fiecare dintre cele 10 cazuri pe profil am pornit 100 de procese pe Fedora 44 x86-64, Ryzen 9 5900X, g++ 16.2.1, cu `-O2 -ffp-contract=off`. Verificarea rezultatului este exactă. Timpul și memoria sunt observații, cu percentilele 50, 95 și 99 calculate prin rangul întreg superior. Timpul include pornirea utilitarului și GNU time. Memoria reprezintă maximul RSS al procesului măsurat.

| Probă sintetică | CHL 7 mediană ms / KiB | CHL 8 mediană ms / KiB |
|---|---:|---:|
| 64 de scripturi verificate, 5 pași executați în primul | 2,170 / 4.164 | 2,342 / 4.136 |
| 8.192 de instrucțiuni executate | 2,979 / 4.372 | 3,216 / 4.372 |
| Buclă oprită de buget | 2,589 / 4.188 | 2,596 / 4.236 |
| 500.000 de instrucțiuni inspectate | 41,438 / 33.280 | 43,974 / 33.252 |
| 16 MiB inspectați | 36,392 / 20.140 | 37,094 / 20.084 |

Aceste măsurători acoperă utilitarul Linux pe date proprii. Rămân separate de performanța redării, rularea pe Windows nativ și fidelitatea celor două ediții.

### Comparație separată cu Win64 prin Wine

Pe 16 decembrie 2026 am comparat compilările CMake Release Linux GCC 14.3.1 și MinGW 16.2.1 prin Wine 11.21 Staging, într-un prefix temporar. Am verificat 12 cazuri pe profil, inclusiv fișiere trunchiate, bucla fără sfârșit, recursia, pragurile de scripturi și de instrucțiuni, pauza și reluarea CHS1 și CHS2 din starea produsă pe Linux. Toate cele 24 de comparații au trecut. La ieșirile valide am cerut egalitate pe octeți. Pentru erori am normalizat doar sfârșitul de linie din `stderr`. Aceste două executabile sunt separate de binarul cronometrat cu `-O2`.

| Executabil comparat | SHA-256 |
|---|---|
| Linux x86-64 | `8eacb538f1184d4539c26c09061392269dc3db1f8030ea3dfccb50996e96a7d7` |
| Win64 prin Wine | `935dfa657788ccb28fc3c5c84a0b178177113c575d98308a0eb1163c55c15134` |

După cele două compilări și inițializarea prefixului temporar din secțiunea de construcție, poți repeta doar comparațiile sintetice, fără compilatoarele Java. Așteptarea `wineserver -w` permite închiderea serverului pornit de `wineboot` înaintea pornirii cu persistență temporară.

```bash
PYTHONPATH=tests:tools timeout 45s python3 - <<'PY'
from test_chl_engine import compare_wine
compare_wine("build/native/chl-engine", "build/win64/chl-engine.exe")
PY
```

## Identificarea statică a programelor CHL

`audit` păstrează cele 16 câmpuri de inspecție. `classify` adaugă clasificarea instrucțiunilor, graful apelurilor și diagnosticele de compatibilitate. Ambele trec prin cititor și verificarea legăturilor. Niciuna nu pornește mașina de execuție, nu deschide căile din program și nu recuperează textul scripturilor. Rezultatul are `executed=false`. Numărul de apariții în fișier nu măsoară frecvența execuției.

| Profil | Operația 24 sincronă | Operația 24 asincronă |
|---|---:|---:|
| `bw120` / CHL 7 | mod 0 | mod 1 |
| `ci` / CHL 8 | mod 1 | mod 2 |

[Clasificatorul comun](../engine/chl.hpp) refuză alte moduri. `sync_call_sites`, `async_start_sites` și `sleep_sites` numără instrucțiunile. `scripts_containing` numără fiecare script o singură dată în fiecare categorie prezentă. `static_call_graph_from_autorun_including_roots` urmărește doar muchiile operației 24 și include rădăcinile. Parcurgerea se termină și în prezența ciclurilor. Graful include și ramurile care ar putea fi inaccesibile la rulare. În CHL 8 cititorul păstrează biții fiecărui inițializator. Compară numele de după prima înregistrare cu numele globalelor, în ordine, și numără valorile nenule ignorând bitul de semn al lui zero.

### Cine poate porni un script

Fără intrare automată, `autorun_present=false` și numărul de scripturi atinse din autorun este zero. Cititorul nu alege primul script. Pentru o verificare de structură poți furniza, separat pentru fiecare profil, o listă de intrări declarate de gazdă. Fiecare linie conține `event`, `init` sau `external`, un spațiu sau tabulator și un ID zecimal de script. Folosește numai ID-uri care există în program. Perechile duplicate și liniile care depășesc tamponul de 64 de octeți sunt refuzate. Un exemplu pentru programul sintetic cu trei scripturi din teste este următorul.

```text
event 47
init 21
external 5
```

`entry_sources` raportează independent rădăcinile și numărul de scripturi atinse pentru fiecare categorie. `declared` înseamnă că gazda a indicat un ID valid. În lipsa unei declarații, starea rămâne `unverified`. Aceste intrări nu schimbă autorun. Identificarea unui eveniment real necesită separat dovada din motor, dintr-un fișier de inițializare sau dintr-un apel extern, cu profilul și revizia corecte.

Pentru **programe proprii** fără autorun, gazda C++ poate folosi `chl::invoke` cu un nume explicit și argumentele cerute. [Proba sintetică](../engine/check_native.cpp) apelează al doilea script, verifică parametrul și refuză numele absent, aritatea greșită și un SYS nesuportat în primul script. `run`, `resume`, `pause` și `decompile` rămân dependente de o intrare automată validă. Calea explicită păstrează toate celelalte limite ale interpretorului.

### Contractul nativ

Identitatea unui SYS este perechea **versiune CHL și ID nativ**. Numele `CALL` într-o declarație nativă nu adaugă o muchie în graful operației 24. `chl::verify_native` compară o declarație de încredere cu semnătura propusă de gazdă. Verifică opcode-ul, profilul, ID-ul, simbolul, modul, tipul codificat, aritatea, tipurile ordonate ale argumentelor și tipul rezultatului. Gazda furnizează descriptorii de tip. O etichetă dintr-un catalog extern sau tipul instrucțiunii singur nu stabilesc semnătura completă.

Această verificare nu leagă și nu invocă funcții. Interpretorul nu oferă implementări SYS. În `classify`, `unbound_sys` identifică primul loc pentru fiecare ID fără implementare, cu scriptul, poziția absolută de la zero, modul, tipul și motivul. La verificarea pentru execuție, primul SYS întâlnit în subsetul analizat produce o eroare cu profil, script și poziție. Nu se inserează o valoare de întoarcere implicită.

### Comenzi de verificare

Din rădăcina proiectului, cu un director privat de compilare nou indicat de `BUILD`, rulează probele sintetice și construiește cititorul.

```bash
timeout 35s python3 -m unittest discover -s tests -p 'test_chl*.py' -v
timeout 35s g++ -std=c++20 -ffp-contract=off -O2 engine/main.cpp engine/reader.cpp engine/script.cpp -o "$BUILD/chl-engine"
timeout 5s "$BUILD/chl-engine" classify ci < "$PROGRAM"
timeout 5s "$BUILD/chl-engine" classify bw120 "$ENTRIES" < "$OTHER_PROGRAM"
```

Pentru comparația opțională cu arhiva privată, setează `ARCHIVE` la arhiva primită și `REFERENCE` la raportul JSON independent. Alege un director `BUILD` în afara Git și a arhivelor de distribuție. Păstrează acolo toate rapoartele, listele de identificatori și orice cataloage. [Comparatorul](../tools/chl_static.py) citește două intrări CHL direct din ZIP, verifică dimensiunile, SHA-256, toate câmpurile de referință, respingerea profilului invers și trunchierea. Folosește exclusiv `audit` și `classify`.

```bash
umask 077
timeout 35s python3 -IB tools/chl_static.py "$ARCHIVE" --engine "$BUILD/chl-engine" --reference "$REFERENCE" > "$BUILD/classification.json"
```

Adaugă `--bw120-entries` ori `--ci-entries` numai pentru liste declarate separat. Comparația nu analizează alte fișiere din ZIP și nu verifică o campanie. Dacă raportul independent diferă, investighează diferența înaintea oricărei modificări a valorilor așteptate.
