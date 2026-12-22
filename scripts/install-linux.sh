#!/bin/sh
# Prepares Ubuntu, Lubuntu and other Debian-based systems. Run it as your normal user, not with sudo.
set -e
if [ "$(id -u)" = 0 ]; then
    echo "Run this script as your normal user; it asks for sudo when needed." >&2
    exit 1
fi
folder="$(dirname "$(dirname "$(readlink -f "$0")")")"

sudo apt-get update
sudo apt-get install -y python3 python3-tk python3-serial
# lp: USB printers (/dev/usb/lp*). dialout: serial and bluetooth ports.
sudo usermod -aG lp,dialout "$(id -un)"
chmod +x "$folder/run-linux.sh"

menu="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$menu"
cat > "$menu/printer-tools.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Printer Tools
Comment=Configure thermal receipt printers
Exec="$folder/run-linux.sh"
Icon=printer
Terminal=false
Categories=Utility;
EOF
echo "Done. Log out and log in again once, then start Printer Tools from the menu or with ./run-linux.sh"
