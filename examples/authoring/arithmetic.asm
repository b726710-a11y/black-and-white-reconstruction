.DATA

.SCRIPTS
SOURCE arithmetic.txt

begin script arithmetic
    PUSHF 3.25
    PUSHF 4.5
    ADDF
    POPF
    END

.AUTORUN
run script arithmetic
