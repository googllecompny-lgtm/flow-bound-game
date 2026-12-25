import json,subprocess,sys,os,re,time,shlex
from concurrent.futures import ThreadPoolExecutor
S=os.environ.get('S')
d=json.load(open(S+'/out/compile_commands.json'))
mine=[e for e in d if '/ArenaSpikeGCD/Development/ArenaSpike/' in e['output']]
out=S+'/tmp/diag'; os.makedirs(out,exist_ok=True)
def run(e):
    m=re.search(r'@"([^"]+)"',e['command']); rsp=m.group(1)
    args=open(rsp).read().split('\n')
    new=[]
    for a in args:
        a=a.strip()
        if not a or a=='-c': continue
        if a.startswith('-MD') or a.startswith('-o '): continue
        a=a.replace('--sysroot="/usr/lib/llvm-20"','--sysroot=/')
        if a.startswith('@"'):
            sh=open(a[2:-1]).read().replace('--sysroot="/usr/lib/llvm-20"','--sysroot=/')
            sh='\n'.join(x for x in sh.split('\n') if x.strip()!='-c')
            p=out+'/'+os.path.basename(a[2:-1]); open(p,'w').write(sh); a='@"%s"'%p
        new.append(a)
    new+=['-fsyntax-only','-fno-color-diagnostics','-ferror-limit=0','-Wno-unused-command-line-argument']
    name=os.path.basename(rsp).replace('.o.rsp','')
    p=out+'/'+name+'.rsp'; open(p,'w').write('\n'.join(new)+'\n')
    t=time.time()
    r=subprocess.run(['nice','-n','10','/usr/lib/llvm-20/bin/clang++','@'+p],cwd=e['directory'],capture_output=True,text=True)
    open(out+'/'+name+'.log','w').write(r.stderr+r.stdout)
    return name,r.returncode,time.time()-t,r.stderr.count(' error: '),r.stderr.count(' warning: ')
with ThreadPoolExecutor(3) as ex:
    for name,rc,dt,ne,nw in ex.map(run,mine):
        print('%-45s rc=%d %5.1fs errors=%d warnings=%d'%(name,rc,dt,ne,nw),flush=True)
