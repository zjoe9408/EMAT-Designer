from pathlib import Path
import hashlib,zipfile,tempfile,os,subprocess,shutil
root=Path('v2.5')
target=root/'EMAT-Designer'
assert (target/'EMAT-Designer.exe').exists()
sources=[p for p in Path('.').glob('*') if p.suffix in ('.py','.ps1','.ico','.xlsx','.npz','.md')]+[Path('requirements.txt'),Path('modes.png')]+list(Path('licenses').glob('*'))
for p in sources:
    if p.suffix in ('.ico','.xlsx','.npz','.md','.png') or p.parent.name=='licenses':
        (target/p.parent).mkdir(exist_ok=True,parents=True)
        shutil.copy2(p,target/p)
def pack(name,files,base):
    with zipfile.ZipFile(name,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in files:
            if p.is_file():z.write(p,p.relative_to(base))
    with zipfile.ZipFile(name) as z:assert z.testzip() is None
    print(name,Path(name).stat().st_size)
    return hashlib.sha256(Path(name).read_bytes()).hexdigest()+'  '+name+'\n'
win='EMAT-2.5-Windows-x64.zip'
s=pack(win,target.rglob('*'),root)+pack('EMAT-2.5-Source.zip',sources,'.')
Path('SHA256-2.5.txt').write_text(s)
with tempfile.TemporaryDirectory(prefix='EMAT 测试 ') as tmp:
    with zipfile.ZipFile(win) as z:z.extractall(tmp)
    env=dict(os.environ,PATH=os.environ['SystemRoot']+'\\System32',APPDATA=tmp)
    p=Path(tmp)/'EMAT-Designer'/'EMAT-Designer.exe'
    subprocess.run([str(p),'--check'],cwd=tmp,env=env,timeout=40,check=True)
    print('archive check OK')

