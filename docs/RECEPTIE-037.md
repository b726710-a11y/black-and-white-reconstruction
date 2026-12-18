# Recepție locală 037 · 18 decembrie 2026

Sursa compilată din clonă curată este `9ded03fa1ad0bc7a9cd9b4ebd42e9a9abc3b4b99`. Motorul C++ și clientul Godot 4.8 folosesc date locale pregătite. [Folosirea versiunii](SESIUNE-NATIVA.md) și [comenzile de reluare](NEXT-SESSION.md) includ importul separat și revenirea.

## Black & White 1.20

| Probă | Rezultat |
| --- | --- |
| Lansator | Lista de lângă Lume păstrează implicit cele două replici, cu oprire la pasul 304. Alegerea a trei duce la 308. Cele patru duc la 326, script 185, PC 45634, cererea de viteză a primului ascultător. Varianta cu patru a executat 44.523 instrucțiuni fără selecție. Identitățile celor trei lumi sunt distincte. |
| Sunet | La 304 începe 4414, iar la 308 intră și 4413. Al doilea canal folosește eșantionul 59 cu 36.351 cadre PCM16 mono la 22.050 Hz. Putem relua inclusiv când un singur canal este la ultimul cadru. Pentru cele două replici suprapuse am ales local jumătate din amplitudine pe fiecare canal pentru a evita saturația. Volumul original rămâne de măsurat. |
| Salvare | În lansator la pasul 180, prima replică s-a salvat la cadrul 55.424 și după încărcare a avansat la 57.599. La 312 am salvat perechea 16.513 și 8.320. După F9 s-au înregistrat 18.688 și 10.495. Ambele au terminat până la 326. Separat, jurnalul cu pozițiile controlate 17.641 și 8.821 la 312 a reprodus continuarea și a respins alterările. Jurnalele cu două și trei replici din 035 și 036 păstrează formatul anterior. |
| Gesturi | 591 și 592 au verificat 147 răspunsuri, inclusiv 96 și 19 interogări pentru gestul 207. Primul răspuns pozitiv a venit la 326 în ambele. Durata gestului 210 rămâne necunoscută. Proba sintetică cu 32 de predări între sarcini a încheiat 6.562 de instrucțiuni la 184. |
| Editor | Am verificat alternarea hărții, marcajul și obiectivul de două selecții, păstrarea progresului și revenirea în clientul exportat. Obiectivul creat de autor este independent de tutorial. |

## Creature Isle

| Probă | Rezultat |
| --- | --- |
| Scenă calibrată | Scriptul 313 înscrie tratarea interioară, pornește 310 și așteaptă. Scriptul 166 ajunge la conversia de la PC 48665 la pasul 16. Motorul a executat 5.698 instrucțiuni. Urma instrumentată se potrivește cu 3.059 operații din 167, inclusiv 197 din 272 la pasul 16. |
| Salvare | Am migrat oprirea din 036, am respins două înregistrări modificate și am verificat revenirea. În profilul separat, după F5 și F9, Tab trece de la creatura 112 prin două steaguri la casă, cu distanța 350. Rămân necesare două valori inițiale și o stare de laborator pentru forță. |

## Platforme și integritate

Au trecut 507 teste și un grup separat de 25 de verificări, 12 amprente de arhivă și 24 de comparații de timp. Fiecare kit extras are 71 de fișiere în lista verificată. Au trecut recuperarea, centrul, vizualizatorul, ambele hărți, reluările și transferurile în ambele sensuri cu lumile de bază. Am verificat și Linux spre Win64 prin Wine cu trei replici, respectiv Win64 prin Wine spre Linux cu patru. În BW pe Linux, mediana a 46 de intervale inițiale a fost 16,644 ms, maximul 57,975 ms. Cele 304 actualizări au avut mediana 359 µs. O salvare a durat 39.404 µs.

| Kit local | SHA-256 |
| --- | --- |
| Linux x64 | `40ba958e0f8b042078ff559b697880ccec69df23823df0202dea4fadbd42a914` |
| Windows x64 | `334113051ca0ee00ea1493446fc29ef6cb769f08d37c33ad684d765ad55d097a` |

Ecranul virtual și mixerul Dummy au permis verificarea programatică a imaginii și a semnalului. Lipsesc recepția fizică Windows și cea la difuzoare. G1 rămâne blocată la dependențele istorice. G4 și G6 sunt neevaluate. G0, G2, G3, G5, G7 și G8 sunt parțiale. Nu avem procent local de echivalență. Rămân deschise campaniile, restaurarea completă, animațiile și modelele originale, inițializarea autonomă a creaturii, extinderea editorului și sesiunile lungi.
