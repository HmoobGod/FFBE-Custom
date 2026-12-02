"""Prepare only the executed bridge methods from the candidate secondary DEX for JVM translation."""
from pathlib import Path
import re
import subprocess
import os
import sys

dex, output = map(Path, sys.argv[1:])
base = 'com/exvius/local/'
names = {'LocalGameBridge': ('openCri149', 'bundledSummon140'), 'SummonResource137': ('relative',)}
classes = [base + name for name in (*names, 'CriResource149')]
descriptor = ','.join('L' + cls + ';' for cls in classes)
cp = os.getenv('WORKER_SMALI_CLASSPATH','/workspace/.ffbe-toolchain/stage149/smali/usr/share/java/*')
subprocess.run(['java','-cp',cp,'org.jf.baksmali.Main','d','--classes',descriptor,'-o',str(output),str(dex)],check=True)
for name, desired in names.items():
    path=output/(base+name+'.smali')
    body=path.read_text()
    prefix=f'.class public final L{base}{name};\n.super Ljava/lang/Object;\n'
    if name=='LocalGameBridge':
        assert '.field private static context:Landroid/content/Context;' in body
        prefix+='\n.field private static context:Landroid/content/Context;\n'
        prefix+=("""
.method public static materializedPath(Ljava/lang/String;)Ljava/lang/String;
    .locals 1
    invoke-static {p0}, Lhostfixture/ImageBoundary;->materializedPath(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    return-object v0
.end method
""")
    methods=[]
    for n in desired:
        hits=re.findall(r'^\.method [^\n]* '+n+r'\([^\n]*\n[\s\S]*?^\.end method$',body,re.M)
        assert len(hits)==1,n
        methods.append(hits[0])
    path.write_text(prefix+'\n'+'\n\n'.join(methods)+'\n')
