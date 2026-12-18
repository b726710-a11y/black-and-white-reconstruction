# Registrul progresului

[Observațiile celor două ediții](../evidence/compatibility-slots.json) susțin patru schimbări parțiale. Pentru fiecare profil s-a identificat o parte a formatului de salvare și s-a observat o intrare externă de script. Matricea păstrează neevaluată echivalența comportamentului. Cele patru reluări în aplicațiile exportate cu date proprii sunt consemnate în registrul SDK. Niciuna nu promovează o etapă de joc.

[Starea generală](../STATUS.json) și [cele 44 de poziții](../metadata/subsystems.csv) descriu jocurile. [Istoricul lor](../metadata/progress/games.json) păstrează măsurătorile pe ediții. [Istoricul SDK](../metadata/progress/sdk.json) urmărește separat lucrul cu materiale proprii, deschise și sintetice. Un rezultat al SDK nu schimbă acoperirea jocurilor.

## Verificare dintr-o clonă curată

Din rădăcina proiectului, cu Python 3 și fără jocuri, editor sau GPU, rulează comenzile de mai jos.

~~~bash
timeout 10s python3 -IB tools/progress.py check
timeout 15s python3 -B -m unittest discover -s tests -p test_progress.py -v
timeout 15s python3 -B -m unittest discover -s tests -p test_checkpoint.py -v
~~~

[Testul istoric](../tests/test_checkpoint.py) citește [instantaneul fix](../metadata/progress/initial.json) extras din revizia d4d5c157358fd7080f0ec59d17b598e86fb863b8. Amprenta SHA-256 acoperă selecția din STATUS și toate rândurile CSV. La acel reper, o declarație de compilare fără probe trecea, iar orice schimbare a verificării comportamentului eșua.

Pentru starea curentă, validatorul reconstituie fiecare tranziție în ordine. [Testele](../tests/test_progress.py) exercită trecerea de la neevaluat la parțial și verificat, o regresie și o recuperare. Mai verifică edițiile inversate, dovada lipsă, modificată sau reutilizată, concurența între scriitori și afirmațiile fără măsurători. Un raport valid structural poate conține o eroare de măsurare. Repetă comanda și confruntă observațiile înainte de acceptare. O amprentă confirmă integritatea fișierului. Evaluarea umană și autenticitatea datelor rămân verificări distincte.

## Inventarul local din 16 decembrie 2026

[Raportul G0/G1](../evidence/g0-g1.json) consemnează o verificare nouă, numai în citire. Au fost controlate SHA-256 ale capturilor XP oprite și ale discurilor, amprentele programelor private, manifestele și configurația locală de referință. Comparația fiecărui EXE și a celor patru DLL-uri folosește SHA-1 din manifestul extern fixat. Niciun program comercial nu a fost lansat. Nu s-au examinat salvări personale.

| Control | bw120 · BW1W120 | ci · BW1WCI |
|---|---|---|
| Captura XP inițială | 2 din 5 corespund | 4 din 5 corespund |
| Captura XP după 1.20 | 4 din 5. Jurnalul și modulul multiplayer corespund acum | 4 din 5 |
| EXE de pe captura XP | diferit în ambele capturi | diferit în ambele capturi |
| EXE privat folosit pe Fedora | amprentă conformă | amprentă conformă |
| Director separat de intrări | gol | gol |
| G0 | parțială | parțială |
| G1 | blocată | blocată |
| Biblioteci statice declarate | 9 nume, 9 căi distincte | 10 nume, 9 căi distincte |
| Diferențe de legare declarate | jurnal cu LIBCMT 7.0 | jurnal cu LIBCMT 6.4, alias comun cu libcmt64. Apare și LIBC 6.5 |
| Căi de dependențe lipsă în copia de referință | 13 din 13 | 13 din 13 |

Pentru fiecare ediție lipsesc în copia de audit cele nouă căi unice de biblioteci, directoarele include și lib din DirectX 7.0, AMaths.h și Qmixer.h. Verificarea se limitează la directoarele declarate. O dependență găsită primește starea present-unverified până la verificarea versiunii și a utilizării în build. Rămân neverificate compilatorul, legarea, reproducibilitatea și ponderea codului compilat local. [Datele proiectului extern](../evidence/upstream.json) sunt păstrate separat. Nu se însumează procente externe și rezultate locale.

[Proba Wine anterioară](../evidence/fedora-play.json) a observat reluarea în ambele ediții. [Proba Skirmish](../evidence/mod-workshop.json) a eșuat cu executabilul extensiei. Toate cele 12 hărți verificate folosesc aplicația de bază, inclusiv cele patru cu terenuri din extensie. Campaniile complete, continuitatea după actualizare și evaluarea fanilor rămân deschise.

Pe stația cu materialele private, pasul următor pentru G1 este reverificarea după disponibilitatea intrărilor autorizate în copia de referință. Folosește un fișier nou pentru fiecare măsurătoare. Comanda tipărește doar metadate. Codul de ieșire 0 arată că s-a generat raportul, inclusiv când există lipsuri. Examinează stările din ambele profiluri.

~~~bash
timeout 90s /usr/bin/python3 -IB tools/progress_inventory.py --revision "$(git rev-parse HEAD)"
~~~

Raportul inițial indică revizia surselor inspectate și separat SHA-256 al scriptului de inventar adăugat în această etapă. Căile absolute, materialele comerciale și configurațiile private rămân în afara raportului.

## Actualizarea jocurilor

1. Salvează un raport JSON nou sub evidence/ cu observația, măsurătorile, condițiile și limitele. Păstrează fișierele anterioare și terminatorii LF. Fiecare observație include domain egal cu games, id, profile, metric, revision Git completă, platform, origin, engine, command, result, limit și observed. Pentru o verificare statică, descrie exact ce a fost citit și marchează lipsa motorului executat.
2. Pentru metric egal cu gate, id este G0–G8. Pentru un subsistem folosește id din CSV și numele coloanei de progres. Originile admise sunt owner-installation, supplied-reference și reference-build. Pentru inventarul G0/G1 se acceptă și external-metadata cu rezultat neconcludent sau negativ. O compilare, o legare din sursă, o potrivire exactă ori închiderea G1 necesită dovadă de build local de referință.
3. Generează evenimentul pentru revizie folosind starea anterioară a profilului. Exemplul reproduce o intrare existentă și nu scrie în registru.

   ~~~bash
   timeout 10s python3 -IB tools/progress.py game-event --proof evidence/g0-g1.json --pointer /profiles/ci/G1 --previous blocked
   ~~~
4. Verifică rezultatul, adaugă evenimentul nou în games.json, actualizează celula CSV sau etapa din STATUS și rulează check înainte de commit. Un pointer JSON selectează o singură observație din dovada identificată prin SHA-256. Același pointer din același conținut se poate folosi o singură dată în fiecare registru.
5. Consemnează regresiile în ordine. Rezultatele pass, fail, partial și blocked produc respectiv verified, failed, partial și blocked. Pentru o etapă comună, eșecul unei ediții are prioritate, apoi blocajul. Două rezultate diferite rămase produc partial. Ambele profiluri trebuie să treacă pentru verified.

Câmpul local_reference_builds enumeră țintele cu G1 verificată în ordinea bw120 și ci. local_source_only_percent poate rămâne null. Dacă se publică un procent local, ultimele probe G4 ale ambelor ediții trebuie să documenteze numărătorul source_only_bytes și numitorul total_bytes, în octeți fără suprapuneri. Se calculează procentul din sumele celor două coloane, rotunjit la două zecimale. Echivalența comportamentală pozitivă necesită G6 și ambele coloane de verificare a comportamentului pentru toate subsistemele. Finalizarea cere toate etapele și toate coloanele de progres funcțional. Potrivirea binară exactă rămâne o măsurătoare separată.

## SDK evidence for contributors

Run the three checks above from the project root. Write a new UTF-8 JSON report under evidence/ with domain set to sdk. Keep the report immutable. Choose a stable test ID and record either independent, bw120 or ci as the profile. Use original, open or synthetic as the origin. A pass requires the JSON boolean true at the supplied pointer, a failure requires false. Partial or blocked results require a concrete observation. In reports with a profiles object, point into the corresponding profile. Record the exact command, runtime, platform and limitations. Distinguish automated checks from a real participant session.

The following example illustrates the command with an existing historical observation. Running it again must reject the duplicate. For new evidence, replace the example values with the actual test details and full tested revision.

~~~bash
timeout 10s python3 -IB tools/progress.py record-sdk \
  --id original.automatic-resume --profile bw120 --platform fedora-x64 \
  --origin original --engine insula-1.1.1 --result pass \
  --revision d4d5c157358fd7080f0ec59d17b598e86fb863b8 \
  --command 'timeout 95s /usr/bin/python3 -I island/check.py' \
  --limit 'Historical profile-specific automatic resume on original data. No commercial content, public SDK acceptance or fan review.' \
  --proof evidence/island.json --pointer /profiles/bw120/automatic_resume
~~~

The writer validates the entire SDK history before atomic replacement. An existing sdk.lock rejects competing writers. After an interrupted update, verify that no writer remains and inspect the ledger before removing a stale lock. The check command shows the latest observation per test ID, profile and platform. Keep separate IDs for distinct acceptance criteria. Commit new reports and their ledger entries together. No project credentials, game installation, network access or editor are needed to verify the committed reports.
