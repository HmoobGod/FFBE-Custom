# Stage149 packaged worker tests

Run the included host harness against the retained original and reviewed candidate APKs.

```bash
bash run-apk.sh /path/to/unsigned9095.apk /path/to/FFBE-Custom-9096-CRI-Offline-UNSIGNED.apk
```

The launcher extracts the two primary DEX files and candidate classes7.dex into temporary storage. It translates the 16 actual CRI filesystem classes in each build, the candidate resource adapter, and exact candidate openCri149, bundledSummon140, and SummonResource137.relative method bodies. All run under JVM bytecode verification. Synthetic Android scheduling, Context, APK asset I/O, the gameplay admission gate, renderer rejection, and the native diagnostic notification replace Android-only boundaries. The fixture's AssetManager reads the authentic seven APK members. The independent renderer test supplies a rejected result for a four-byte invalid PNG and checks the candidate called the renderer boundary and refused publication. Android image decoding itself needs separate testing.

Filesystem tests use real regular files, hard links and range reads. A SecurityManager denies DNS and socket access. The known original worker propagates the denial. A thrown Java IOException inside the worker's existing error path is expected for the blocked gameplay gate and invalid destination. The launcher exits unsuccessfully on a failed assertion. Host success does not establish real Android gameplay or JNI/gate behavior.

Dependencies used here were Java 21, GCC, Python 3, rg, unzip, baksmali/smali 2.5.2 (Debian package), Eclipse compiler and dex-tools v2.4. Set WORKER_SMALI_CLASSPATH, WORKER_DEX2JAR_CLASSPATH and WORKER_ECJ_JAR if installed outside the configured paths. The upstream dex-tools-v2.4.zip used here has SHA-256 ee7c45eb3c1d2474a6145d8d447e651a736a22d9664b6d3d3be5a5a817dda23a. No APKs or translated game bytecode are included in this script bundle.
