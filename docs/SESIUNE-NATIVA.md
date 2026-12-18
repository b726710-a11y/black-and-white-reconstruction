# Sesiunea nativă de test 044

## Cum pregătești lumea

În **Centru local** apasă **Ctrl+4**. Pe Fedora poți porni direct cu **Black and White - Nativ**. Dacă folosești lumile pregătite, alege direct varianta din listă. Pentru un import nou, apasă **Lume nouă…**.

1. Selectează instalarea privată ce conține Data, Scripts, Audio și CreatureIsle. Alege salvarea de referință CI închisă și un director nou în afara instalării. Cu această sursă poți lăsa arhiva de referință necompletată. Modul cu fișiere individuale este destinat importului de bază.
2. Pentru scena BW cea mai lungă, alege 12 replici, camera, modelele cu animații, filmul, muzica, **Efect după film** și **Mâna din introducere**. Indică executabilul FFmpeg. Importul validează resursele și pregătește local materialele pentru redare.
3. Pentru CI selectează ceasul din joc și **Fundație CI**. Calea calibrată cere în plus directorul de măsurători cu `ci.opening.tsv` și `ci.strength.tsv`. Aceste măsurători private rămân separate de salvarea importată.
4. Pentru secvența cea mai lungă, alege **BW · 12 replici + film + efect + mână** dacă ai lista de variante. Apasă **C** și **Spațiu** la prima pauză. După film, urmărește lumina până la apă, apariția mâinii și întoarcerea pe mal. Camera scenariului revine și când încarci în timpul filmului. Mâna din această secvență este animată de joc. La finalul fragmentului, grupul de întâmpinare a fost creat. Alegerea pozițiilor sătenilor este încă în lucru.
5. Schimbă ediția în **Creature Isle**. Alege **CI · Cu fundație** sau folosește **Alege…** pentru directorul pregătit. Șantierul 232 primește două cereri, iar creatura 110 are o acțiune separată. În varianta fără fundație scenariul se oprește în pasul 17. Cu fundație, continuă de la pauza de la flori și folosește **+1** pentru avans pas cu pas. Începând cu pasul 18 poți selecta felinarele cu **Tab** sau prin clic. Pozițiile vin din scenariu. Modelele sunt repere de atelier.

Păstrează o copie a salvărilor înainte de primul **F5** în versiunea nouă. Alege același jucător și aceeași variantă de lume. După o singură scriere poți deschide generația anterioară prin **Shift + F9**. Pentru revenire la 043 folosește lansatorul acelei versiuni și salvarea de dinaintea avansului.

## Atelierul mâinii

În **Sesiune nativă**, alege **Black & White 1.20** și apasă **Gesturile mâinii…**. Dacă ți se cere o sursă, indică directorul **Data** din instalarea BW 1.20. Importul folosește `CreatureMesh/Hand_Boned_Base2.l3d`, `CTR/hh.HBN` și `hndspec5.txt`. Fișierul rezultat rămâne local în `native/atelier/bw120-09bc02f27f53`, separat de profiluri și lumi.

Apasă **←** și **→** pentru cele șapte gesturi sau **T** pentru cele 26 de piste individuale. **M** oglindește modelul. **Spațiu** oprește sau reia animația. **Esc** te întoarce în Centru. Atelierul aplică o mișcare de probă celor șapte gesturi. Controlul liber al mâinii în campanie rămâne în lucru.

## Comenzile sesiunii

În **Centru local**, apasă **Ctrl+4**, alege Black & White 1.20 sau Creature Isle și apasă **Pornește sesiunea**. La prima deschidere, alege directorul privat pregătit pentru cele două ediții. Pe Fedora, comanda `./center.sh --native` deschide aceeași filă. Poți continua să folosești lansatoarele existente pentru jocurile originale.

Clientul rulează începuturile scenariilor în C++ și Godot. Se oprește automat când apar primele obiecte, pentru a putea alege unul. Simbolurile colorate marchează pozițiile din simulare. În BW, poți [importa cele trei modele de la întâlnire](IMPORT-SATENI.md) din propria instalare. Gesturile sunt aproximative. Obiectivele tutorialului rămân în lucru.

| Comandă | Acțiune |
| --- | --- |
| 1, 2 | Schimbă ediția. Confirmă înainte de a pierde progresul nesalvat. |
| Tab | Centrează următoarea țintă, fără a avansa simularea. |
| C în BW | Urmărește zborul din scenariu sau revino la controlul manual. Necesită o lume importată cu **Cameră BW**. |
| B în BW | Pe o hartă cu reper, îl aduce în centru. Un click îl aprinde. |
| M în BW | Urmărește pe rând cele două balene, când sunt prezente. Traseele provin din lumea importată, siluetele sunt provizorii. |
| V în BW | Urmărește un sătean. Apasă din nou pentru următorul. Shift + tragere eliberează camera. |
| Click pe simbolul auriu în BW | Trimite o singură selecție. Scriptul poate declanșa un efect sau poate ignora selecția. |
| Click în CI | Centrează o floare, un reper, un steag, un ponton sau o clădire. |
| Trage cu stânga, Shift + tragere, rotiță | Rotește, deplasează, apropie sau depărtează camera. |
| R, T, H | Ansamblu, vedere de sus, afișarea meniurilor. |
| Spațiu, punct | Rulează sau oprește temporar, respectiv avansează un pas. |
| F5, F9 | Salvează, respectiv redeschide ultima stare. |
| Shift + F9 | Deschide generația precedentă. F5 o promovează dacă verificările reușesc. |
| Meniu → De la început | Reinițializează sesiunea. Punctul de pe disc se schimbă la următoarea salvare. |
| Esc | Închide. Pentru a păstra progresul, folosește mai întâi F5. |

## Alege replicile în BW

În lansatorul de pe Fedora, la **Sesiune nativă**, lista din dreptul câmpului **Lume** îți permite să alegi 2, 3, 4, 5, 6, 7 sau 12 replici importate. Varianta cu două deschide lumea obișnuită. Fiecare dintre celelalte lumi are propriile salvări BW. Alegerea păstrează profilul și harta selectate. Pentru a reveni, alege din nou **BW · 2 replici**. În Creature Isle lista de replici BW este dezactivată.

Pentru cel mai lung traseu din 041, alege **BW · 12 replici + film** și începe o sesiune nouă. Apasă **C** și **Spațiu** la prima pauză. După înot, camera revine la părinți. Cei doi se întorc spre băiat și își schimbă gesturile. Poți salva cu **F5** în timp ce vorbesc amândoi sau după ce începe filmul de aproximativ 67 de secunde. După **F9** apasă **Spațiu** ca să continui din locul salvat. În timpul filmului simularea așteaptă. După ultimul cadru programul eliberează cele două balene, mută sătenii și se oprește la următorul efect special. Poți folosi **C** ca să revii la teren.

Varianta **BW · 12 replici** păstrează traseul din 040 până la cererea filmului. Primele nouă replici sunt folosite pe ambele trasee. Cu cinci, șase sau șapte replici, scena se oprește la cererea vocii următoare. O lume cu film are salvări proprii. Pentru a reveni la o salvare fără film, alege din nou varianta cu numărul de replici folosit la pornire.

În Creature Isle, selectează prin **Alege…** lumea pregătită cu geometria clădirii pentru a folosi fundația calculată din model și teren. În lumea anterioară se cunosc coordonatele orizontale. La pasul 17 scenariul ajunge la prima comandă de lucru de pe șantier. Construcția ulterioară rămâne în lucru.

Cu **BW · 4 replici**, apasă **C** și **Spațiu** la prima pauză. Spre sfârșitul întâlnirii, o a doua voce începe înainte să se termine prima. Apasă **F5** în acel moment. După **F9** și **Spațiu**, fiecare voce pornește din punctul memorat. La pasul 326 se încheie gestul ascultătorului. Femeia pornește spre mal, iar după încă 15 pași pleacă și bărbatul. La pasul 372 băiatul începe să înoate. Camera trece la prima balenă, apoi urmărește băiatul și se îndreaptă spre cealaltă balenă. În proba fără selecție, scenariul se oprește la cererea replicii următoare, la pasul 401. Poți continua să schimbi camera. Durata reală depinde de mixer.

La o instalare separată poți folosi **Alege…** pentru un director pregătit în prealabil. Lista apare dacă lansatorul primește cel puțin două variante complete prin opțiuni repetate `--bw-variant DIRECTOR`. Nu modifica manual fișierele unei lumi începute.

## Săteni și repere

În BW, apasă **C** la prima pauză, apoi **Spațiu**. Camera își schimbă direcția la pasul 159. Doi săteni se apropie și ridică mâinile. La pasul 155 începe prima replică. Din 212, scenariul așteaptă ca mixerul să termine redarea. A doua replică începe atunci. După încă 40 de pași, urmărește gestul vorbitorului. După 15 pași vorbitorul se întoarce și pornește spre mal. Ceilalți doi își schimbă gesturile. După șapte pași începe urmărirea săteanului. Camera îl urmărește timp de 25 de pași până la schimbarea vitezei, de obicei la 299. El pornește din nou, mai repede. În cadrul următor, imaginea trece în spatele celor doi ascultători, care se întorc către el. La pasul 304 scenariul așteaptă să se termine a doua voce. Dacă ai pregătit și a treia replică, aceasta începe atunci și scenariul continuă încă patru pași. Camera cu **C** lasă loc sub bara de sus pentru întreaga întâlnire. Poți continua să inspectezi terenul. Poziția camerei din scenariu depinde de momentul fiecărui cadru. Salvarea înregistrează acest timp și alegerea obiectului. Poți urmări același traseu chiar dacă ai privit inițial de sus.

În CI, **Tab** ajunge și la creatura numită de scenariu. Indicatorul arată alinierea și scara citite de script. Scara 1 poate coexista cu valoarea 0,25 din copia închisă. Cu profilul de laborator 032, indicatorul arată și forța 1 stabilită de scenariu după citirea valorii inițiale. Sunt afișate și cele cinci acțiuni înscrise pe această creatură. Apasă **Tab** încă de două ori. Creaturile 108 și 110 au marcaje verzi, aliniere +0,3 și −0,3, forțe distincte și câte trei acțiuni înscrise. Apasă din nou **Tab** pentru creatura 112. Are scara 0,20 și o valoare separată de 0,30 în câmpul 20. Cele trei cereri au ponderea 10. Mesajul **Legată de 110** arată spre ce creatură trimite 112. De aici apasă **Tab** de trei ori. Treci prin steagurile 10 și 11 și ajungi la casa creaturii 112. Simbolul casei este un reper provizoriu. Numărul 350 arată distanța stabilită de scenariu. Efectul asupra comportamentului rămâne în lucru. Fără calibrarea suplimentară, execuția se oprește la citirea forței.

În BW, după prima pauză, apasă **V** de trei ori pentru săteanul 55 și **Spațiu** pentru a-i urmări deplasarea. În partea de jos apare ținta orientării când începe întâlnirea. Poți roti camera cu butonul stâng sau reveni la hartă cu **R**. Opțiunea **Urmărește un sătean** este disponibilă și în meniu. Vezi [importul modelelor și animațiilor](IMPORT-SATENI.md). Ritmul mersului și al înotului rămâne aproximativ. Fără materiale locale vezi figurile provizorii.

În CI cu ceas și datele inițiale de laborator, continuă după pauza de la flori. La pasul 16, folosește **Tab** pentru a ajunge la cele două steaguri. Fiecare indică poziția unei localități solicitate de script. La pasul 17 continuă cu Tab după casă și reperul coborât. Vezi șase pontoane, stadionul, trei clădiri existente și dojo-ul. Simbolurile se văd la suprafață chiar dacă poziția din scenariu este sub teren. Interacțiunile din interior și efectele focului rămân de implementat.

Continuă cu **Tab** după dojo. Clădirea 232 aparține localității 11 și are 30% sănătate. La următoarele zece simboluri vezi localitatea 10 și numărul localității inițiale. Steagurile se văd deasupra clădirilor când ocupă același loc. La clădirea 232 se folosește suprafața terenului pentru afișare. Calculul fundației în lumea de joc rămâne deschis.

## Profiluri și terenuri

Câmpul **Jucător** gol păstrează salvările implicite. Scrie un nume nou sau alege din listă un nume folosit anterior. De exemplu, «An» rămâne un jucător separat chiar dacă ai deja un profil «Ana». Majusculele contează. Fiecare nume păstrează separat edițiile și variantele de teren. Profilul e local, accesibil utilizatorului calculatorului. Nu este necesar un cont.

1. La o sesiune nouă așteaptă prima pauză automată. Dacă ai încărcat un punct anterior primelor obiecte, apasă **Spațiu** pentru continuare. Citește X și Z din bara de jos. **Tab** schimbă ținta. Salvează cu **F5** și închide cu **Esc**.
2. În Centru alege **Editează terenul…**. Alege un punct verde pe hartă sau introdu X și Z. Valorile afișate în joc sunt deja rotunjite la colțul de grilă, din 10 în 10.
3. Pentru a ridica suportul obiectului, selectează **2 × 2 spre +X și +Z** și o altitudine între 0 și 255. O unitate de grilă verticală reprezintă 0,67 unități în scenă. Apasă **Aplică**. Punctele galbene arată editările. **Valori inițiale** anulează schimbările din zona aleasă.
4. Verifică ID-ul, autorul și licența. **Exportă și activează…** creează un ZIP separat. Pornește sesiunea. Pentru revenire, golește câmpul de mod și deschide din nou aceeași ediție cu același jucător. Pentru reeditare, alege un ZIP independent înainte să deschizi editorul.
5. O schimbare de ediție golește câmpul de mod. Reselectează ZIP-ul potrivit după revenire. Nu include fișiere ale jocului în pachetele de moduri. Dacă sursa se schimbă în timpul reeditării, **Revino la editor** păstrează lucrul deschis. **Exportă copia deschisă** salvează separat versiunea din editor. Pentru schimbările făcute între timp pe disc, redeschide sursa.

## Creează un obiectiv pe Land 1

În editorul de teren BW modifică un punct sau deschide un mod independent. La **Ținte distincte de bifat** alege 2. Exportă într-un ZIP nou și pornește cu el.

La prima pauză, apasă pe simbolul auriu din centru. Inelul exterior rămâne pe hartă. Bara din stânga sus arată **1 / 2**. Salvează cu **F5**, închide, apoi redeschide cu același jucător și ZIP. Un al doilea click pe același simbol păstrează **1 / 2**. Apasă **Tab**, apoi click pe simbolul următor. Mesajul **Obiectiv îndeplinit** și cele două inele se păstrează la următoarea salvare. Alegerea unui simbol trimite în continuare selecția către scenariu.

Valoarea 0 din editor dezactivează regula pe copia exportată și păstrează terenul. Fiecare combinație de teren și regulă are propriul progres. Când scoți modul, revii la progresul de bază. Poți oricând selecta din nou ZIP-ul pentru progresul de pe harta ta. Un reper creat de tine contează și el la obiectiv.

## Adaugă un reper pe Land 1

În **Editează terenul…**, selectează un punct uscat, de exemplu X 2490 și Z 2220. Apasă **Plasează reperul**. Punctul roz din editor îți arată poziția lui. Poți muta sau elimina reperul. Dacă modifici altitudinea și îl scufunzi, adu-l din nou pe uscat înainte să exporți. Poți crea o hartă doar cu reper, fără a schimba altitudinea.

Salvează într-un ZIP nou și pornește cu el. După prima pauză, apasă **B** sau alege **Reperul hărții** din meniu. Click pe cristal îl aprinde. Dacă ai cerut două ținte, apasă și un simbol auriu diferit. **F5** și **F9** păstrează atât lumina, cât și obiectivul. Reperul aparține hărții. Folosește același jucător și același ZIP pentru a continua.

## Actualizare și revenire

Pentru 041 păstrează o copie a salvării din 040 înainte de F5. Deschide aceeași lume CI și verifică prin Tab clădirea și transferurile. Pentru revenire folosește lansatorul 040 cu acea copie. Nu înlocui resursele unei lumi începute.

Pentru trecerea din 039 în 040 păstrează o copie a salvării înainte de a apăsa F5. În CI, deschide punctul de la pasul 17 și verifică prin Tab clădirea nouă și transferurile. În BW, selectează numărul inițial de replici pentru continuarea aceleiași salvări. Pentru traseul extins pornește separat o lume cu mai multe replici. Poți reveni oricând cu lansatorul 039 și copia anterioară.

În 039 lucrează pe o copie a salvării și alege aceeași lume. Deschide cu F9 punctul de la pasul 372 din 038, cu patru replici, apoi apasă Spațiu. În CI poți deschide punctul de la pasul 17 și verifica noile simboluri. Pentru revenire pornește lansatorul păstrat din 038 și folosește copia păstrată înainte de prima salvare în 039. Animațiile locale pot fi adăugate fără schimbarea slotului.

În 038 deschide lumea cu același număr de replici. Pașii salvați în 037 sunt verificați inclusiv la schimbarea ritmului de mers al băiatului. Ultimul punct cu patru replici permite continuarea cu Spațiu. În CI, pasul 16 poate avansa până la 17 cu profilul de probă. După casă, apasă din nou Tab ca să vezi reperul. Păstrează copia precedentă pentru revenire în 037. Modelele importate singure nu schimbă slotul de salvare.

În 037 deschide întâi lumea cu care ai salvat. Punctele din 036 cu două sau trei replici păstrează același format. Varianta cu patru folosește un jurnal separat. În CI, deschiderea ultimei stări din 036 poate continua în același pas al simulării. Păstrează generația precedentă pentru revenire.

În 036 poți continua din lumea 032 cu două replici. Un punct 035 salvat la ultima schimbare de viteză din BW sau înainte ca scriptul să așeze casa în CI se verifică integral la deschidere. După prima salvare, copia anterioară se poate deschide din 035 cu **Shift + F9**.

Varianta cu trei replici folosește un alt director. Selectează în Centru lumea pregătită cu `--speech-4414`. BW va avea salvări distincte. Pentru a reveni la progresul obișnuit, alege din nou lumea cu două replici. Nu adăuga fișiere la lumea unei partide începute.

035 refolosește lumea 032. O salvare BW din 033 sau 034 oprită la 274 se poate deschide la intrarea în urmărire. Apasă **C** și **Spațiu**. În CI, deschiderea ultimei salvări din 034 verifică datele de dinaintea legăturii dintre creaturi. Verifică rezultatul înainte să salvezi cu **F5**. Folosește **Shift + F9** în versiunea veche pentru a reveni la copia anterioară. Kiturile vechi nu pot folosi reperul.

034 folosește în continuare lumea 032. Salvările CI de la opririle din 032 și 033 pot trece prin mai multe instrucțiuni în același pas. Verificarea fiecărei înregistrări se face înainte să apară noul punct. După prima salvare cu **F5**, poți redeschide generația precedentă prin **Shift + F9** în versiunea ei. Kiturile vechi nu pot folosi modurile cu obiectiv.

În 033 poți folosi lumea 032. O salvare BW oprită la schimbarea vitezei sau una CI oprită la prima acțiune după atribuirea forței trece printr-o verificare suplimentară la încărcare. Dacă verificarea reușește, poți inspecta noua stare. În BW apasă **Spațiu** pentru a continua. **F5** scrie versiunea nouă și păstrează o generație anterioară. La revenirea în 032 poți folosi **Shift + F9** după prima salvare. Înainte de o nouă scriere păstrează separat o copie dacă vrei să revii mai târziu.

În 032, o salvare BW din 031 făcută la oprirea de după a doua replică poate continua. La încărcare se verifică inclusiv starea din momentul opririi vechi. Verifică poziția și apasă **Spațiu**. Până la **F5**, fișierele tale rămân intacte. După prima salvare, copia anterioară se poate folosi și în 031.

Pentru CI pregătit cu ceas, fișierul privat opțional `ci.strength.tsv` completează `ci.opening.tsv` și creează alt loc de salvare CI. Se aplică numai la secvența măsurată în laborator. Folosește lumea 031 pentru a continua punctele CI fără acest fișier. Păstrează același profil de jucător și aceeași selecție de mod.

În 031, bifează **Cameră BW** la importul într-un director nou și include ambele replici în `audio/speech`. Au numele `7-57.wav` și `7-58.wav` și formatul mono PCM16 la 22050 Hz. Progresul BW cu ambele replici are un loc de salvare separat. Poți continua progresul anterior deschizând lumea veche în 031 sau în 030. Fără a doua replică, scena cu cameră se oprește tot la 212. În CI, păstrează o copie a salvărilor înainte de a schimba kitul.

În 030 poți folosi lumea cu cameră din 029. Salvările BW de până la pasul 173 se reiau direct. Pentru o salvare făcută la vechea oprire de la 174, deschide copia anterioară cu **Shift + F9** și verifică poziția înainte să salvezi. Dacă aceasta lipsește, păstrează 029 pentru acel punct sau alege un jucător nou. După o salvare în 030, folosește copia păstrată pentru revenire.

La import într-un director nou, bifează **Cameră BW** pentru un jurnal separat. Lumea 027 păstrează traseul manual, inclusiv oprirea la 159. Pentru jurnalul CI din 028 cu ceas, reluarea este compatibilă până la pasul 15. Dacă ai salvat ultima stare a pasului 16 în 028, deschide generația precedentă cu **Shift + F9**, verifică pasul și apoi salvează. Dacă ea lipsește, poți folosi în continuare 028 cu lumea 027.

În lumea de test 027, ultima salvare dinaintea vechii opriri se poate încărca în 028 până la pasul 158 în BW și 15 în CI cu ceas. Dacă ai salvat chiar în vechiul punct de oprire, pasul 159 sau 16, deschide copia anterioară cu **Shift + F9**. Verifică rezultatul înainte să apeși **F5**. Dacă lipsește copia anterioară, deschide versiunea 027 pentru acea salvare sau folosește alt profil în 028.

Extrage fiecare kit într-un director nou. Verifică `VERSION.txt`, `build.json` și `SHA256SUMS`. Păstrează versiunea anterioară și copiază într-un loc privat directorul de salvări înainte de actualizare. Pe Linux, rădăcina este `~/.local/share/black-and-white/native`, iar pe Windows este `%LOCALAPPDATA%\black-and-white\native`. Subdirectoarele de progres sunt `saves` și `players`. Păstrează și propriile ZIP-uri și date de import. Dacă noua versiune refuză o reluare, deschide kitul anterior cu o copie a salvărilor păstrate. Un jurnal se oprește la prima divergență și nu recreează o stare nesusținută.

## Sunet BW și ceas CI

Pe stația de lucru, lansatorul **Black & White + Creature Isle · Nativ** folosește o lume pregătită local. La deschiderea unui punct salvat, apasă **Spațiu** pentru a continua. În BW, după selectarea unui simbol auriu, reia rularea pentru efecte și dialog. Dacă ai salvat în timpul unei replici, după **F9** apasă **Spațiu** sau **punct**. Vocea continuă de la poziția ultimei actualizări salvate. O replică încheiată rămâne tăcută.

La un import nou, poți alege **Ceas din joc CI**. Redenumește copia fișierului `CreatureIsle/Scripts/info.dat` în `ci.info.dat` în directorul de intrări. Importatorul citește durata tranziției. Clientul folosește timpul cadrelor și îl păstrează în salvare. Alegerea **Tabele de test CI** folosește în schimb intervalele fixe din laborator. Căsuțele sunt opțiuni pentru reimport. Un director deja pregătit se deschide cu setările lui dacă nu bifezi nimic. Modul de timp nu furnizează extragerile aleatorii. Pentru acestea este încă necesar `ci.opening.tsv` de laborator.

Într-un kit extras, dintr-o copie locală a directorului `Audio` BW 1.20, poți pregăti într-un director nou cele trei efecte și cele două replici verificate. Indică executabilul FFmpeg instalat separat. Omiterea opțiunii pentru FFmpeg permite numai efectele PCM. Importatorul verifică exact cele două versiuni de bănci acceptate. Păstrează fișierele audio la tine. Nu sunt incluse în kit.

~~~bash
python3 -B -m sdk.play_audio "$AUDIO" "$INPUTS/audio" --ffmpeg /usr/bin/ffmpeg
python3 -B -m sdk.play "$REFERENCE" "$INPUTS" "$WORLD" --near --ci-display --bw-camera
./center.sh --native --world "$WORLD" --archive "$REFERENCE"
~~~

Noua lume CI are propriul slot. Pentru a reveni la o sesiune CI cu timpi de laborator, alege directorul pregătit anterior. Până la pasul 91, proba BW 026 a fost reluată în 027. Dacă ai salvat chiar la oprirea veche din pasul 92, păstrează copia și folosește kitul anterior sau **Shift + F9** pentru generația precedentă. Motorul refuză un jurnal care s-ar reconstitui diferit.

## Import și limite

Pentru a pregăti local un director nou sunt necesare arhiva de referință cu cele două terenuri și cele două scripturi, plus un director de copii cu `bw120.edt`, `bw120.txt`, `land1begin.exc`, `ci.edt`, `ci.txt` și `20.sav`. Folosește o copie închisă de laborator pentru extensie. Ultimul fișier ajută identificarea tipurilor. În această etapă nu se poate continua orice salvare a jocurilor clasice.

În kit, Python 3.11+ și Pillow permit importul standard. Pentru fila grafică folosește PySide6. Opțiunea **Materiale de aproape** folosește și NumPy. O lume pregătită poate fi deschisă direct cu aplicația exportată fără aceste dependențe. Lumea și directorul de salvări sunt separate. Ambele se păstrează în spațiu privat.

~~~bash
python3 -B -m sdk.play "$REFERENCE" "$INPUTS" "$WORLD" --near
mkdir -p -m 700 "$SAVES"
./Linux/session.x86_64 -- --play "$WORLD" "$SAVES" bw120
~~~

Pe Windows, în PowerShell, folosește directoare absolute existente, în afara instalării jocurilor originale.

~~~powershell
.\Windows\session.exe -- --play "$WORLD" "$SAVES" ci
~~~

În modul implicit CI apar cele trei flori din prima secvență. Prima extragere aleatorie are nevoie de o stare externă. Opțiunea de import **Tabele de test CI** (`--ci-timing`) citește `ci.opening.tsv` și `ci.transition.tsv` din copiile de lucru. Doar această probă folosește cele două extrageri condiționate și cele șase intervale simulate. Într-o lume pregătită ele se aplică dacă sunt prezente. Marcajul „CI calibrat” le identifică.

Butonul **Alege mod** acceptă un pachet ZIP de altitudini din editor. Pentru schimbări se folosesc din nou arhiva și copiile de lucru. Închide sesiunea, elimină modul din câmp și redeschide pentru revenire. Fiecare combinație de fișiere încărcate de simulare are propriul slot. La reimportul unui mod se păstrează detaliile de aproape și tabelele CI dacă există în lumea pregătită. Comenzile de sunet BW pot folosi legături locale opționale de tip `audio/49.wav` în directorul pregătit, cu PCM canonic acceptat de client. Fișierele audio originale nu fac parte din kit.

Dacă apare o oprire la un script, poți inspecta terenul, salva punctul sau alege o altă ediție. F9 reface determinist porțiunea implementată. Nu depășește un apel încă necunoscut. În caz de conflict între ferestre, salvează în fereastra cu datele dorite înainte de a schimba ediția. O fereastră rămasă în urmă trebuie să reîncarce datele actuale înainte să poată scrie.
