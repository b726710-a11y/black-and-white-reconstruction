# Black & White și Creature Isle pe Fedora prin Wine

Pe 16 decembrie am verificat separat [lansatoarele pentru joc](JOC-FEDORA.md) folosind variantele NoCD existente pe stație. Rezultatele de mai jos descriu exclusiv executabilele originale și probele Direct3D independente.

## Pornirea programelor originale

La 15 decembrie 2026 am probat separat executabilele x86 din captura XP cu actualizarea 1.20. În toate cele patru încercări a apărut **Cannot locate the CD-ROM**. Pentru Creature Isle a fost vizibilă și sigla. Nu am ajuns la meniu sau la simulare. [Rezultatele și amprentele capturilor](../evidence/wine-probe.json) păstrează separat fiecare încercare.

Am verificat SHA-256 pentru captura oprită și cele două ISO-uri. Am expus prin FUSE directorul instalat și conținutul discului corespunzător în regim de citire. Legăturile către fișiere au fost create doar în prefixe Wine temporare. La prima probă D a văzut fișierele discului. La a doua, Wine a avut în plus calea către ISO ca dispozitiv în regim de citire. În ambele cazuri comanda dir a citit D, fără etichetă de volum vizibilă. Nu am modificat executabilele sau verificarea discului.

Fiecare pornire a folosit Wine 11.21 Staging, un prefix nou, Bubblewrap fără rețea și un afișaj Xvfb separat cu Mesa software. Am urmărit fereastra la aproximativ 2, 6 și 11 secunde. Limita la 14 secunde a închis fiecare proces rămas la mesaj. Proba nu a transferat registrul XP, a folosit o instalare fără drept de scriere și a limitat la 128 MiB fișierele citite prin FUSE. Această limită exclude inclusiv unele arhive mari ale instalatoarelor. O imagine ISO nu confirmă comportamentul unei unități fizice. Nu atribuim rezultatul unei cauze mai precise decât etapa la care apare mesajul.

În [laboratorul XP](LABORATOR-XP.md) ambele CD-uri virtuale fuseseră recunoscute cu etichetele lor și pornirea se oprise în același loc. La verificarea actuală laboratorul era oprit și nu exista o unitate optică fizică. Următoarea probă distinctă de pornire rămâne [cea cu suporturile originale](DISC-XP.md). Nu am schimbat lansatorul Desktop sau discul de lucru.

## Direct3D 7 și DirectInput

Din tabelele de import ale executabilelor instalate, verificate cu pefile, rezultă două puncte de intrare DirectDraw diferite. Ambele declară DirectInputCreateA. Aceste constatări statice nu dovedesc ce se încarcă la rulare.

| Executabil instalat | Import din DDRAW.dll | Import din DINPUT.dll |
|---|---|---|
| runblack.exe | DirectDrawCreateEx | DirectInputCreateA |
| CreatureIsle.exe | DirectDrawEnumerateA | DirectInputCreateA |

Am scris o [probă independentă](../platform/dx7.c) pentru aceste trei funcții și pentru randare prin Direct3D 7 HAL. Proba folosește un prefix separat, afișajul local X11 și o fereastră ascunsă. Nu folosește imaginile XP sau conținutul jocurilor. A creat o suprafață de 64 × 64, a desenat un triunghi și a citit pixelii. Toți trebuie să aibă una dintre cele două culori. Departe de marginile triunghiului verificăm și poziția culorilor. Am creat dispozitivul de mouse, fără preluarea controlului sau citirea mișcărilor.

| Executabil de probă | Pixeli triunghi | Pixeli de fundal | Erori de poziție | Cod |
|---|---:|---:|---:|---:|
| Windows x86 prin Wine | 1.176 | 2.920 | 0 | 0 |
| Windows x64 prin Wine | 1.176 | 2.920 | 0 | 0 |
| Control negativ x86, al doilea vârf mutat de la x=56 la x=36 | 708 | 3.388 | 360 | 1 |

A fost raportat un adaptor cu identificatorii 4318 și 9348. Aceste rezultate nu confirmă grafica în joc, sunetul, comenzile, performanța, compatibilitatea celorlalte biblioteci sau acceptanța Windows nativ. Mesajele de diagnostic Mesa au fost păstrate în spațiul privat.

## Repetarea probei grafice independente

Pe Fedora, din rădăcina proiectului, folosește un prefix separat inițializat ca în [ghidul motorului](MOTOR-CHL.md). Menține afișajul X11 al sesiunii pentru această probă. Comenzile folosesc compilatoarele MinGW private, fără instalare globală.

```bash
privat="$HOME/.local/share/black-and-white/motor.991yxXmI"
bin="$privat/cross/usr/bin"
mkdir -p build
for arch in i686 x86_64; do
  timeout 25s "$bin/$arch-w64-mingw32-gcc" -std=c17 -O2 -Wall -Wextra -Werror \
    -static -Wl,--no-insert-timestamp platform/dx7.c -lddraw -ldinput -ldxguid \
    -o "build/dx7-$arch.exe" || exit 1
  timeout -k 2s 25s wine "./build/dx7-$arch.exe" || exit 1
done
```

Jurnalele și procedura temporară pentru programele comerciale se află numai în directorul privat, împreună cu capturile. Proba software și verificarea Direct3D 7 sunt două medii distincte. Niciunul nu a fost introdus în pornirea normală.
