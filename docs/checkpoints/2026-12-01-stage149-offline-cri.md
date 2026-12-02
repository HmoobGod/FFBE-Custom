# Stage149 · offline CRIWARE installer, unsigned 9096

Package `com.exvius.offline.test`, versionCode 9096, 78,312,591 bytes. Unsigned APK SHA-256 `dc367060c7f19fa6ba1e0decf87cd712a30e902289717faec3ff27a99de542bc`. Three independent build directories produced this digest. The owner-local signing preflight passed with the Stage147 SDK 36 signer. The owner’s tablet still runs 9095.

## What changed

Two Android AsyncTasks reached the Java CRI HTTPS connection and died with a network-permission exception 10 ms before the retained process exit. The record contains five matching FFBE crash events. It omits the requested filenames. The Stage147 native queue hook and legacy-installer selector were already present when the Java path ran. The exact ARM64 library exports three `CriFileInstaller::addLoadFile` overloads at relative addresses `0x1f0942c`, `0x1f094dc` and `0x1f098a4`. That evidence justified fixing the downstream Java worker. [Crash evidence](2026-12-01-stage149-crifs-evidence.md)

The worker obtains its data locally after the existing gameplay admission check. The seven packaged banners use the existing length and SHA-256 checks. Other recognized Summon images use the Stage143 image validator. Other supported revision-13 resource keys resolve to regular files at their original installed paths or in the installed overlay, client files and marquee mappings. The native fallback that passes the same absolute source and destination needs an independent source or validated image. An absent resource returns CRI’s HTTP error (404). A resumed transfer must match the source, including previously written bytes. Two requests for the same destination serialize, and publication preserves an occupied, differing destination. The original CRI status API reports completion and errors. [Adapter](../../source/stage149/com/exvius/local/CriResource149.java) · [Build and worker integration](../../scripts/stage149/build149.py)

Upstream v0.1.93 (`34d9971`) already redirected several Android download paths and used the native legacy selector. Its transport rewrite does not cover this Java worker. Stage149 reuses the project’s admitted resource lookup and community package layout. Upstream also documented incomplete data installation in v0.1.35 and a Season 2 filter failure. Existing account and pack data stay in place for this trial. [Upstream transport](https://github.com/Elvlin/exvius-offline/blob/34d997151f8c5cd7c66c8b66bf9efc045f18ba25/source/exvius/android_offline.py) · [Native queue](https://github.com/Elvlin/exvius-offline/blob/34d997151f8c5cd7c66c8b66bf9efc045f18ba25/source/exvius/android_test.js#L237-L264) · [Installer timing](https://github.com/Elvlin/exvius-offline/issues/142) · [Season filter](https://github.com/Elvlin/exvius-offline/issues/108)

## Verification

| Check | Result |
| --- | --- |
| Reassembled 9095 | Parts 01, 02 and 03 produced 78,223,755 bytes, SHA-256 `590fc009e412e894edaecbc8cb4e965ddecfd564950e8106eb178fb3704b20df` |
| Stage147 workspace | ZIP SHA-256 `74606ae44a98000ac0758b4076e771bd647eb205a000aa35ce1a5836aef73f52`. All 20 entries in its hash index matched |
| Packaged CRI worker | Original translated DEX propagated the denied network operation. The final 9096 translated DEX passed 17 groups with zero DNS or socket calls. Cases included the real packaged banner bytes, rejected or unavailable sources, closed admission, resume, destination collision, public Copy/Update and same-target concurrent transfers |
| Native and host regressions | 23 battle lifecycle tests, 10 hook-wrapper tests and 19 Stage148 diagnostics passed. The existing isolated ARM64 fixture passed 90 emulated cases |
| Package integrity | All 3,611 members retained their order and compression. 3,608 retained identical contents. Only classes.dex, classes7.dex and the manifest changed. Both updated DEX checksums passed. All 476 stored files aligned, all 19 Chaquopy asset hashes matched, and all seven banner PNGs fully decoded |
| Offline and signing | Android Build Tools verified the package name, versionCode and absence of INTERNET permission. The existing signer verified the input was unsigned. Permanent signing remains owner-local |

The worker harness substitutes Android scheduling, the admission decision, the image-decoder boundary and the native callback. The seven bundled files were read through the candidate’s hash verifier. The filesystem, concurrency and network-denial checks ran on the host. ADB listed no device. Actual ART/JNI execution, this tablet’s resource key, Summon entry, 3× battle completion and zero NRG remain open. [Packaged regression harness](../../source/stage149/tests/README.md)

For the device trial, sign this exact candidate with the existing owner key and install as an in-place update. Confirm the populated account resumes. Tap Summon once and record whether the banner list opens. If it closes or shows a resource error, retain the matching process exit and CRI status before another attempt. If Summon opens, compare 1× and 3× on the same battle, verify return from results and restart, and record NRG before and after a stage with a known cost.
