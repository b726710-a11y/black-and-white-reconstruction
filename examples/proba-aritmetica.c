/* Exemplu sintetic. Intrarea este un întreg cu semn pe 32 de biți. */
int triple_limited(int value)
{
    if (value < -20)
        return -60;
    if (value > 20)
        return 60;
    return value * 3;
}
