# Disc fizic în laboratorul Windows XP

Conectează o singură unitate CD/DVD la Fedora și introdu discul propriu. Așteaptă să fie gata. Închide în XP programele care folosesc unitatea D, apoi alege **Folosește discul fizic CD/DVD** din meniul lansatorului **Black and White Lab**. Din rădăcina proiectului poți folosi și comenzile următoare.

```bash
/usr/bin/python3 lab/launcher.py --disc physical
/usr/bin/python3 lab/launcher.py --status
```

Dacă laboratorul este oprit, prima comandă îl pornește numai după verificarea unității. Starea `physical` confirmă sursa conectată în QEMU. Verifică separat dacă Windows poate citi discul în My Computer. Înainte de deconectare, închide aplicațiile care citesc discul și alege **Scoate discul**. [Ghidul laboratorului](LABORATOR-XP.md) descrie celelalte opțiuni.

Lansatorul caută unitatea fizică numai la solicitarea explicită. Verifică în sysfs tipul optic, identitatea dispozitivului Linux `/dev/srN`, accesul de citire și starea tăvii. Nu acceptă o cale de dispozitiv de la utilizator. Conexiunea folosește unitatea CD virtuală în regim de citire. Dacă nu găsește o unitate pregătită sau există mai multe, verificarea inițială se oprește înainte de a contacta laboratorul.

La 15 decembrie 2026 nu exista hardware optic disponibil pentru acceptanță. Comanda `timeout 30s /usr/bin/python3 lab/test_lab.py -v` a verificat selectorul cu dispozitive simulate, meniurile KDE într-un director temporar și schimbarea imaginilor sintetice într-o instanță QEMU separată. Rămân de probat citirea unui CD fizic în XP, deconectarea și reconectarea, apoi pornirea fiecărui joc cu discul propriu.
