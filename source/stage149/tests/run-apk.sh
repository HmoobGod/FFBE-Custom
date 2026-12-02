#!/usr/bin/env bash
set -euo pipefail
base=$(realpath "${1:?private parent APK}")
candidate=$(realpath "${2:?private candidate APK}")
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
unzip -p "$base" classes.dex > "$tmp/base.dex"
unzip -p "$candidate" classes.dex > "$tmp/candidate.dex"
unzip -p "$candidate" classes7.dex > "$tmp/bridge.dex"
bash translate.sh "$tmp/base.dex" "$tmp/b"
bash translate.sh "$tmp/candidate.dex" "$tmp/c"
python extract-bridge.py "$tmp/bridge.dex" "$tmp/bridge-classes"
java -cp "${WORKER_SMALI_CLASSPATH:-/workspace/.ffbe-toolchain/stage149/smali/usr/share/java/*}" org.jf.smali.Main assemble "$tmp/bridge-classes" -o "$tmp/jni-edge.dex"
java -cp "${WORKER_DEX2JAR_CLASSPATH:-/workspace/.ffbe-toolchain/stage149/dex-tools-v2.4/lib/*}" com.googlecode.dex2jar.tools.Dex2jarCmd -f -o "$tmp/jni-edge.jar" "$tmp/jni-edge.dex"
mkdir -p "$tmp/host" "$tmp/base-data" "$tmp/fix-data"
gcc -shared -fPIC callback.c -o "$tmp/libcallback.so"
java -jar "${WORKER_ECJ_JAR:-/workspace/.ffbe-toolchain/llvm/usr/share/java/eclipse-jdt-core-compiler-batch.jar}" \
    -proc:none -17 -nowarn -d "$tmp/host" src/WorkerHarness.java src/android/{system,os,content,content/res,util}/*.java \
    src/exacthost/com/exvius/local/BootstrapAdmissionGate.java src/hostfixture/ImageBoundary.java
jvm=(java -Xverify:all -Djava.security.manager=allow "-Dworker.test.callback=$tmp/libcallback.so")
"${jvm[@]}" -cp "$tmp/host:$tmp/b/worker.jar" WorkerHarness baseline "$tmp/base-data"
"${jvm[@]}" "-Dworker.test.apk=$candidate" -cp "$tmp/host:$tmp/c/worker.jar:$tmp/jni-edge.jar" WorkerHarness fixed "$tmp/fix-data"
sha256sum "$base" "$candidate" "$tmp/candidate.dex" "$tmp/bridge.dex"
