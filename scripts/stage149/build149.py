"""Build unsigned 9096 from the exact 9095 APK using Android Build Tools 36 and smali 2.5.2."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

PARENT = "590fc009e412e894edaecbc8cb4e965ddecfd564950e8106eb178fb3704b20df"
WORKER = "com/criware/filesystem/CriFsWebInstaller$d"
BRIDGE = "com/exvius/local/LocalGameBridge"
ROUTE = "com/exvius/local/CriResource149"
W, B, R = ["L" + s + ";" for s in (WORKER, BRIDGE, ROUTE)]
PARAM = "[Lcom/criware/filesystem/CriFsWebInstaller$AsyncTaskParam;"
CONN = "Ljava/net/HttpURLConnection;"
FILE = "Ljava/io/File;"
TEXT = "Ljava/lang/String;"


def digest(b):
    return hashlib.sha256(b).hexdigest()


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def section(text, start, end, replacement):
    """The caller pins the complete input class before editing."""
    a = text.index(start)
    b = text.index(end, a)
    return text[:a] + replacement + text[b:]


def edit_worker(original):
    require(digest(original.encode()) == "17d94e596afa812957fd784723cbd6fc27f9fd14cda2c40013ebec474b9b1f8d",
            "Unexpected original CRI worker or baksmali formatting")
    before, setup = original.split(".method private f()Z", 1)
    # Native protocol checks and .tmp creation precede this block. Keep the
    # original IOException path around construction of the local transport.
    setup = section(setup, "    :try_start_1\n", "    .line 6\n", f"""
    :try_start_1
    const/4 v3, 1
    iget-object v1, p0, {W}->d:{TEXT}
    iget-object v2, p0, {W}->e:{TEXT}
    invoke-static {{v1, v2}}, {R}->sourceURL({TEXT}{TEXT})Ljava/net/URL;
    move-result-object v1
""")
    setup = section(setup, "    .line 7\n", "    :try_end_88\n", f"""
    iget-object v2, p0, {W}->e:{TEXT}
    invoke-static {{v1, v2}}, {B}->openCri149(Ljava/net/URL;{TEXT}){CONN}
    move-result-object v1
    iput-object v1, p0, {W}->a:{CONN}
""")
    setup = section(setup, "    :goto_88\n", "    :try_start_106\n", "")
    setup = section(setup, "    :cond_162\n", "    :cond_16b\n", "    :cond_162\n    :try_start_164\n")
    # File cleanup is permitted only after a validated local connection exists.
    cleanup = f"    iget-object v0, p0, {W}->f:{FILE}"
    before = before.replace(cleanup, f"    iget-object v0, p0, {W}->a:{CONN}\n"
                            "    if-eqz v0, :cond_1c\n" + cleanup, 1)
    # Publish only a complete matching resource and use the original LOCALFS
    # terminal path on a collision or failure. Do not ignore rename results.
    prefix, before = before.split("    :cond_aa\n", 1)
    before = section(before, "    invoke-virtual {v2}, Ljava/io/File;->exists()Z\n",
                     "    .line 34\n", f"""    iget-object v3, p0, {W}->f:{FILE}
    iget-object v4, p0, {W}->a:{CONN}
    invoke-static {{v4, v3, v2}}, {R}->publish({CONN}{FILE}{FILE})Z
    move-result v2
    if-nez v2, :published_149
    sget-object v2, Lcom/criware/filesystem/CriFsWebInstaller$Error;->CRIFSWEBINSTALLER_ERROR_LOCALFS:Lcom/criware/filesystem/CriFsWebInstaller$Error;
    invoke-direct {{p0, v2, v1}}, {W}->a(Lcom/criware/filesystem/CriFsWebInstaller$Error;I)V
    goto :goto_7e
    :published_149
    :try_end_c7
""" + before[before.index("    .catch Ljava/lang/NullPointerException; {:try_start_84 .. :try_end_c7}"):before.index("    .line 34\n", before.index("    :try_end_c7\n"))])
    signature = f".method protected varargs b({PARAM})Ljava/lang/Boolean;"
    wrapper = f"""{signature}
    .locals 2
    const/4 v0, 0
    aget-object v0, p1, v0
    iget-object v0, v0, Lcom/criware/filesystem/CriFsWebInstaller$AsyncTaskParam;->param_dst_path:{TEXT}
    invoke-static {{v0}}, {R}->transferLock({TEXT})Ljava/lang/Object;
    move-result-object v0
    monitor-enter v0
    :begin
    invoke-direct {{p0, p1}}, {W}->transfer149({PARAM})Ljava/lang/Boolean;
    move-result-object v1
    :end
    .catchall {{:begin .. :end}} :cleanup
    monitor-exit v0
    return-object v1
    :cleanup
    move-exception v1
    monitor-exit v0
    throw v1
.end method

.method private transfer149({PARAM})Ljava/lang/Boolean;"""
    return prefix + "    :cond_aa\n" + before + ".method private f()Z" + setup.replace(signature, wrapper)


def edit_bridge(original):
    require(digest(original.encode()) == "e24bf5070c3e967478009d5ff5eed60ca9ba2cfdd7825fa152d983a8ef8b6988",
            "Unexpected original local bridge or baksmali formatting")
    return original + f"""
.method public static openCri149(Ljava/net/URL;{TEXT}){CONN}
    .locals 3
    :gate
    invoke-static {{}}, Lcom/exvius/local/BootstrapAdmissionGate;->requireGameplayAdmission()V
    :gate_end
    .catch Ljava/lang/IllegalStateException; {{:gate .. :gate_end}} :closed
    sget-object v0, {B}->context:Landroid/content/Context;
    if-eqz v0, :unavailable
    invoke-virtual {{v0}}, Landroid/content/Context;->getFilesDir(){FILE}
    move-result-object v0
    invoke-static {{p0, p1, v0}}, {R}->resourcePath(Ljava/net/URL;{TEXT}{FILE}){TEXT}
    move-result-object v1
    invoke-static {{v1}}, {B}->bundledSummon140({TEXT})[B
    move-result-object v2
    if-nez v2, :ordinary
    invoke-static {{v1}}, Lcom/exvius/local/SummonResource137;->relative({TEXT}){TEXT}
    move-result-object v1
    if-eqz v1, :open
    invoke-static {{v1}}, {B}->materializedPath({TEXT}){TEXT}
    move-result-object v1
    goto :open
    :ordinary
    const/4 v1, 0
    :open
    invoke-static {{p0, p1, v0, v2, v1}}, {R}->open(Ljava/net/URL;{TEXT}{FILE}[B{TEXT}){CONN}
    move-result-object v0
    return-object v0
    :closed
    move-exception v0
    :unavailable
    new-instance v0, Ljava/io/IOException;
    const-string v1, "Offline resource context unavailable"
    invoke-direct {{v0, v1}}, Ljava/io/IOException;-><init>({TEXT})V
    throw v0
.end method
"""


def build(a, work):
    require(digest(a.parent.read_bytes()) == PARENT, "Wrong unsigned 9095")
    cp = a.smali_classpath
    def smali(task, *args):
        main = "org.jf.baksmali.Main" if task == "d" else "org.jf.smali.Main"
        subprocess.run(["java", "-cp", cp, main, task, "-j", "1", *args], check=True)
    def run(*args):
        subprocess.run(list(args), check=True)
    from manifest_parser import manifest  # verified Stage147 module
    root = Path(__file__).resolve().parent
    src = a.java_source or root.parents[1] / "source/stage149/com/exvius/local/CriResource149.java"
    (work / "compiled").mkdir()
    (work / "adapter").mkdir()
    run("java", "-jar", a.ecj, "-proc:none", "-1.8", "-cp", a.android_jar,
        "-d", work / "compiled", src)
    run(a.sdk / "d8", "--min-api", "24", "--lib", a.android_jar, "--output", work / "adapter",
        *sorted((work / "compiled").rglob("*.class")))
    smali("d", work / "adapter/classes.dex", "-o", work / "helper")
    replacements = {}
    with zipfile.ZipFile(a.parent) as parent:
        require(parent.testzip() is None and len(set(parent.namelist())) == len(parent.namelist()) == 3611,
                "9095 inventory mismatch")
        for name, cls, editor in [("classes.dex", WORKER, edit_worker), ("classes7.dex", BRIDGE, edit_bridge)]:
            dex = work / name
            dex.write_bytes(parent.read(name))
            tree = work / (name + "-src")
            smali("d", dex, "-o", tree)
            target = tree / (cls + ".smali")
            target.write_text(editor(target.read_text()))
            if cls == BRIDGE:
                for p in (work / "helper").rglob("*.smali"):
                    dest = tree / p.relative_to(work / "helper")
                    require(not dest.exists(), "Duplicate adapter class")
                    shutil.copyfile(p, dest)
            rebuilt = work / ("fixed-" + name)
            smali("a", tree, "-o", rebuilt)
            replacements[name] = rebuilt.read_bytes()
        m = parent.read("AndroidManifest.xml")
        strings, _, attrs = manifest(m)
        vc, = (x for x in attrs if x[:3] == (0, "manifest", "versionCode"))
        require(vc[4:6] == (16, 9095), "Unexpected version")
        require(not any(x[1].startswith("uses-permission") and x[2] == "name" and
                        x[4] == 3 and strings[x[5]] == "android.permission.INTERNET" for x in attrs),
                "Unexpected INTERNET permission")
        pos = vc[6]
        replacements["AndroidManifest.xml"] = m[:pos] + (9096).to_bytes(4, "little") + m[pos+4:]
        raw = work / "raw.apk"
        with zipfile.ZipFile(raw, "w") as out:
            out.comment = parent.comment
            for info in parent.infolist():
                data = replacements[info.filename] if info.filename in replacements else parent.read(info)
                out.writestr(copy.copy(info), data)
        final = work / "aligned.apk"
        run(a.sdk / "zipalign", "4", raw, final)
        run(a.sdk / "zipalign", "-c", "4", final)
        with zipfile.ZipFile(final) as out:
            require(out.testzip() is None and parent.namelist() == out.namelist(), "Output inventory mismatch")
            for info in parent.infolist():
                n = info.filename
                require(info.compress_type == out.getinfo(n).compress_type, "Compression changed")
                require(out.read(n) == (replacements[n] if n in replacements else parent.read(n)), n)
        # A reader can only observe a complete APK. Concurrent builds never overwrite a result.
        with tempfile.TemporaryDirectory(dir=a.output.parent) as staging:
            staged = Path(staging) / "candidate.apk"
            shutil.copyfile(final, staged)
            os.link(staged, a.output)
    print(json.dumps({"input_sha256": PARENT, "output_sha256": digest(a.output.read_bytes()),
                      "version": 9096, "bytes": a.output.stat().st_size,
                      "members": 3611, "unchanged": 3608, "changed_sha256":
                          {k: digest(v) for k,v in replacements.items()}}, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["parent", "output", "sdk", "android-jar", "ecj", "stage147"]:
        p.add_argument("--" + name, required=True, type=Path)
    p.add_argument("--smali-classpath", required=True, help="baksmali/smali 2.5.2 and dependencies")
    p.add_argument("--java-source", type=Path)
    p.add_argument("--work", type=Path, help="new directory to retain intermediate files")
    a = p.parse_args()
    import sys
    parser_file = a.stage147 / "manifest_parser.py"
    require(digest(parser_file.read_bytes()) == "1ff8e6c3f9f60bafe28cb1d098a847132c5c66cfb2ab8b1c20670e76c7fcd7b2", "Wrong Stage147 manifest parser")
    sys.path.insert(0, str(a.stage147.resolve()))
    if a.work:
        a.work.mkdir()
        build(a, a.work)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            build(a, Path(tmp))
