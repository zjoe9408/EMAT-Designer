"""Free homogeneous isotropic plate. k in rad/mm, f in MHz."""
import numpy as np
from math import pi, tau, sqrt, isfinite
PRESETS={'铝（预置）':[69,.33,2700],'铜（预置）':[110,.34,8960],'钢（预置）':[207,.30,7850]}

def speeds(E,nu,rho):
    if not all(map(isfinite,(E,nu,rho))) or not (-1<nu<.5 and E>0 and rho>0):
        raise ValueError('E、密度必须为正，泊松比须在 (-1, 0.5) 内')
    t=sqrt(E*1e9/(2*rho*(1+nu)))
    return t*sqrt(2*(1-nu)/(1-2*nu)),t

def trig(z):
    # cos(sqrt(z)), sinc(sqrt(z)); real continuation below bulk speeds
    x=np.sqrt(abs(z))
    return (np.where(z>=0,np.cos(x),np.cosh(x)),
            np.where(z>=0,np.sin(x),np.sinh(x))/np.where(x==0,1,x)+(x==0))

def det(K,U,r,s):
    a=K*K
    p=(U*r)**2-a
    q=U*U-a
    cp,sp=trig(p)
    cq,sq=trig(q)
    D=(q-a)**2
    if s=='S': return D*sq*cp+4*a*p*sp*cq
    return D*sp*cq+4*a*q*sq*cp

def solve(params,d,F,N=1000,*,cp_max=0):
    cl,ct=speeds(*params)
    r=ct/cl
    h=d/2
    scale=ct/1000/(tau*h)
    top=F/scale
    if not .01<=top<=24:
        raise ValueError('请调整板厚或频率上限，使 π f d / (cT/1000) 在 0.01 至 24 内')
    K=np.linspace(0,1,N+1)**1.25*(1.55*top+2*sqrt(top))
    k=K/h
    result={}
    def add(name,u,cg=None):
        f=u*scale
        if not np.any(f<=F): return
        if cg is None: cg=np.gradient(u,K,edge_order=2)*ct
        end=min(len(u),np.flatnonzero(f<=F)[-1]+2)
        result[name]=(k[:end],f[:end],cg[:end])
    for n in range(int(top*2/pi)+1):
        u=np.hypot(K,n*pi/2)
        add('SH'+str(n),u,ct*K/u if n else np.full_like(K,ct))
    # At k=0 the two thickness resonance sequences are exact.
    for s in 'AS':
        cuts=[0.]
        for n in range(1,50):
            cuts.append(n*pi/2*(1 if (n%2==1)==(s=='A') else 1/r))
        cuts=sorted(x for x in cuts if x<=top+pi)
        # Scan at fixed k, then bisect every sign-changing bracket together.
        # Continue above F to follow backward branches through their minima.
        U=np.linspace(0,top+pi,int((top+pi)*60)+1)[None,:]
        grid=np.full((len(cuts),len(K)),np.nan)
        grid[:,0]=cuts
        for start in range(1,len(K),128):
            X=K[start:start+128,None]
            left=np.minimum(.05*X**2,.08*X)
            samples=left+U
            signs=det(X,samples,r,s)<0
            i,j=np.nonzero(signs[:,1:]!=signs[:,:-1])
            if not len(i): continue
            rank=np.arange(len(i))-np.repeat(np.flatnonzero(np.r_[True,i[1:]!=i[:-1]]),np.bincount(i)[np.unique(i)])
            lo=samples[i,j]
            hi=samples[i,j+1]
            sign=signs[i,j]
            for _ in range(39):
                mid=(lo+hi)*.5
                same=(det(X[i,0],mid,r,s)<0)==sign
                lo=np.where(same,mid,lo)
                hi=np.where(same,hi,mid)
            ok=rank<len(cuts)
            grid[rank[ok],i[ok]+start]=mid[ok]
        for n,row in enumerate(grid):
            idx=np.flatnonzero(np.isfinite(row))
            if len(idx)<3 or np.nanmin(row)>top: continue
            end=idx[-1]+1
            if not np.isfinite(row[:end]).all() or np.max(abs(np.diff(row[:end])))>2.5*np.max(np.diff(K))/r:
                raise ValueError('检测到近简并模态，无法可靠跟踪。请降低频率上限或调整材料参数。')
            cg=np.gradient(row[:end],K[:end],edge_order=2)*ct
            cg[0]=ct*2*sqrt(1-r*r) if n==0 and s=='S' else 0
            add(s+str(n),row[:end],cg)
    first=['A0','SH0','S0','SH1','A1','S1']
    ordered={m:result[m] for m in first+sorted(set(result)-set(first),key=lambda x:result[x][1][0]) if m in result}
    return limit_phase(ordered,cp_max,F)

def limit_phase(curves,cap,fmax):
    """Intersect each piecewise linear branch with 2*pi*1000*f <= cap*k."""
    if cap==0:return curves
    if not isfinite(cap) or cap<0:raise ValueError('相速度上限必须为正，0 表示不限')
    out={}
    for name,values in curves.items():
        a=np.asarray(values)
        k,f,c=a
        diff=tau*1000*f-cap*k
        inside=diff<=1e-13*np.maximum(tau*1000*f,cap*k)
        # At k=f=0 use the long-wave limiting speed, not 0/0.
        origin=(k==0)&(f==0)
        inside[origin]=c[origin]<=cap
        def edge(i,j):
            t=diff[i]/(diff[i]-diff[j])
            return a[:,i]+t*(a[:,j]-a[:,i])
        changes=np.flatnonzero(np.diff(np.r_[False,inside,False]))
        count=0
        for start,end in changes.reshape(-1,2):
            b=a[:,start:end]
            if start and diff[start]<0<diff[start-1]:
                b=np.column_stack((edge(start-1,start),b))
            if end<len(k) and diff[end-1]<0<diff[end]:
                b=np.column_stack((b,edge(end-1,end)))
            if b.shape[1]<2 or b[1].min()>fmax:continue
            count+=1
            out[name if count==1 else f'{name} [{count}]']=tuple(b)
    if not out:raise ValueError('当前相速度和频率范围内没有可用曲线，请提高相速度上限。')
    return out
