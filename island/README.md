# Insula izvoarelor 1.1.1

Joc scurt de grădinărit pentru Fedora x86_64. Ai nevoie de SDL3, libepoxy, Cairo, OpenGL 3.3 și un afișaj grafic. Editorul opțional folosește Python 3.11+ și PySide6. Jocul funcționează offline.

După despachetare, deschide un terminal în directorul cu executabilul. Alege una dintre comenzile de mai jos.

    ./insula
    ./insula --livada provocari/seceta.livada
    python3 -I editor.py

Încearcă **O singură sămânță** în editor și apasă **Joacă în 3D**. În joc apasă pe **+** pentru a planta, pe picătură pentru a uda și pe măr pentru a culege. Poți folosi și tastele **1–6**. Lasă moara să refacă rezerva dacă rămâi fără apă.

Rotește camera cu butonul drept și apropie cu rotița. **R** revine la vederea inițială. **Spațiu** pune pauză, **F1** deschide ajutorul, **F5** salvează în joc și **F9** încarcă. Cu **N** și **Enter** începi o rundă nouă. Jocul salvează automat când îl închizi normal. Dacă o salvare automată deteriorată a fost păstrată pentru recuperare, jocul încearcă ultima salvare manuală și reface salvarea automată la ieșire. Dacă apare un avertisment că salvarea automată este oprită, folosește F5.

În editor, **Ctrl+S** păstrează regulile într-un fișier `.livada` pe care îl poți da unui prieten. El îl deschide cu **Ctrl+O** și apasă **F5** pentru a juca. Fiecare combinație de reguli și profil are propria salvare. Numele fișierului poate fi schimbat.

Toate cele patru provocări folosesc aceeași scenă originală. Jocul nu include sunet sau campanii comerciale.
