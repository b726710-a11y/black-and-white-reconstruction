#!/usr/bin/bash
# Runs only in the private Wine namespace. No host paths in the prefix.
set -eu
case "$1" in
    bw120) exe='runblack.exe' ;;
    ci) exe='CreatureIsle\CreatureIsle.exe' ;;
    *) exit 2 ;;
esac
mkdir -p /var/cache/fontconfig
wineserver -p3
if [[ ! -s "$WINEPREFIX/user.reg" || ! -s "$WINEPREFIX/system.reg" ]]; then
    if [[ -e "$WINEPREFIX/.eden-1" ]]; then
        echo "Registrul Wine este incomplet. Verifică rezerva profilului." >&2
        exit 1
    fi
    timeout -k 2s 45s wineboot -u
fi

game='C:\Program Files\Lionhead Studios Ltd\Black & White'
key='HKCU\Software\Lionhead Studios Ltd\Black & White'
setup="$key\BWSetup"
guid='{E51B4CD9-A0A6-4324-B26A-31B3F2DE26CE}'
package="HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\\$guid"
info="C:\Program Files\InstallShield Installation Information\\$guid"
uninstall='RunDll32 C:\PROGRA~1\COMMON~1\INSTAL~1\engine\6\INTEL3~1\Ctor.dll,LaunchSetup "'"$info"'\setup.exe" '

set_value() {
    timeout -k 2s 12s wine reg add "$1" /v "$2" /t "$3" /d "$4" /reg:32 /f >/dev/null
}

# Keep first-run graphics choices separate from the player's subsequent options.
if [[ ! -e "$WINEPREFIX/.eden-1" ]]; then
    set_value "$key" GameDir REG_SZ "$game"
    set_value "$key" GameVersion REG_DWORD 120
    set_value "$key" CIGameVersion REG_DWORD 123
    set_value "$key" UninstallString REG_SZ "$uninstall"
    set_value "$package" DisplayName REG_SZ 'Black and White'
    set_value "$package" UninstallString REG_SZ "$uninstall"
    set_value "$package" LogFile REG_SZ "$info\setup.ilg"
    set_value "$setup" UseInternetWeatherSystem REG_DWORD 0
    set_value "$setup" ScreenW REG_DWORD 1024
    set_value "$setup" ScreenH REG_DWORD 768
    set_value "$setup" ScreenD REG_DWORD 32
    set_value "$setup" FullScreen REG_DWORD 1
    set_value 'HKCU\Software\Wine\Drives' 'd:' REG_SZ cdrom
    timeout 12s wine reg add "$key\LHMultiplayer" /f >/dev/null
fi
ln -sfnT /media/disc "$WINEPREFIX/dosdevices/d:"
ln -sfnT /media/optical.iso "$WINEPREFIX/dosdevices/d::"
parent="$WINEPREFIX/drive_c/Program Files/Lionhead Studios Ltd"
mkdir -p "$parent"
ln -sfnT /media/game "$parent/Black & White"
cd "$parent/Black & White"
if [[ "$1" == ci ]]; then cd CreatureIsle; fi
test -w .
test -w /media/game/Profiles
echo "Wine ready $1"
result=0
options=()
case "${2:-}" in
    skirmish) options+=(/SKIRMISH) ;;
    "") ;;
    *) exit 2 ;;
esac
wine explorer /desktop=Eden,1024x768 "$game\\$exe" "${options[@]}" || result=$?
timeout -k 2s 16s wineserver -w || true
if [[ -s "$WINEPREFIX/user.reg" && -s "$WINEPREFIX/system.reg" ]] &&
    grep -Fq '"GameDir"=' "$WINEPREFIX/user.reg"; then
    touch "$WINEPREFIX/.eden-1"
fi
echo "Wine exit $result"
exit "$result"
