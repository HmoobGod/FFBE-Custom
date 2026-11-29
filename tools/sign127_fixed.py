#!/usr/bin/env python3
"""Exact native-test candidate preflight and owner-local signing. No device writes."""
import argparse, hashlib, json, os, pathlib, re, struct, subprocess, tempfile, zipfile, shutil
P=pathlib.Path
APK_SHA='9afbac5388ab2a59b07bfec1c9fb8ad40820f4ac09d186f276e17665f48c388b'
JAR_SHA='3716d9311e55d2b0918a2fd9d54ba9e406c5f6abeea700b287f11259bc163dec'
CERT='f8be4d016081278f120faa30d80218da9c3edc52b538cfcaddb1bf0d82977654'
NATIVE='b109c95baf642aa29661dc44a3ac47150fbd7c86483666ed59960242b321c220'
DEX='014d910828724d587ba0b296f06429f5c4946fada6f38e2ae084cae73af5a6c1'
MANIFEST='8fce5a30446ea87eead6300f52e4d64f0c3214dd1284c96ffe137bb3895a7d6a'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def h(b):return hashlib.sha256(b).hexdigest()
def inventory(p):
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None and len(z.namelist())==3604 and len(set(z.namelist()))==3604,'APK inventory mismatch')
        return [(i.filename,i.compress_type,i.file_size,h(z.read(i))) for i in z.infolist()]
def run(args,**kwargs):return subprocess.run([str(a) for a in args],**kwargs)
def capture(args):return run(args,check=True,capture_output=True,text=True).stdout
def alignment(p):
    with zipfile.ZipFile(p) as z, p.open('rb') as f:
        for i in z.infolist():
            if i.compress_type != zipfile.ZIP_STORED or i.is_dir(): continue
            f.seek(i.header_offset)
            b=f.read(30)
            require(len(b)==30 and b[:4]==b'PK\x03\x04','Invalid local ZIP header')
            n,e=struct.unpack_from('<HH',b,26)
            require((i.header_offset+30+n+e)%4==0,'Stored ZIP entry not 4-byte aligned: '+i.filename)
    return True

def preflight(a):
    require(sha(a.apk)==APK_SHA,'Wrong Stage126 input APK')
    require(sha(a.jar)==JAR_SHA,'Wrong SDK36 signer JAR')
    rows=inventory(a.apk);d={n:s for n,_,_,s in rows}
    require(d['lib/arm64-v8a/libgame.so']==NATIVE and d['classes7.dex']==DEX and d['AndroidManifest.xml']==MANIFEST,'Pinned member mismatch')
    alignment(a.apk)
    print('Signer:',capture([a.java,'-jar',a.jar,'version']).strip(),flush=True)
    unsigned=run([a.java,'-jar',a.jar,'verify',a.apk],capture_output=True,text=True)
    require(unsigned.returncode!=0 and 'DOES NOT VERIFY' in unsigned.stdout+unsigned.stderr,'Expected unsigned APK; signer error or unexpected signature')
    # The exact APK and manifest hashes bind the previously verified SDK36 inspection.
    align={};nonelf=[]
    with zipfile.ZipFile(a.apk) as z:
        for n in z.namelist():
            if not(n.startswith('lib/') and n.endswith('.so')):continue
            b=z.read(n)
            if b[:6]!=b'\x7fELF\x02\x01':nonelf.append(n);continue
            require(struct.unpack_from('<H',b,18)[0]==183,'Unexpected ELF machine')
            o=struct.unpack_from('<Q',b,32)[0];s,c=struct.unpack_from('<HH',b,54)
            require(s>=56 and o+c*s<=len(b),'ELF header bounds')
            v=[struct.unpack_from('<Q',b,o+i*s+48)[0] for i in range(c) if struct.unpack_from('<I',b,o+i*s)[0]==1]
            require(v and min(v)>=4096,'Unexpected PT_LOAD alignment');align[n]=min(v)
    require(set(nonelf)=={'lib/arm64-v8a/libexviustest.config.so','lib/arm64-v8a/libexviustest.js.so'},'Unexpected non-ELF payload')
    return rows,{'input_sha256':APK_SHA,'entries':len(rows),'package':'com.exvius.offline.test','versionCode':9089,'native_min_load_alignment':align,'non_elf_companion_payloads':nonelf,'recommended_native_trial_page_size':4096,'runtime_tested':False}
def verify_signed(a,p,rows):
    s=capture([a.java,'-jar',a.jar,'verify','--verbose','--print-certs',p]);require(re.search(r'(?m)^Verified using v2 scheme .*: true\s*$',s) and re.search(r'(?m)^Verified using v3 scheme .*: true\s*$',s),'Signature schemes missing')
    certs=re.findall(r'(?mi)^Signer #\d+ certificate SHA-256 digest: ([a-f0-9]{64})\s*$',s);require([c.lower() for c in certs]==[CERT],'Wrong permanent certificate')
    require(inventory(p)==rows,'Signed APK entry content/order/compression changed')
    alignment(p)
    return {'signed_sha256':sha(p),'certificate_sha256':CERT,'entries':len(rows),'v2':True,'v3':True,'alignment_4':True}
def main():
    here=P(__file__).resolve().parent
    p=argparse.ArgumentParser()
    p.add_argument('--apk',type=P,default=here/'FFBE-Custom-9089-Zero-NRG-Stage126-UNSIGNED.apk')
    p.add_argument('--jar',type=P,default=P(r'E:\Downloads\FFBE-SigningTools\lib\apksigner.jar'))
    p.add_argument('--java',default='java');p.add_argument('--preflight-only',action='store_true')
    a=p.parse_args()
    rows,receipt=preflight(a)
    print('Exact APK and signer verified. No Windows SDK needed.',flush=True)
    if a.preflight_only:
        print(json.dumps(receipt,indent=2));return
    require(input('Is your original FFBE save backed up? Type YES: ').strip()=='YES','Signing cancelled')
    key=P(input('Path to your EXISTING permanent FFBE keystore (drag file here): ').strip().strip('"')).expanduser().resolve()
    require(key.is_file(),'Keystore not found')
    out=a.apk.parent/'FFBE-Custom-9089-Zero-NRG-Stage126-SIGNED.apk'
    r=out.with_suffix(out.suffix+'.receipt.json')
    require(not out.exists() and not out.is_symlink() and not r.exists() and not r.is_symlink(),'Output already exists')
    require(len({x.resolve() for x in (a.apk,a.jar,key,out,r)})==5,'Paths must be distinct')
    with tempfile.TemporaryDirectory(prefix='.ffbe-sign-',dir=out.parent) as t:
        s=P(t)/'signed.apk'
        run([a.java,'-jar',a.jar,'sign','--ks',key,'--ks-type','PKCS12','--ks-key-alias','ffbe-custom','--min-sdk-version','24','--v1-signing-enabled','false','--v2-signing-enabled','true','--v3-signing-enabled','true','--v4-signing-enabled','false','--out',s,a.apk],check=True)
        receipt.update(verify_signed(a,s,rows));require(sha(a.apk)==APK_SHA,'Original changed')
        with out.open('xb') as dest,s.open('rb') as src:shutil.copyfileobj(src,dest)
        require(sha(out)==receipt['signed_sha256'],'Signed output mismatch')
        with r.open('x',encoding='utf-8') as f:json.dump(receipt,f,indent=2)
    print(json.dumps(receipt,indent=2));print('Upload only signed APK and receipt to private Drive. Never upload your key or password.')
if __name__=='__main__':main()
