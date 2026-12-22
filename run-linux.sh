#!/bin/sh
# Starts Printer Tools. Run scripts/install-linux.sh once before the first start.
cd "$(dirname "$(readlink -f "$0")")" && exec python3 -m printer_tools
