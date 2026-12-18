# Probă locală de dezvoltare, 15 decembrie 2026

Din rădăcina proiectului, pe Fedora cu Python 3.10 sau mai nou, rulează `timeout 20s python3 tools/platform_probe.py`. Rezultatul curent este în [evidence/platform.json](../evidence/platform.json). Reluarea scrie JSON la ieșirea standard, păstrând dovada anterioară. Fiecare comandă internă are un termen de 5 secunde. Un câmp `null` indică o interogare fără rezultat utilizabil. `on_path` privește doar executabilele vizibile procesului.

Pe Linux x86_64, GCC 16.2.1 a compilat cu `-std=c++23` un program propriu de câteva linii din `PROBE`. Programul a adunat patru întregi cu biblioteca standard, a afișat 10 și a ieșit cu codul 0. Fișierele temporare s-au șters la ieșire. Această verificare limitată stabilește că merge exemplul în modul cerut. Codul de ieșire al uneltei reflectă succesul probei C++, independent de instrumentele opționale. Pentru CMake și Ninja s-au interogat numai versiunile.

`vulkaninfo --summary` a enumerat fără afișaj RTX 3070 cu driver NVIDIA 620.70.06 și dispozitivul software llvmpipe. SDL3 3.4.20 este instalat ca pachet de rulare. Lipsesc pachetul RPM x86_64 SDL3-devel și metadatele sdl3 vizibile prin pkg-config. RPM identifică pachetul `slang` drept biblioteca limbajului S-Lang. Compilatorul de shadere `slangc` lipsește din PATH.

Niciunul dintre compilatoarele Windows căutate nu apare în PATH. Windows nativ rămâne neprobat. Nu s-au construit aplicații grafice, nu s-a desenat niciun cadru și nu s-a executat cod al jocurilor. Rezultatele se aplică stației locale, fără concluzii de compatibilitate pentru cele două profiluri.
