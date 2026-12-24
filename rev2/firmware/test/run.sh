#!/bin/sh
# Pin map against the netlist, then the core tests. Nothing here needs hardware.
set -e
cd "$(dirname "$0")/.."
python3 tools/gen_pins.py --check
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
c++ -std=c++17 -O1 -Wall -Wextra -fsanitize=address,undefined -Ilib/core lib/core/core.cpp test/host_test.cpp -o "$T/t"
"$T/t"
