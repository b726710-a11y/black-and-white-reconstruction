.DATA

.SCRIPTS
SOURCE original.txt
begin script Difference
    PUSHF 42.5
    PUSHF 12.0
    SUBF
    POPF
    END

.AUTORUN
run script Difference
