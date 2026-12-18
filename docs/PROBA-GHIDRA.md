# Cât de fidel este pseudocodul recuperat?

**Un exemplu a reprodus integral fișierul binar, dar pseudocodul conținea o înmulțire care putea depăși limita unui întreg.** Diferența a apărut la schimbarea opțiunilor de compilare.

La 15 decembrie 2026 am verificat amprenta distribuției locale față de manifestul existent și am rulat Ghidra 12.2 PUBLIC cu OpenJDK 25.0.5.1 într-un director temporar, cu profil separat și fără acces la rețea. Singura intrare analizată a fost o probă proprie. Niciun program din VINALCOOL sau din cele două jocuri nu a intrat în analiză.

[Funcția scrisă pentru probă](../examples/proba-aritmetica.c) triplează argumentul între −20 și 20 și limitează rezultatul la ±60. GCC și GNU ld au produs un fișier PE32 pentru Windows x86 fără nume de simboluri. Ghidra a recunoscut o funcție cu un parametru și a numit-o `entry`. S-au pierdut numele `triple_limited` și `value`. Am transcris pseudocodul în C eliminând `__cdecl` și schimbând numele funcției, fără a reordona operațiile.

**Comparație binară.** La recompilare cu aceleași opțiuni, cei 30 de octeți ai funcției și întregul fișier de 1.024 de octeți au coincis. Proba nu are biblioteci importate sau date de joc. Fișierul PE32 a fost analizat static.

**Comparație de comportament.** Am compilat separat sursa și transcrierea pentru Linux x86_64, cu întregi pe 32 de biți. Am lansat câte un proces pentru fiecare dintre 11 valori, inclusiv vecinii pragurilor și extremele tipului.

| Mod GCC | Rezultate egale |
| --- | --- |
| Fără optimizare, verificare a depășirilor | 10 din 11 |
| Optimizare `-O1`, aceeași verificare | 11 din 11 |
| Optimizare `-O1`, depășire definită prin `-fwrapv` | 11 din 11 |

Pentru 2.147.483.647, sursa întoarce direct 60. Pseudocodul calculează mai întâi 6.442.450.941, peste limita tipului, înainte să înlocuiască rezultatul cu 60. La `-O0` controlul introdus de compilator a oprit transcrierea cu semnalul `SIGILL`. În C obișnuit, o asemenea depășire cu semn are comportament nedefinit. Un rezultat corect la `-O1` nu rezolvă riscul. Pentru cod portabil trebuie verificat pragul înainte de înmulțire.

[Datele probei](../evidence/proba-ghidra.json) păstrează pseudocodul, amprentele, opțiunile și rezultatele. Exemplul arată ce poate verifica o comparație cu sursă cunoscută. Nu stabilește precizia pentru alt program, compilator sau versiune.
