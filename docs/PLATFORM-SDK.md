# Probă SDL3, Vulkan și Slang pe Fedora x86_64

La 15 decembrie 2026 compilatorul GCC 16.2.1 a construit [programul C++23](../platform/check.cpp). Slang 2026.24 a compilat [shaderul propriu](../platform/check.slang) în 776 de octeți SPIR-V. Procesul a folosit SDL 3.4.20 cu backend Vulkan și dispozitivul NVIDIA GeForce RTX 3070. A scris verde într-o textură RGBA8 de 4×4, apoi a executat shaderul de calcul pentru a colora celulele alterne în magenta. După semnalizarea finalizării copiei pe GPU, programul a verificat pe CPU toate cele 64 de valori de canal. Au corespuns 16 din 16 pixeli. Ca probă negativă am schimbat în copie doar magenta în galben. Au corespuns 8 din 16 și procesul a întors codul 1.

[Raportul JSON](../evidence/platform-sdk.json) include comenzile, amprentele SHA-256, licențele declarate, biblioteca și dispozitivul. O a doua rulare locală a produs același JSON. SDL raportează versiunea driverului drept `620.70.6.0`, iar vulkaninfo indică `620.70.06`. Această probă sintetică independentă nu acoperă motorul, randarea unei scene, ferestre, alte backenduri sau Windows.

## Reproducere

Rulează în rădăcina proiectului pe Fedora 44 x86_64, cu Python 3.10+, GCC, rpmkeys, rpm2cpio, cpio, tar, curl, biblioteca SDL3 3.4.20-1.fc44 și acces Vulkan. Comanda implicită funcționează offline. Comanda cu `--fetch` descarcă prin HTTPS doar arhivele lipsă. Rezultatul merge la ieșirea standard. Un cod de ieșire nenul indică eșec.

```sh
timeout 30s python3 tools/platform_sdk.py
timeout 180s python3 tools/platform_sdk.py --fetch
```

Arhivele rămân în `~/.local/share/black-and-white/platform-sdk`. Fiecare rulare verifică SHA-256 și semnătura RPM înaintea extragerii într-un subdirector temporar. Nu se modifică instalarea Fedora. La o schimbare a versiunii SDL3 din sistem se cere o nouă pereche verificată de bibliotecă și antete.

- Antetele [SDL3-devel](https://packages.fedoraproject.org/pkgs/SDL3/SDL3-devel/) provin din oglinda Fedora Updates indicată de DNF, cu semnătură Fedora 44 validată local de rpmkeys. Versiunea, licența compusă declarată de pachet și amprenta cheii sunt în raport.
- Compilatorul precompilat [shader-slang v2026.24](https://github.com/shader-slang/slang/releases/tag/v2026.24) corespunde digestului [publicat pentru arhiva Linux x86_64 glibc 2.27](https://api.github.com/repos/shader-slang/slang/releases/tags/v2026.24). Licența din arhivă este Apache-2.0 WITH LLVM-exception. Componentele suplimentare au notificări separate în `third-party-notices`. Git conține exclusiv sursele probei și metadate.
