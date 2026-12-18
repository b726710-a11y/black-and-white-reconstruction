# Pornirea și reluarea sarcinilor sintetice CHL 7 și 8

## Calculul continuării din primul fișier de stare

Pentru `restart` și `pending`, verificatorul citește acum prima stare prin `inspect-save` și cere unui proces C++ nou să calculeze evenimentele viitoare **înainte de deschiderea jurnalelor și a celei de-a doua stări**. Sunt necesare programul propriu, ediția, sarcinile și temporizatoarele citite. Nu se citesc salvări personale și nu se execută operații SYS. Rezultatul privește exclusiv semnalele programului de test.

Comanda `tasks PROFIL --wait-continue` primește câte patru întregi pe sarcină, în ordinea creării. Aceștia sunt identificatorul scriptului, indicele semnalului următor, ID-ul copilului așteptat sau 0 și valoarea temporizatorului. Intrarea standard este programul echivalent cu semnale inerte. Pentru un apel suspendat, PC indică instrucțiunea CALL. Pentru o pauză indică instrucțiunea care pune durata pe stivă. Convertim numai pozițiile recunoscute în programul generat. La reluare validăm întregul program, sărim peste semnalele trecute și folosim temporizatorul citit minus două unități pentru timpul consumat în pauza curentă. Prima actualizare după ieșire are numărul 1. Indicii, dependențele și intervalele imposibile în aceste probe sunt refuzate. Un temporizator plauzibil dar modificat poate produce altă ordine. Comparația separată cu jurnalul și contoarele detectează acea diferență.

| Profil | Scenariu | Pasul ieșirii | Semnale viitoare identice |
|---|---|---:|---:|
| bw120 | două pauze | 43 | 20 |
| ci | două pauze | 54 | 19 |
| bw120 | părinte suspendat | 58 | 16 |
| ci | părinte suspendat | 82 | 13 |

Aceste 68 de semnale fac parte din rulările de mai jos. Nucleul Linux și executabilul Win64 prin Wine au dat aceleași momente, scripturi și indici. Proba este retrospectivă. Observațiile au servit și la stabilirea regulilor, deci rămâne necesar un set nou de măsurători. Nu se reconstituie stiva generală, registrul de obiecte ori lumea salvată.

Exemplu autonom după compilarea în directorul `lot` de mai jos. Pentru comparația privată, aceleași comenzi `tools/wait_probe.py` pentru `pending` și `restart` verifică automat și continuarea.

~~~sh
python3 -B -c 'from tools.wait_probe import program; import sys; sys.stdout.buffer.write(program("ci","restart",signals=True)[0])' > "$lot/signals.chl"
timeout 5s "$lot/tasks" ci --wait-continue 2 3 0 20 1 4 0 5 < "$lot/signals.chl"
~~~

## Așteptări măsurate în cele două gazde · 16 decembrie 2026

[Planul C++](../runtime/tasks/waits.hpp) are o comandă separată `--wait-plan`. Primește prin stdin un CHL propriu cu două intrări automate distincte sau cu un părinte care pornește doi copii. Citește numai structura de test cu literali binary32, SLEEP, JZ înapoi și perechi PUSHI / POPI ca semnale. Pentru varianta cu părinte acceptă și o instrucțiune 24 de pornire asincronă urmată de un apel sincron. Recursivitatea și apelarea repetată a aceleiași ținte sunt refuzate. Refuză apelurile SYS și orice alt tipar. Produce un jurnal relativ în actualizări ale gazdei. Păstrează ordinea declarată a pornirilor la egalitate și ordinea semnalelor consecutive ale aceleiași sarcini. Aceste reguli s-au potrivit în cele nouă rulări testate. Modul anterior cu `TASK1` rămâne separat și își păstrează timpul sintetic.

În acest experiment, durata pozitivă înmulțită cu 10 în precizie simplă și trunchiată la un întreg dă numărul de actualizări. La prima verificare a fiecărei intrări automate se scade o actualizare dacă rezultatul este pozitiv. După o primă verificare cu durata zero nu se mai aplică scăderea. Cazurile cu valori fracționare, praguri apropiate, porniri în ordine inversă și treziri la același pas au fost verificate separat. Măsurarea are originea la primul semnal, fără o conversie în timp de perete sau cadre grafice. Limita de 32 de intervale între 0 și 2 pe sarcină ține jurnalul sub 100 de semnale și în domeniul de timp încercat. Formula rămâne o ipoteză în afara probelor, inclusiv pentru alte combinații de START, apel sincron sau blocări compuse.

Am observat 38 + 22 + 16 + 26 + 14 + 15 + 15 = **146 semnale pe ediție** în primele șapte probe. În cazul cu întrerupere am închis aplicația Wine cu două sarcini active, apoi am deschis același profil de test. Am corelat temporizatoarele, pozițiile instrucțiunilor, identitatea profilului, pasul și numărul total de instrucțiuni cu cele două salvări. La reperul final nu mai era nicio sarcină activă. O referință de reper se poate refolosi între două actualizări. Numărul ei nu trebuie folosit ca identitate persistentă. Programul Linux și cel Win64 prin Wine au produs aceleași semnale relative cu intrări proprii fără SYS. Restaurarea lumii s-a făcut exclusiv în gazdele Wine. Nu există o confirmare pe Windows nativ.

### Activarea copiilor

În cele trei programe cu apeluri, copilul începe la actualizarea următoare. START permite părintelui să continue în același pas. După apelul sincron, părintele continuă la o actualizare după ultimul semnal al copilului. La egalitate, semnalele părintelui apar primele. Cititorul verifică ordinea, destinațiile și modurile pe profil.

În modelul testat, numărul de pași deja consumați din pauza următoare include durata vizibilă a blocării părintelui plus două actualizări. În cele două probe mai lungi, am extins separat durata copilului și a pauzei părintelui. Predicția de șapte pași rămași s-a confirmat pentru ambele perechi. Constanta este empirică. Nu cunoaștem mecanismul intern al temporizatorului. Comanda construiește un plan pentru aceste structuri și nu e un interpretor general.

### Închidere în timpul apelului sincron

Probele `pending` și `continuous` rulează același program. Una face o închidere completă și o reluare în timp ce părintele așteaptă copilul sincron. Cealaltă lasă toate sarcinile să se termine. La ieșirea intermediară verificăm și dependența părintelui, cele trei temporizatoare, pozițiile instrucțiunilor, identitatea profilului de test și contoarele. În 1.20 am întrerupt la actualizarea 58. În Creature Isle am ales actualizarea 82.

În fiecare ediție, toate cele 27 de semnale coincid exact cu rularea fără întrerupere. Prima versiune a modelului a prezis ultimele două semnale ale sarcinii paralele cu o actualizare prea târziu. În cazul măsurat, dacă revenirea părintelui se produce strict în interiorul așteptării celeilalte sarcini, modelul avansează acel temporizator cu o unitate suplimentară. La egalitate păstrăm termenul. Regula este o ipoteză empirică pentru aceste intrări. Nu stabilește mecanismul intern al motorului. Cele două rulări adaugă 54 de observații pe ediție și duc totalul la 200, cu un program repetat intenționat.

Exemplul următor se rulează după compilarea descrisă mai jos. Repetă pentru fiecare profil. În prima sesiune închide normal din meniu după aproximativ 5–10 secunde de actualizări, în intervalul 35–130. Pentru a doua folosește ID-ul afișat la ieșire. La reluare și la control lasă peste 180 de actualizări înainte de ieșire. Păstrează în variabilele BW și CI directoarele perechilor de sesiuni, iar în BW_CONTROL și CI_CONTROL pe cele neîntrerupte.

~~~sh
profile=bw120
timeout -k 10s 240s python3 -IB tools/observe_wine.py "$profile" --waits pending --seconds 170
timeout -k 10s 240s python3 -IB tools/observe_wine.py "$profile" --resume-call "$ID" --seconds 170
timeout -k 10s 240s python3 -IB tools/observe_wine.py "$profile" --waits continuous --seconds 170
timeout 40s python3 -IB tools/wait_probe.py pending --bw120 "$BW" --ci "$CI" --control-bw120 "$BW_CONTROL" --control-ci "$CI_CONTROL" --tasks "$lot/tasks" --engine "$lot/chl-engine"
~~~

### Reproducere

~~~sh
lot="$(mktemp -d)"
timeout 35s g++ -std=c++20 -ffp-contract=off -O2 runtime/tasks/main.cpp engine/reader.cpp -o "$lot/tasks"
timeout 35s g++ -std=c++20 -ffp-contract=off -O2 engine/main.cpp engine/reader.cpp engine/script.cpp -o "$lot/chl-engine"
timeout 35s python3 -B -m unittest discover -s tests -p test_task_scheduler.py -q
timeout 8s python3 -B -c 'from tools.wait_probe import program; import sys; sys.stdout.buffer.write(program("ci","offset",signals=True)[0])' > "$lot/signals.chl"
timeout 5s "$lot/tasks" ci --wait-plan < "$lot/signals.chl"
~~~

Pentru a repeta și [laboratorul Wine](OBSERVATIONS.md), folosește profiluri noi cu nume de test. Rulează separat fiecare comandă pentru `paired`, `offset`, `initial`, `calls`, `long`, `shift` și `restart`. Închide normal după ce s-au terminat semnalele. Doar la prima rulare `restart` ieși în timpul așteptării, între actualizările 25 și 180, apoi redeschide cu ID-ul afișat și lasă peste 210 actualizări înainte de ieșire. Notează directoarele de laborator pentru fiecare pereche în variabilele BW și CI. Orice log ori salvare rămâne în spațiul privat.

~~~sh
case_name=paired
timeout -k 10s 240s python3 -IB tools/observe_wine.py bw120 --waits "$case_name" --seconds 170
timeout -k 10s 240s python3 -IB tools/observe_wine.py ci --waits "$case_name" --seconds 170
if [ "$case_name" = restart ]; then
  timeout -k 10s 240s python3 -IB tools/observe_wine.py bw120 --resume-waits "$BW_ID" --seconds 170
  timeout -k 10s 240s python3 -IB tools/observe_wine.py ci --resume-waits "$CI_ID" --seconds 170
fi
timeout 30s python3 -IB tools/wait_probe.py "$case_name" --bw120 "$BW" --ci "$CI" --tasks "$lot/tasks" --engine "$lot/chl-engine"
~~~

Secțiunile următoare descriu experimentul inițial cu timp sintetic.

[Proba C++20](../runtime/tasks/main.cpp) construiește două programe mici proprii în memorie, câte unul pentru fiecare profil. [Cititorul proiectului](../engine/reader.cpp) verifică structura și legăturile. Planificatorul folosește tipurile din [chl.hpp](../engine/chl.hpp) și clasificarea comună a modurilor instrucțiunii 24. Nu citește scripturi de pe disc. Nu sunt necesare jocurile, editorul, Godot, placa video sau Wine.

În calea obișnuită de execuție, un program sintetic minimal cu o globală a primit diagnosticul globals pentru CHL 7. Varianta CHL 8 fără intrare automată a primit autorun. Proba de aici izolează convențiile de planificare. Execuția campaniilor, evenimentele motorului original, apelurile externe și fișierele reale de pornire rămân neverificate.

## Verificare rapidă

Din rădăcina proiectului, pe Linux cu Python 3 și g++ cu C++20, rulează testele și comparația între compilări.

~~~bash
timeout 35s python3 -B -m unittest discover -s tests -p test_task_scheduler.py -v
timeout 58s python3 -IB runtime/tasks/crosscheck.py
~~~

Pentru a vedea starea intermediară și a compara manual rezultatele, folosește un director temporar nou.

~~~bash
set -eu
lot="$(mktemp -d)"
timeout 30s g++ -std=c++20 -ffp-contract=off -Wall -Wextra -Wpedantic -Werror -O2 \
  runtime/tasks/main.cpp engine/reader.cpp -o "$lot/tasks"
timeout 5s "$lot/tasks" bw120
timeout 5s "$lot/tasks" ci
timeout 5s "$lot/tasks" ci --entry 41 > "$lot/direct.json"
timeout 5s "$lot/tasks" ci --entry 41 --save-at 2 > "$lot/sleep.task"
cat "$lot/sleep.task"
timeout 5s "$lot/tasks" ci --resume < "$lot/sleep.task" > "$lot/restarted.json"
cmp "$lot/direct.json" "$lot/restarted.json"
timeout 5s "$lot/tasks" ci --resume --cancel 2 3 < "$lot/sleep.task"
~~~

## Rezultate locale din 16 decembrie 2026

| Observație pe date proprii | bw120 · CHL 7 | ci · CHL 8 |
|---|---:|---:|
| Intrare la rularea fără opțiuni | 41 prin autorun | absentă, 0 instrucțiuni |
| Mod pentru apel sincron / START | 0 / 1 | 1 / 2 |
| Valoare inițială a globalei | 0 | 9 |
| Globală la pasul 2 cu intrarea 41 | 5 | 14 |
| Globală finală fără întrerupere | 116 | 125 |
| Globală după anularea sarcinii 2 la pasul 3 | 16 | 25 |
| Globală după anularea sarcinii 1 la pasul 1 | 102 | 111 |
| Reluări identice cu rularea directă | 36 / 36 | 36 / 36 |

Pe Linux x86_64 cu g++ 16.2.1 au trecut cele șase teste ale interfeței și toate cele 72 de comparații de stare și jurnal, octet cu octet. Pentru fiecare ediție, verificatorul alternează scrierea și citirea între două compilări (-O0 și -O2), cele trei momente de întrerupere și cele trei variante de anulare din tabel. Fiecare comandă pornește un proces nou. Rularea nativă Windows și timpul de referință al jocurilor rămân de măsurat.

## Contributor reference

[The fixture builder](../runtime/tasks/sample.hpp) emits little-endian CHL bytes for one global named credits and three scripts. The first script is worker (7). The intended root (41) starts worker asynchronously, then calls helper (53) synchronously. Two tasks run. The synchronous helper retains the caller's return address on task 1. In CHL 8, the generated initializer for credits holds the binary32 value 9 after the leading initializer entry. Both its name and bits are checked through the shared reader.

[The scheduler](../runtime/tasks/scheduler.hpp) implements the integer-valued arithmetic, global access, call, sleep and return operations used by these fixtures. It accepts no file containing external bytecode. No SYS implementation is registered. An explicit entry replaces the fixture's autorun selection. If neither source supplies an entry, the result records executed=false, an empty journal and the initial global. Unknown script IDs fail with exit status 2.

These are proposed timing conventions for a deterministic experiment. A positive integer sleep lasts that many synthetic ticks. Each task runs until it yields or ends. A newly started task becomes eligible at the current tick. The next eligible task is selected by wake tick, then monotonically allocated task ID. Worker sleeps at tick 0 until tick 3. Helper first wakes at tick 1 and schedules itself for tick 3. Task 1 therefore wakes first even though task 2 reserved the same tick earlier. A scheduled cancellation takes priority over both wakes at its tick. It discards the target's suspended frames and leaves previously committed global writes intact. The other task continues. No conversion to milliseconds, frame rate or game time has been established.

### Command and checkpoint format

- Use either bw120 or ci as the first argument. The optional --entry SCRIPT accepts a positive script ID. The optional --cancel TASK TICK schedules one cancellation of a sleeping task in the future. Impossible cancellations are rejected on an isolated copy before they can be saved.
- The normal output is one JSON document. The journal stores arrays in the order tick, task ID, event name, value. The value identifies the script for entry, autorun, start, call, wake, return, done and cancel. A sleep records an absolute deadline and a global event records the new value.
- Use --save-at TICK to stop after all work due at that tick. A checkpoint requires a sleeping task. The first line holds TASK1, CHL version, program fingerprint, explicit entry ID or zero, cancellation ID and tick or two zeros, and the checkpoint tick. The second line holds the JSON state including each frame as a script ID and next instruction index, pending wake times and the complete journal. The TAG line contains the decimal FNV-1a checksum of the preceding bytes including line feeds. This detects accidental damage. It provides no authentication.
- Use --resume on standard input. The reconstruction replays the generated program and the stored input events through the checkpoint tick in memory, with no external effects. It requires exact equality of the entire checkpoint before continuing the reconstructed stacks. The journal prefix appears once. A later --save-at permits repeated process restarts. A new cancellation may be scheduled if none was recorded.
- Only a two-task, two-frame, two-operand experiment is supported. A task may suspend only with an empty operand stack and no pending write address. A run is bounded by 128 instructions and a checkpoint by 16 KiB, comfortably above this fixture's 51-instruction maximum. Invalid options, damaged snapshots and unsupported operations return status 2 with diagnostics on standard error and no state on standard output.

These constraints apply only to this probe. It does not import commercial saves or prove the original engine's timing, activation logic, scheduler, gameplay or fidelity.
