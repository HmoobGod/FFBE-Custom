#!/usr/bin/env bash
set -euo pipefail
origin=$1
target=$2
mkdir -p "$target"
dexcp="${WORKER_SMALI_CLASSPATH:-/workspace/.ffbe-toolchain/stage149/smali/usr/share/java/*}"
java -cp "$dexcp" org.jf.baksmali.Main list classes "$origin" | rg '^Lcom/criware/filesystem/' > "$target/types"
list=$(paste -sd, "$target/types")
java -cp "$dexcp" org.jf.baksmali.Main disassemble --classes "$list" -o "$target/smali" "$origin"
java -cp "$dexcp" org.jf.smali.Main assemble "$target/smali" -o "$target/worker.dex"
java -cp "${WORKER_DEX2JAR_CLASSPATH:-/workspace/.ffbe-toolchain/stage149/dex-tools-v2.4/lib/*}" com.googlecode.dex2jar.tools.Dex2jarCmd --force -o "$target/worker.jar" "$target/worker.dex"
