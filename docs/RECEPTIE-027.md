# Verificarea versiunii 027 · 18 decembrie 2026

**Versiune intermediară privată.** Codul aplicației este `4915d870d960e69479fd577e3d65ea9d9e4d613d`. Cele două executabile folosesc același nucleu C++ și Godot 4.8. Fiecare kit conține un singur sistem de operare, documentația și programele necesare utilizării locale. Fișierele comerciale și datele jucătorilor rămân separate.

## Pornire

Pe Fedora deschide **Black & White + Creature Isle · Nativ**. Alege ediția și, opțional, scrie un nume în **Jucător**. Alege **Pornește sesiunea** și așteaptă prima pauză automată. În BW apasă pe simbolul auriu din centru. În CI, **Tab** schimbă floarea sau reperul selectat. **Spațiu** continuă simularea, **F5** salvează și **F9** reia. O sesiune oprită la un serviciu neimplementat poate fi inspectată, salvată sau reluată de la început din meniu. [Ghidul sesiunii](SESIUNE-NATIVA.md) explică importul și revenirea.

## Matricea verificărilor

| Traseu | Black & White 1.20 | Creature Isle |
| --- | --- | --- |
| Lansator Fedora, fereastră izolată | Profil implicit, pauză la 8, F5 și F9 | Profil separat, pauză la 7, avans manual și automat, F5 și F9 până la 16 |
| Client din pachetul extras | 19 obiecte, o selecție preluată și trei efecte ulterioare până la pasul 58. O voce în mixer la 155 | Trei flori 48/2. Focalizare fără avans simulării. Tranziția atinge 700 ms la pasul manual 15 |
| Transferul salvării între Linux și Win64 prin Wine | Ambele sensuri, inclusiv recitire fără efect repetat, poziție și reluare până la voce | Ambele sensuri, inclusiv timpii înregistrați, poziția și progresul până la 15 |
| Nucleu cu intrări locale | Oprire la 159. 22.024 de instrucțiuni fără selecție și 22.033 cu selecție | Cu două extrageri condiționate, oprire la 16 după 5.379 de instrucțiuni pe trei secvențe de timp. Fără extrageri, oprire la 8 |
| Mod de teren din editor | Altitudinea țintei trece de la 20,69 la 28,81 | Altitudinea țintei trece de la 68,38 la 76,38 |
| Windows x64 nativ, interactiv | Neconfirmat | Neconfirmat |

Durata și poziția tranziției sunt păstrate la reluare. Timpul real din jocul original pentru fiecare cadru rămâne necunoscut. Proba sonoră folosește un mixer cu ieșire simulată. Nu confirmă ce se aude la difuzoare.

## Integritate și revenire

- Clona curată a trecut 442 de teste în proiect și 25 în atelier. Au trecut 12 verificări ale amprentelor arhivelor și 24 de comparații de timp.
- Mapările linkerului arată obiectele `live`, `reader` și `script` din sursele proiectului în ambele extensii. Pachetele extrase și verificate au câte 64 de fișiere inventariate în `SHA256SUMS`. Verificarea prin `build.json` și `VERSION.txt` le leagă de aceeași revizie.
- Reluarea, scrierile concurente, refuzul unui jurnal divergent și recuperarea generației precedente au fost verificate pe directoare temporare. S-au verificat și traseele anterioare ale centrului, vizualizatorului, recuperării și actualizarea SDK 026 → 027 → 026 cu date proprii. Un jurnal salvat chiar în vechea oprire BW de la 92 nu este interschimbabil.
- Pentru actualizare, extrage kitul în alt director. La revenire păstrează o copie a stării și folosește lansatorul și lumea generației anterioare. Nu suprascrie un profil clasic cu un jurnal nativ.

| Arhivă locală | SHA-256 |
| --- | --- |
| `Black-and-White-027-Linux-x64.zip` | `493cdf0e36e368e060d603a859df4824722651c0e02ebdecc1ae94763cbd0d3c` |
| `Black-and-White-027-Windows-x64.zip` | `666b08622b67307b2d1e40abc000b252bb8c71205871ad73ec4f35dbf63d5efb` |

## Ce rămâne deschis

G1 rămâne blocată. În ambele medii de referință lipsesc 13 căi pentru DirectX 7, AMaths, biblioteci istorice Intel și Microsoft și QMIXER. Numitorul local al tuturor rutinelor, datelor și modulelor necesare reconstrucției integrale nu a fost stabilit. Potrivirea binară exactă și echivalența comportamentală integrală rămân nedemonstrate. Registrul are 44 de poziții de subsisteme, cu observații parțiale. Numărul de teste sau de instrucțiuni executate nu este o estimare de finalizare.

În BW rămâne deschisă orientarea săteanului în mers. În CI urmează referințele locale pentru două orașe și serviciile lor. Obiectivele tutorialelor, continuarea campaniilor, mâna completă, personajele și modelele originale, AI și învățarea, salvările de lume complete, toate fluxurile de modding, acceptanța Windows nativă și evaluarea jucătorilor sunt în continuare necesare. Jocurile clasice au lansatoare independente.
