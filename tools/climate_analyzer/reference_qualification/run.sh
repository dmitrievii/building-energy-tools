#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
archive=${1:?Provide absolute path to Climate6.0.zip}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
unzip -p "$archive" Climate6.0/cc.jar > "$tmp/cc.jar"
echo "73b46a3f875cf9fde927d81aa7cb844cec03534cf0f8d48430d4f84807b35426  $tmp/cc.jar" | sha256sum -c -
javac -cp "$tmp/cc.jar" -d "$tmp" Oracle.java
java -Djava.awt.headless=true -cp "$tmp/cc.jar:$tmp" climate3.Oracle > reference.csv
java -Djava.awt.headless=true -cp "$tmp/cc.jar:$tmp" climate3.Oracle adapted > adapted.csv
python3 check.py
