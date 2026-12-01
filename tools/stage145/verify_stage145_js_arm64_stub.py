#!/usr/bin/env python3
"""Verify an exact Stage144 runtime-generated mid-function stub. No APK writes.
Local: python verify_stage145_js_arm64_stub.py --apk PATH [--static-only]
CI: --fixture assembles a self-authored synthetic equivalent from fixture.S;
this verifies the harness, NOT the private APK. No proprietary APK in CI.
"""
import argparse, hashlib, math, pathlib, re, struct, subprocess, tempfile, zipfile
P=pathlib.Path
APK_SHA='836b4c71f19b6ffa8eaa8b30aaab7c73fab0e0fc428faab9eff52853f44beba6'
TEMPLATE_SHA='b51fdb9e946b42bf6e5b6190d9644fb266f2f499d8a7d63b790df9dd0a9cde90'
def sha(b): return hashlib.sha256(b).hexdigest()
def branch(src,dst):
    d=dst-src
    if d%4 or not -(1<<27)<=d<(1<<27): raise ValueError('branch range')
    return 0x14000000|((d//4)&0x3ffffff)
def load(apk):
    with apk.open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==APK_SHA
    with zipfile.ZipFile(apk) as z: js=z.read('lib/arm64-v8a/libexviustest.js.so').decode()
    tag='// Stage144 register-preserving candidate:'
    assert js.count(tag)==1
    s=js.split(tag,1)[1].split('})()',1)[0]
    matches=re.findall(r'const words=\[([^\]]+)\]',s); assert len(matches)==1
    fields=matches[0].split(','); assert len(fields)==33 and fields[26]=='exit'
    w=[0x14000000 if x=='exit' else int(x,16) for x in fields]
    assert w[28:30]==[0,0] and 'p.add(112).writePointer(flag)' in s and 'stub.add(0x68),site.add(4)' in s
    blob=struct.pack('<33I',*w); assert sha(blob)==TEMPLATE_SHA
    return blob
def static(blob):
    w=struct.unpack('<33I',blob); assert w[0]==0xbd412000
    assert w[1:3]==(0xa9be27e8,0x3d8007e1) and w[24:27]==(0x3dc007e1,0xa8c227e8,0x14000000)
    assert w[15]==0xd53b4209 and w[23]==0xd51b4209 and w[28:30]==(0,0)
    def sx(v,n): return v-(1<<n) if v&(1<<(n-1)) else v
    paths=[]
    def walk(i,p):
        assert 0<=i<=26 and i not in p
        p=p+[i]; x=w[i]
        if i==26: paths.append(p); return
        if x&0x7e000000==0x34000000 or x&0xff000010==0x54000000:
            walk(i+sx((x>>5)&0x7ffff,19),p)
        walk(i+1,p)
    walk(0,[])
    for p in paths:
        assert p[:3]==[0,1,2] and p[-3:]==[24,25,26] and (15 in p)==(23 in p)
    assert len(paths)==7
    site=0x7001ee2f30
    for stub in (site-0x10000,site+0x10000):
        branch(site,stub); branch(stub+104,site+4)
    for dst in (site+(1<<27),site-(1<<27)-4,site+2):
        try: branch(site,dst)
        except ValueError: pass
        else: raise AssertionError('invalid branch accepted')
    print('PASS exact template',sha(blob),'seven static paths; near/far/unaligned branch checks')
def emu(blob):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_PROT_ALL, UC_HOOK_CODE
    from unicorn import arm64_const as R
    md=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
    for lo,hi in ((0,108),(120,132)):
        ins=list(md.disasm(blob[lo:hi],0x1000+lo)); assert len(ins)==(hi-lo)//4
        assert all(not re.search(r'\b[wx]18\b',i.op_str) for i in ins)
    director=0x50000000; control=0x50002000; stack=0x60000000; tls=0x12345000
    site=0x7001ee2f30; stop=site+4; cases=0
    def fbits(f): return struct.unpack('<I',struct.pack('<f',f))[0]
    regs=[getattr(R,f'UC_ARM64_REG_X{i}') for i in range(31)]
    qs=[getattr(R,f'UC_ARM64_REG_Q{i}') for i in range(32)]
    for stub in ((site&~4095)+0x10000,(site&~4095)-0x10000):
        for mode in ('active','disabled','paused','foreign_director','foreign_thread'):
            for dt in (0.,1/60,1/30,.25,.25001,-.01,float('nan'),float('inf'),float('-inf')):
                u=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
                for a,n in ((stub,4096),(site&~4095,4096),(director,0x4000),(stack,0x2000)):u.mem_map(a,n,UC_PROT_ALL)
                runtime=bytearray(blob);struct.pack_into('<I',runtime,104,branch(stub+104,stop));struct.pack_into('<Q',runtime,112,control)
                u.mem_write(stub,bytes(runtime));u.mem_write(site,struct.pack('<I',branch(site,stub)))
                u.mem_write(director+0x120,struct.pack('<I',fbits(dt)));u.mem_write(director+0x150,bytes([mode=='paused']))
                u.mem_write(control,struct.pack('<I4xQQ',int(mode!='disabled'),tls+(mode=='foreign_thread'),director+8*(mode=='foreign_director')))
                g=[0xCAFE000000000000+i for i in range(31)];g[0]=director;g[8]=0x123456789abcdef0
                q=[(0x123456789abcdef0<<64)|(0xFEDCBA9876540000+i) for i in range(32)]
                for r,v in zip(regs,g):u.reg_write(r,v)
                for r,v in zip(qs,q):u.reg_write(r,v)
                sp=stack+0x1000;u.reg_write(R.UC_ARM64_REG_SP,sp);u.reg_write(R.UC_ARM64_REG_NZCV,0xa0000000);u.reg_write(R.UC_ARM64_REG_TPIDR_EL0,tls)
                def hook(uc,addr,size,data): assert uc.reg_read(R.UC_ARM64_REG_SP)%16==0
                u.hook_add(UC_HOOK_CODE,hook)
                u.emu_start(site,stop,count=128)
                assert u.reg_read(R.UC_ARM64_REG_PC)==stop
                assert u.reg_read(R.UC_ARM64_REG_SP)==sp and u.reg_read(R.UC_ARM64_REG_NZCV)==0xa0000000
                assert [u.reg_read(r) for r in regs]==g
                assert [u.reg_read(r) for r in qs[1:]]==q[1:]
                expected=fbits(struct.unpack('<f',struct.pack('<f',dt))[0]*3) if mode=='active' and 0<dt<=.25 else fbits(dt)
                assert u.reg_read(qs[0])&0xffffffff==expected,(mode,dt,hex(u.reg_read(qs[0])&0xffffffff),hex(expected))
                cases+=1
    print('PASS',cases,'actual ARM64 emulated branch/interval/register cases; no Android gameplay claim')
def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument('--apk',type=P);g.add_argument('--fixture',action='store_true');p.add_argument('--static-only',action='store_true');a=p.parse_args()
    if a.apk: b=load(a.apk)
    else:
        with tempfile.TemporaryDirectory() as t:
            o=P(t)/'fixture.o';bfile=P(t)/'fixture.bin'
            subprocess.run(['clang','--target=aarch64-linux-gnu','-c',str(P(__file__).with_name('fixture.S')),'-o',str(o)],check=True)
            subprocess.run(['llvm-objcopy','-O','binary','--only-section=.text',str(o),str(bfile)],check=True);b=bfile.read_bytes()
        assert sha(b)==TEMPLATE_SHA
        print('CI fixture only; private APK identity not tested')
    static(b)
    if not a.static_only: emu(b)
    else: print('STATIC ONLY: no CPU emulation')
if __name__=='__main__':main()
