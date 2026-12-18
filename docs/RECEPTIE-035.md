# Recepție locală 035 · 18 decembrie 2026

Sursa compilată este `68b87485d7ed8e25c91d702e016a7f3f43bdb6f0`. A fost folosită o clonă curată, cu Godot 4.8, modul C++ legat la reader și script, cod sursă verificat separat de pachete. Reproducerea pe date locale este în [reluare](NEXT-SESSION.md), comenzile jucătorului în [ghid](SESIUNE-NATIVA.md), iar exemplul cu reper în [SDK](../sdk/README.md).

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Cameră | Controalele proprii 565–568 și 572–577 separă urmărirea de zoom și de schimbarea direcției. La 572–577 faza s-a dedus numai din X pentru 186 perechi. Restul de 930 valori au coincis exact. Pachetul Linux a reprodus 156 componente pe 26 de pași ai controlului 576, folosind fazele astfel deduse. Pe traseul de joc se salvează timpul raportat de client. |
| Ceas | În 578 și 579, gestul și cele două așteptări au ajuns la 267, 274, 299 și respectiv 111, 118, 143. Coincid cele 32 de citiri și cele 828, respectiv 516 instrucțiuni. Un control de 2,6 s a fost refuzat. |
| Interacțiune | Cele două replici, schimbarea direcției și mersul spre mal sunt accesibile cu C și Spațiu. În primele 47 intervale de afișare ale probei Linux mediana a fost de 16,628 ms, maximul de 29,263 ms. Am verificat spațiul de deasupra capului la fiecare pas al urmăririi. Câmpul vizual de 70° este o alegere de prezentare pentru modelele provizorii. |
| Salvare | În lansatorul de pe Fedora am folosit F5 la 180 cu cursorul PCM 55.424, F9 și continuare. Primul cursor de după reluare a fost 57.599. La 299 s-a salvat și reîncărcat poziția. Migrarea din 034 a verificat terminalul 274 și revenirea. O salvare la 287 a continuat identic după repornire. Faza modificată a schimbat doar camera. |
| Editor | Qt și CLI au produs ZIP-uri identice, cu patru înălțimi, un reper și două ținte. Lumea reimportată a coincis pe 27 de fișiere. B și meniul duc la același cristal. Aprinderea a fost vizibilă pe 611 pixeli în fiecare client. O țintă duplicată a contat o singură dată. Reluarea după aprindere a păstrat același jurnal ca rularea continuă. Opt variante invalide au fost refuzate. |
| Limită | Cu două replici locale, 40.747 instrucțiuni și 1.064 citiri fără selecție, 40.756 și 1.061 cu o selecție. O primă replică întârziată cu trei pași a mutat oprirea la 302. Script 185, PC 45524, SYS22, schimbarea vitezei în mers. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Legătură | 569–571 au produs 334, 336, 336 operații și 515, 518, 518 instrucțiuni. Salvările închise au separat lipsa legăturii de cele două ținte. În client, Tab arată că 112 indică spre 110. |
| Deschidere condiționată | Script 313, sarcina 12, pas 16, 5.597 instrucțiuni. Pe copia instrumentată, 3.032 operații coincid cu urma 167, inclusiv 170 din 272 pentru pasul 16. Sunt 17 sarcini în coadă. La SYS216, PC 108631 se cere domiciliul. Fără calibrarea suplimentară rămâne PC 108468, iar fără extragerile de început oprirea survine la pasul 8. |
| Salvare | Reluarea fostei opriri din 034, revenirea și refuzul jurnalului alterat au trecut. Prin lansator am redeschis 16 pași cu jucător separat, apoi am parcurs marcajele. |

## Integritate și limite

Au trecut 495 de teste și 25 de verificări, 12 amprente de arhivă și 24 de comparații de timp. Fiecare kit extras într-un director nou are 71 de fișiere în lista verificată. Ambele sensuri Linux și Win64 prin Wine au păstrat selecția, digestul următor și starea ulterioară în fiecare ediție. Au trecut fluxurile vecine de recuperare, centru, vizualizator, teren modificat, actualizare SDK și schimbările între hartă de bază și mod. Ferestrele și mixerul au fost izolate. Nu s-au folosit salvările operaționale.

| Kit local | SHA-256 |
| --- | --- |
| Linux x64 | `c997bc2865522e097c1c2bd754992f3d95ce156c38a4c3522b90a6234a2dcb74` |
| Windows x64 | `aae7782b6076391f8a1736b7a6af53386027d2b5473224c70ec8c6502bb77eb5` |

Reconstrucția istorică rămâne blocată la G1. G4 și G6 sunt neevaluate. G0, G2, G3, G5, G7 și G8 sunt parțiale. Nu s-a stabilit un procent de echivalență. Rămân de verificat campaniile, restaurarea completă a lumii, mișcarea în afara traseelor măsurate, comportamentul creaturilor și înregistrarea inițială a generatorului CI, animațiile și modelele originale, funcționarea pe Windows nativ și ieșirea audio fizică. Reperul este specific BW, iar modurile CI din probe modifică terenul. Căderea la ieșirea dintr-un test Qt cu dialoguri izolate nu s-a mai produs după schimbarea conexiunilor. Cauza blocării inițiale a stației rămâne nedemonstrată.
