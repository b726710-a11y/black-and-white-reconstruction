# Verificarea privată a celor patru intrări

## G0 și G1 pe Fedora x64 · 17 decembrie 2026

### Probă de plasare temporară după inventar

La `12a3b4a` am verificat ambele structuri `orig/BW1W120/` și `orig/BW1WCI/` într-un director privat temporar, separat de Git. Am folosit pentru fiecare ediție programul deja validat pe Fedora și cele patru DLL-uri din captura XP actualizată, după verificarea SHA-256 a intrărilor. Configurația și manifestele provin din `585d9c9`. Verificatorul local și `sha1sum --check --strict` au confirmat separat toate cele **5/5 amprente pentru fiecare ediție**. Cele două verificări folosesc aceleași valori de referință. Niciun program din joc nu a fost rulat. Copiile temporare au avut permisiunea 0400 în director 0700 și au fost șterse la ieșire. Valoarea 0/5 din tabelul de mai jos descrie în continuare directoarele de lucru persistente.

G1 rămâne blocată. Cele 13 căi lipsesc și în proba temporară. Nicio compilare istorică, legare sau echivalență a jocului nu rezultă din potrivirea intrărilor.

Pentru repetare folosește uneltele private păstrate lângă rapoartele `default.json`, `selected.json` și `private-stage.json`. Setează `G1` la acel director și rulează din rădăcina proiectului pe Fedora cu `/dev/shm` disponibil.

~~~sh
set -eu
umask 077
printf '%s  %s\n' 5e4290ebdb1faace74e7077e489791360879ec6ab615ebe7053b7a6b5e24837a "$G1/check_reference.py" | sha256sum -c -
timeout 90s /usr/bin/python3 -IB "$G1/check_reference.py" "$PWD"
~~~

### Unelte pentru buildul de referință

Am verificat versiunile Linux x86_64 declarate în [configurația 585d9c9](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/configure.py) și adresele din [selectorul de unelte](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/tools/download_tool.py). Fișierele au fost comparate cu amprentele SHA-256 ale publicărilor pentru Linux. Uneltele rămân separate de Git, de kitul pentru jucători și de instalarea de sistem.

| Componentă și revizie | Licența proiectului extern | Probă locală pe date generate |
|---|---|---|
| [DTK v0.0.36](https://github.com/openblack/decomp-toolkit/releases/tag/v0.0.36) · [8a03185](https://github.com/openblack/decomp-toolkit/blob/8a03185e905571148865877bc605603a2365ba26/Cargo.toml) | MIT sau Apache-2.0 | `coff sigs` a deosebit două funcții care diferă printr-o singură constantă. Pentru această versiune, subcomanda din [regula de build](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/tools/project.py#L2269-L2271) este `coff split`. |
| [objdiff-cli v3.7.2](https://github.com/encounter/objdiff/releases/tag/v3.7.2) · [02daae4](https://github.com/encounter/objdiff/blob/02daae417c0f18685b0458fe16780379e0fc94d4/Cargo.toml) | MIT sau Apache-2.0 | `diff` a dat 100% pentru același simbol și 99,5% pentru varianta cu altă valoare returnată. |
| [wibo 1.2.0](https://github.com/decompals/wibo/releases/tag/1.2.0) · [c1a7d47](https://github.com/decompals/wibo/blob/c1a7d472bd49e5dbaf3fe9aec272461b2e12f68a/LICENSE) | MIT | Cele două executabile PE32 proprii au ieșit prin `ExitProcess` cu 17 și 18. Ieșirea directă din funcția de intrare fără CRT a dat 1 și a fost respinsă ca probă. |
| [LLVM bw1-decomp-028](https://github.com/openblack/llvm-project/releases/tag/bw1-decomp-028) · [794535e](https://github.com/openblack/llvm-project/blob/794535e88c4cb3b2c5ef1bcf469486dc024b2c75/LICENSE.TXT) | Apache-2.0 cu excepțiile LLVM | `llvm-ar` a arhivat două obiecte, iar `lld-link` a legat fiecare variantă. Am verificat în ambele hărți că simbolul provine din arhiva corectă. |

Pentru repetarea probei cu MinGW i686 GCC 16.2.1 și Bubblewrap folosește uneltele private din același director `G1`. Primul test cu biblioteca de import GNU `libkernel32.a` și acest linker a ieșit cu 139 în wibo. Am generat o bibliotecă de import a probei prin `lld-link /lib`, cu unicul import Win32 `ExitProcess`, și am verificat cele două coduri de ieșire în procese separate. Compatibilitatea combinației inițiale rămâne neconfirmată. Proba măsoară uneltele și legarea propriilor funcții pe x86. Compilatoarele și bibliotecile istorice rămân cerințe distincte.

~~~sh
set -eu
REPO="$PWD"
(
    cd "$G1/public"
    printf '%s  %s\n' 46f8fef42116d304e8c6949b40fc4e94b2ebd0dd8412d4ffffd7d528478f9764 verified.sha256 | sha256sum -c -
    timeout 15s sha256sum --quiet -c verified.sha256
    timeout 18s /usr/bin/python3 -IB check_urls.py "$REPO"
    timeout 35s bash test-tools.sh
)
~~~

### Directoarele persistente

Am repetat inventarul la baza locală `11904bb`, întâi cu [configurația e8b8f6a](https://github.com/openblack/bw1-decomp/tree/e8b8f6a2896c8360db247ac94b4e8e56f3837e5c), apoi cu [585d9c9](https://github.com/openblack/bw1-decomp/tree/585d9c960b81bed830b6b21b2ab208bf9be9893f). Ambele măsurători au folosit amprentele fișierelor, fără lansare, copiere în `orig/` sau modificarea instalărilor. [Dovada din 16 decembrie](../evidence/g0-g1.json) își păstrează amprenta în registru.

| Verificare | BW1W120 | BW1WCI |
|---|---|---|
| Captura XP după actualizare | 4/5, EXE diferit | 4/5, EXE diferit |
| Cele patru DLL-uri din captura XP și EXE separat de pe Fedora | 5/5 amprente disponibile | 5/5 amprente disponibile |
| Fișiere cu amprente conforme în `orig/<țintă>/` | 0/5 | 0/5 |
| Căi de biblioteci și SDK absente | 13/13 | 13/13 |
| Compilatoare absente din `build/compilers/` | MSVC 6.4, 6.5 și 7.0, ICC 5.0.1 | MSVC 6.4 și 6.5, ICC 5.0.1 |
| Rezultat | G0 parțială, G1 blocată | G0 parțială, G1 blocată |

Pe fiecare profil, cele cinci amprente provin din două locuri. Nicio instalare individuală nu a trecut toate cele cinci verificări. Compilatoarele rămân neverificate, iar buildurile de referință nu au fost executate. Cele două antete `d3d.h` găsite în directoarele MinGW ale proiectului nu atestă un SDK DirectX 7.0.

[Configurația externă](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/configure.py) s-a schimbat, dar tabelele pentru biblioteci și compilatoare au rămas identice. Am comparat și manifestele [1.20](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/config/BW1W120/build.sha1) și [CI](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/config/BW1WCI/build.sha1) octet cu octet. [Regula de copiere](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/tools/project.py#L922-L961) păstrează octeții arhivelor. Pentru fiecare ediție, verificatorul poate compara șase fișiere distincte prin amprentele `build/lib` și încă două prin [amprentele OLDNAMES și QMixer](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/docs/getting_started.md). În CI, `libcmt_lhlog` și `libcmt64` descriu același fișier. Am folosit metadatele proiectului extern [CC0](https://github.com/openblack/bw1-decomp/blob/585d9c960b81bed830b6b21b2ab208bf9be9893f/LICENSE) exclusiv pentru verificări. SDK-urile și bibliotecile terțe au termeni proprii.

Pentru repetare, setează `REFERENCE` la rădăcina copiei de verificat. Fără opțiunea `--reference`, instrumentul folosește copia locală istorică. Din rădăcina proiectului rulează

~~~sh
timeout 90s /usr/bin/python3 -IB tools/progress_inventory.py --revision "$(git rev-parse HEAD)" --reference "$REFERENCE"
timeout 15s /usr/bin/python3 -B -m unittest discover -s tests -p test_reference_inventory.py -q
~~~

`reference.revision` identifică versiunea cunoscută a fișierului `configure.py` prin SHA-256. Fiecare manifest este verificat separat. O configurație necunoscută sau un manifest diferit blochează G1. `available_inputs` indică sursele separate, `staged` indică ce există în locul cerut de build, iar `present-unverified` consemnează numai prezența. O ieșire cu cod 0 confirmă generarea raportului. Verifică rezultatul fiecărei porți. Pentru date sensibile, păstrează raportul nou într-un director privat.

## Istoricul verificărilor de teren și scripturi

Kitul de test folosește clientul 4.8 pentru Linux. Și 4.7.2 a trecut verificările locale. Alegerea pentru Linux și Windows rămâne deschisă. Copiile jocurilor, arhivele furnizate, modelele, imaginile, cataloagele Java, rezultatele detaliate ale inspecției și capturile de ecran rămân în spațiul privat.

La `da4f82b`, exporturile de teren 4.7.2 și 4.8 au trecut pe Linux secvența 1 → 2 → 1, cu egalitate a pixelilor la revenire, controlul ferestrei și refuzul unei copii corupte. Rezultatele Win64 prin Wine coincid pentru cele trei citiri fără afișaj. [Măsurătorile 4.7.2](../evidence/sdk-preview-4.7.2.json) și [măsurătorile 4.8](../evidence/sdk-preview-4.8.json) sunt pentru modelul propriu minimal. [Verificatorul din afara kitului](CREATOR-CHECK.md) a repetat [transferul local](../evidence/creator-linux.json) între versiunile Linux. Toate aceste verificări sunt automate.

## Ce s-a stabilit până la 16 decembrie

| Verificare | Black & White 1.20 | Creature Isle |
|---|---|---|
| Instalare | Raport istoric XP și Wine. Citire nouă a configurației pentru jocul de bază livrată cu extensia | Raport istoric XP și Wine. Citire nouă a configurației extensiei. Skirmish cu executabilul extensiei rămâne nefuncțional |
| Teren încărcat local | Land 1, pas 10, cotă 0,67 × octet. Toate punctele uscate și fețele corespund | Isle 01, verificată independent cu aceleași criterii |
| CHL inspectat | Versiunea 7. O intrare automată. Un script accesibil din aceasta doar prin instrucțiunea 24 | Versiunea 8. Fără intrare automată. Inițializatori nenuli păstrați. Opțiunea de pornire din hartă nu corespunde unui nume de script |
| CHL executat de noul motor | Doar exemple proprii | Doar exemple proprii, cu intrare explicită unde este necesară |
| Pornire observată în Wine | Apel nominal extern după pornirea automată și înainte de prima actualizare | Apel nominal extern înainte de prima actualizare, chiar cu lista automată goală |
| Două procese Wine pe profil de test | Deplasare cameră, salvare rapidă, ieșire din meniu, restaurarea slotului de ieșire și avans exact al contorului la următoarea salvare | Profil separat, cameră, salvare, ieșire, restaurare din slotul de ieșire și avans exact măsurat independent |
| Comportamente rămase deschise | Legături SYS, alte evenimente, materialele de aproape, modificări dinamice, obiecte, controale și camera de referință, progresul în campanie | Legături SYS proprii, alte evenimente, particularitățile extensiei, materiale de aproape, obiecte, cameră și continuitatea campaniei |
| Acceptare umană | Neverificată | Neverificată |

**Restaurare pe copii.** Am arhivat sloturile 19 și 20 în ambele ediții și am comparat toate fișierele după extracție. Pentru fiecare ediție am clonat separat doar profilul nostru de laborator, cu ambele sloturi omise din copiere. Am pus în acea clonă fișierele întoarse din ZIP. Pornirea prin Wine a restaurat slotul 20, a permis continuarea și a păstrat avansul exact al ceasului scripturilor la următoarea salvare. Slotul 19 a fost comparat la nivel de octeți. Proba nu confirmă restaurarea unei instalări de la zero, a unei campanii avansate sau a progresului la schimbarea versiunii jocului.

Clasificarea extinsă măsoară locuri din fișier. Nu măsoară ordinea, durata sau frecvența execuției. Semnătura unui SYS cere profilul, ID-ul și declarații compatibile privind tipurile, argumentele și rezultatul. Numele identic între cataloage nu este suficient. Niciun apel necunoscut nu primește succes implicit. Fiecare caz nelegat are o poziție diagnostică în raportul local.

## Repetare cu fișierele proprietarului pe Fedora

Comenzile pornesc din rădăcina Git. Alege un director de rezultate privat. CLIENT indică executabilul din kitul verificat, iar GODOT editorul instalat. Fișierele furnizate nu sunt necesare suitei publicabile.

~~~bash
set -eu
umask 077
WORK=$(mktemp -d)
REF="$HOME/BW-Referinte-3D"
ARCHIVE="$HOME/BW-Pentru-Chat/BW-Referinte-01.zip"
GODOT=/usr/bin/godot
timeout 35s g++ -std=c++20 -ffp-contract=off -O2 engine/main.cpp engine/reader.cpp engine/script.cpp -o "$WORK/chl-engine"
timeout 35s python3 -IB "$REF/tools/check.py" "$ARCHIVE" --engine "$WORK/chl-engine" --evidence evidence/chl-xp.json
timeout 30s python3 -IB tools/chl_static.py "$ARCHIVE" --engine "$WORK/chl-engine" --reference "$REF/report/chl.json" > "$WORK/inspection.json"
timeout 65s python3 -IB tools/check_bootstrap.py "$ARCHIVE" --engine "$WORK/chl-engine" > "$WORK/setup.json"
timeout 45s python3 -IB tools/check_terrain.py "$ARCHIVE" --models "$REF/models" > "$WORK/terrain.json"
timeout 35s "$GODOT" --headless --path "$REF/viewer" -- --verify
timeout 45s python3 -IB tools/check_landscape_view.py --client "$CLIENT" --archive "$ARCHIVE" --display --controls
~~~

Verificarea de configurare necesită captura XP locală blocată la scriere. Pentru recalcularea etichetelor folosește cele două cataloage Java fixate în Codex.md. Scriptul privat le citește fără JVM și respinge o amprentă greșită.

~~~bash
timeout 20s python3 -IB "$REF/tools/chl_inspect.py" "$ARCHIVE" --catalogs "$BW_JAVA" "$CI_JAVA" > "$WORK/catalogs.json"
timeout 40s python3 -B "$REF/tools/lnd_to_glb.py" "$ARCHIVE" "$WORK/glb" > "$WORK/converted.json"
timeout 25s python3 -IB tools/check_pixels.py "$ARCHIVE" "$REF/models" "$WORK/glb"
~~~

Raportul extins se compară cu pagina de metadate primită separat. Lista de legături sursă este păstrată distinct de valorile calculate. PNG-urile regenerate pot fi comprimate diferit. Am cerut egalitate pentru pixelii decodați și fluxurile binare de poziții, normale, UV-uri și indici. [Toleranțele numerice](TERRAIN.md) sunt definite independent pentru geometrie și selecție. Verificarea nu echivalează culorile sau timpii vizualizatorului cu cei ai jocului.

## Nucleu și compararea versiunilor

[Instrucțiunile de compilare](../runtime/README.md) reproduc proba ceasului și măsurarea minimă cu o comandă și un model propriu. Rezultatele din [4.7.2](../evidence/sdk-godot-4.7.2.json) și [4.8](../evidence/sdk-godot-4.8.json) sunt pentru același lot de comenzi la 1920 × 1080 cu sincronizarea verticală oprită. Pentru ambele profiluri salvările sunt identice între variantele verificate ale fiecărui profil și diferite între profiluri. Sunt 128 de eșantioane pentru cadre și reexecutare, 32 pentru scriere și citire. Pornirea și încărcarea sunt observații individuale pe procese. Scena sintetică nu măsoară performanța unei campanii sau percepția unui fan.

Camera vizualizatorului se controlează din [ghid](GHID-LOCAL.md). Comutarea A → B → A a trecut în exporturile Linux cu și fără fereastră și în executabilele Win64 fără fereastră prin Wine. Am verificat selectarea, comenzile și revenirea pe afișajul separat. Nu am rulat jocurile originale, nu am preluat progres personal și nu am schimbat kiturile instalate.
