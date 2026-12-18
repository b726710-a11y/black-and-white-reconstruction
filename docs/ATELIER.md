# Atelier CHL

## Fila Motor

După compilare, alege **Motor** și apoi **Decompilează** pentru expresii și fluxul de control sau **Rulează** pentru a vedea valorile finale. **F5** rulează și din fila Rezultat. **Editează** copiază textul recuperat în ciornă. [Ghidul motorului](MOTOR-CHL.md) arată și exemplul cu buclă, salvarea din terminal și limitele subsetului acceptat.

Pentru [scena 3D originală](INSULA.md), alege **Livada** în fila Motor, **Ctrl+Enter**, **F5** și **Joacă în 3D**. După execuție vei vedea și valorile ultimului apel încheiat. Poți modifica regulile apei și numărul de coșuri în ciornă. La fiecare editare trebuie să recompilezi și să rulezi din nou.

## Primul script

În meniul de aplicații KDE caută **Atelier CHL**. Intrarea „black and white • Atelier CHL” deschide un editor local pentru scripturi proprii. Poți lucra fără o instalare a jocului.

1. Selectează **Black & White · CHL 7** sau **Creature Isle · CHL 8**. Alege **Script .txt**. Butonul **Exemplu** deschide o sursă care calculează media a două numere.
2. Schimbă 18 în 25. Apasă **Ctrl+Enter** sau **Compilează**. Fila **Rezultat** arată versiunea, dimensiunea, numărul de instrucțiuni și rezultatul comparației.
3. Deschide **ASM** pentru a vedea instrucțiunile generate. Apasă **Editează ASM** pentru a lucra pe o copie în ciorna de asamblare. O nouă compilare creează un alt director. Poți reveni la ciorna veche cu **Ctrl+Z** înainte să schimbi profilul.
4. **Director rezultat** deschide script.chl, roundtrip.asm și report.json. **Istoric** deschide toate compilările și ciornele locale. La fiecare încercare rămâne și o copie a sursei. La o eroare nu se publică un rezultat complet.
5. Cu **Inspectează CHL** poți verifica separat structura unui fișier. Selectează profilul corespunzător. Dacă diferă versiunea, aplicația oprește verificarea.

**Fișierele tale.** Deschide încarcă text în ciornă. Salvează o copie cere un nume nou. Cele patru ciorne, câte una pentru fiecare combinație de profil și format, se salvează automat după editare. Fila JSON păstrează amprentele unei compilări. Compilarea și inspecția nu execută instrucțiuni. Doar comanda Rulează pornește motorul de scripturi pe ultimul rezultat local.

## Rezultatele verificării

Pe Fedora am compilat două exemple aritmetice originale cu fiecare dintre cele două unelte Java. Am verificat și conversia în ASM, reasamblarea și redeschiderea din editor.

| Profil | Exemplu | Octeți CHL | Instrucțiuni | Octeți diferiți după reasamblare |
|---|---|---:|---:|---:|
| CHL 7 | Medie, text | 402 | 16 | 16 |
| CHL 8 | Medie, text | 4.568 | 18 | 18 |
| CHL 7 | Diferență, ASM | 180 | 5 | 5 |
| CHL 8 | Diferență, ASM | 4.306 | 5 | 5 |

Toate diferențele observate în aceste exemple apar în câmpurile numerelor de linie. Niciunul dintre cele patru fișiere nu a fost identic octet cu octet la prima reasamblare. Fiecare are o notificare privind absența scriptului de control. Echivalența comportamentului în joc rămâne necunoscută.

**Probă grafică separată.** Am verificat pachetul Fedora SDL3-devel 3.4.20 și compilatorul Slang 2026.24. O probă C++23 pe RTX 3070 a produs prin Vulkan toți cei 16 pixeli așteptați. O culoare modificată deliberat a făcut proba să eșueze. Proba nu a folosit scene sau obiecte ale jocurilor.

**Starea proiectului.** Cele opt DLL-uri din [instalările XP](COMPARATIE-XP.md) corespund. Executabilele diferă de reper. [Probele Wine](COMPATIBILITATE-WINE.md) s-au oprit la verificarea CD-ului. Nu s-a decompilat cod comercial.
