import numpy as np
from math import tau,inf,isfinite
import re,hashlib
from pathlib import Path

def workbook(path,d,force=False):
    path=Path(path)
    cache=path.with_suffix('.npz')
    # Read only trusted numeric arrays, never pickle.
    if not force and cache.exists():
        with np.load(cache,allow_pickle=False) as z:
            if str(z['sha'])==hashlib.sha256(path.read_bytes()).hexdigest():
                return {n:(a/d,b/d,c) for n in z.files if n!='sha' for a,b,c in [z[n]]}
    if path.suffix.lower()=='.xls':
        import xlrd
        book=xlrd.open_workbook(str(path))
        sh=book.sheet_by_index(0)
        rows=(sh.row_values(i) for i in range(sh.nrows))
        width=sh.ncols
    else:
        import openpyxl
        book=openpyxl.load_workbook(path,read_only=True,data_only=True)
        sh=book.worksheets[0]
        rows=sh.values
        width=sh.max_column
    cols=[[] for i in range(width//4)]
    def num(x):
        try:return float(x)
        except (ValueError,TypeError):return np.nan
    for row in rows:
        for i,col in enumerate(cols):
            fd,cp,cg=map(num,row[4*i:4*i+3])
            if isfinite(fd) and isfinite(cp) and fd>=0 and cp>1e-12:
                col.append((tau*fd*1000/cp/d,fd/d,cg))
    if hasattr(book,'close'):book.close()
    names=['A0','SH0','S0','SH1','A1','S1']
    data={names[i] if i<6 else f'Mode{i}':np.array(col).T for i,col in enumerate(cols) if len(col)>1}
    if not data:raise ValueError('没有有效的四列模态数据')
    return data

def hits(data,value,F,axis=0,mode=None):
    for name in ([mode] if mode else data):
        if hasattr(data[name],'crossings'):
            for out,cg in data[name].crossings(value,axis,F):
                yield name,out,cg
            continue
        k,f,c=data[name]
        x,y=(k,f) if axis==0 else (f,k)
        z=x-value
        eps=max(1,max(x.max(),-x.min()))*1e-10
        pts=[(y[i],c[i]) for i in np.flatnonzero(abs(z)<=eps)]
        for i in np.flatnonzero(z[:-1]*z[1:]<0):
            t=-z[i]/(x[i+1]-x[i])
            pts.append((y[i]+t*(y[i+1]-y[i]),c[i]+t*(c[i+1]-c[i])))
        tol=1e-7*max(1,max((p[0] for p in pts),default=0))
        last=-inf
        for out,cg in sorted(pts,key=lambda p:p[0]):
            keep=out-last>tol
            last=out
            if keep and (axis or out<=F): yield name,out,cg

def wave(k):return tau/k if k>1e-12 else inf

def values(s):
    a=list(dict.fromkeys(float(x) for x in re.split('[,，;；\\s]+',s.strip()) if x))
    if not a or not all(isfinite(x) and x>0 for x in a): raise ValueError('请输入有限正数')
    return a

def query(data,F,tol,page,method,v,nearest=False):
    rows=[]; dots=[]; lines=[]; active=[]; info=''
    def at(k,m=None):return list(hits(data,k,F,0,m))
    def freq(f,m=None):return list(hits(data,f,F,1,m))
    def pairs(a,b):
        return sorted([(abs(f-g)*1000,(f+g)/2,m,f,n,g) for m,f,_ in at(a) for n,g,_ in at(b)],key=lambda p:p[0])
    def design(f,m,a,n,b):
        x,y=(a+b)/2,abs(a-b)/2
        for kb,kj,label in [(x,y,'磁体波数较大'),(y,x,'线圈波数较大')]:
            rows.append((f,wave(kb),kb,wave(kj),kj,label,m,wave(a),a,n,wave(b),b))
        active.extend([m,n]);dots.extend([(f,a),(f,b)])
    if page==0:
        B,J=tau/v['B'],tau/v['J']
        a,b=B+J,abs(B-J)
        lines=[a,b]
        info=f'kB = {B:.6g}    kJ = {J:.6g}\nkΣ = {a:.6g}    kΔ = {b:.6g} rad/mm\nλΣ = {wave(a):.6g}    λΔ = {wave(b):.6g} mm\n'
        m=v['M']
    if page==0 and not method:
        head='分量|波数 (rad/mm)|波长 (mm)|频率 (MHz)|模态或状态'
        active=[m]
        for name,k in zip(['和波数','差波数'],lines):
            a0=[f for _,f,_ in at(k,m) if f>0] if k>1e-10 else []
            if not a0: rows.append((name,k,wave(k) if k>1e-10 else inf,'—','无交点' if k>1e-10 else '零波数，无有限波长'))
            for f in a0:
                rows.append((name,k,wave(k),f,m)); dots.append((f,k))
        info+='和、差波数对应的频率分别求解'
    elif page==0:
        head='状态|平均频率 (MHz)|和波数模态|和波数 (rad/mm)|频率 fΣ (MHz)|差波数模态|差波数 (rad/mm)|频率 fΔ (MHz)|频差 (kHz)'
        ps=pairs(a,b)
        if ps:info+=f'最小频差 = {ps[0][0]:.6g} kHz'
        for e,f,u,g,w,h in ps[:20] if nearest else ps:
            if e<=tol or nearest:
                rows.append(('符合容差' if e<=tol else '超出容差',f,u,a,g,w,b,h,e))
                if len(rows)<=10:dots.extend([(g,a),(h,b)])
    elif page==1:
        head='共同频率 (MHz)|磁体周期 (mm)|磁体波数 (rad/mm)|线圈周期 (mm)|线圈波数 (rad/mm)|波数分配|模态 1|波长 1 (mm)|波数 1 (rad/mm)|模态 2|波长 2 (mm)|波数 2 (rad/mm)'
        if not method:
            f=v['f']
            for i,(m,a,_) in enumerate(freq(f,v['M'])):
                for j,(n,b,_) in enumerate(freq(f,v['N'])):
                    if m!=n or i!=j:design(f,m,a,n,b)
        else:
            a,b=sorted([tau/v['x'],tau/v['y']],reverse=True)
            for e,f,m,g,n,h in pairs(a,b):
                if e<=tol:design(f,m,a,n,b)
    elif page==2:
        head='线圈空间周期 (mm)|模态频率 (MHz)|模态|相速度 (m/s)|群速度 (m/s)'
        for x in values(v['list']):
            if method and x>F:raise ValueError('输入频率超过频率上限')
            found=freq(x) if method else at(tau/x)
            if not found:info+=f'{x:g} — 无交点\n'
            for m,y,c in found:
                f,k=(x,y) if method else (y,tau/x)
                rows.append((wave(k),f,m,1000*f*wave(k),c));dots.append((f,k))
        rows.sort(key=lambda r:r[1] if method else r[:2])
        info+='相邻反向电流导线的中心距 = λJ / 2'
        dots=[(r[1],wave(r[0])) for r in rows]
    else:raise ValueError('页面编号无效')
    return head,rows,dots,lines,active,info

