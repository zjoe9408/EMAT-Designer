from pathlib import Path
import hashlib,zipfile,tempfile,os,subprocess,shutil
root=Path('..')
target=root/'EMAT-Designer'
assert (target/'EMAT-Designer.exe').exists()
sources=[p for p in Path('.').glob('*') if p.suffix in ('.py','.ps1','.ico','.xlsx','.npz','.md')]+[Path('requirements.txt'),Path('modes.png')]+list(Path('licenses').glob('*'))
for p in sources:
    if p.suffix in ('.ico','.xlsx','.npz','.md','.png') or p.parent.name=='licenses':
        (target/p.parent).mkdir(exist_ok=True,parents=True)
        shutil.copy2(p,target/p)
def pack(name,files,base):
    with zipfile.ZipFile(root/name,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in files:
            if p.is_file():z.write(p,p.relative_to(base))
    with zipfile.ZipFile(root/name) as z:assert z.testzip() is None
    print(name,(root/name).stat().st_size)
    return hashlib.sha256((root/name).read_bytes()).hexdigest()+'  '+name+'\n'
win='EMAT-2.8-Windows-x64.zip'
s=pack(win,target.rglob('*'),root)+pack('EMAT-2.8-Source.zip',sources,'.')
(root/'SHA256-2.8.txt').write_text(s)
with tempfile.TemporaryDirectory(prefix='EMAT 测试 ') as tmp:
    with zipfile.ZipFile(root/win) as z:z.extractall(tmp)
    env=dict(os.environ,PATH=os.environ['SystemRoot']+'\\System32',APPDATA=tmp)
    p=Path(tmp)/'EMAT-Designer'/'EMAT-Designer.exe'
    subprocess.run([str(p),'--check'],cwd=tmp,env=env,timeout=120,check=True)
    print('archive check OK')
