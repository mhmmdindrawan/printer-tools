#!/bin/sh
# Builds dist/printer-tools_<version>_all.deb for Ubuntu, Lubuntu and Debian. Needs only dpkg-deb.
set -e
cd "$(dirname "$(dirname "$(readlink -f "$0")")")"
version="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' printer_tools/__init__.py)"
root="$(mktemp -d)"
trap 'rm -rf "$root"' EXIT
chmod 755 "$root"

install -d "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/applications" "$root/usr/lib/printer-tools/printer_tools"
install -m 644 printer_tools/*.py "$root/usr/lib/printer-tools/printer_tools/"
install -D -m 644 README.md "$root/usr/share/doc/printer-tools/README.md"

cat > "$root/usr/bin/printer-tools" <<'EOF'
#!/usr/bin/python3
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, "/usr/lib/printer-tools")
from printer_tools.app import main

main()
EOF
chmod 755 "$root/usr/bin/printer-tools"

cat > "$root/usr/share/applications/printer-tools.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Printer Tools
Comment=Configure thermal receipt printers
Exec=printer-tools
Icon=printer
Terminal=false
Categories=Utility;
EOF
chmod 644 "$root/usr/share/applications/printer-tools.desktop"

cat > "$root/DEBIAN/control" <<EOF
Package: printer-tools
Version: $version
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-tk, python3-serial
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Maintainer: MUHAMMAD INDRAWAN <94729212+mhmmdindrawan@users.noreply.github.com>
Homepage: https://github.com/mhmmdindrawan/printer-tools
Description: Configuration tool for thermal receipt printers
 Changes the settings of 58 mm and 80 mm thermal printers over USB,
 serial/bluetooth and Ethernet.
EOF

mkdir -p dist
# xz also works on older releases, unlike Ubuntu's default zstd.
dpkg-deb --root-owner-group -Zxz --build "$root" "dist/printer-tools_${version}_all.deb"
