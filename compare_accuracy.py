"""Run with Python 3.13 + NumPy. Pass the v2.7 source directory as argv[1]."""
from pathlib import Path
import sys, importlib.util
import numpy as np
from math import pi,tau
import plate,engine

P=[69.,.33,2700.]
D=1.5
CL,CT=plate.speeds(*P)
FZ=1.867550

def load_old(path,name):
    spec=importlib.util.spec_from_file_location('v27_'+name,Path(path)/(name+'.py'))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def eq(k,f,mode):
    # Direct complex trigonometric form, independent of the production evaluator.
    K=k*D/2
    p=np.sqrt((pi*f*1000*D/CL)**2-K*K+0j)
    q=np.sqrt((pi*f*1000*D/CT)**2-K*K+0j)
    if mode[0]=='A':p,q=q,p
    W=(pi*f*1000*D/CT)**2-2*K*K
    return (W**2*np.sinc(q/pi)*np.cos(p)+4*K*K*p*p*np.sinc(p/pi)*np.cos(q)).real

def bisect(func,l,h):
    sign=func(l)<0
    assert np.all(sign!=(func(h)<0))
    for _ in range(60):
        m=(l+h)/2
        left=sign==(func(m)<0)
        l=np.where(left,m,l)
        h=np.where(left,h,m)
    return (l+h)/2

def reference(k,f,m):
    return bisect(lambda t:eq(k,t,m),f-.001,f+.001)

def midpoints(a):
    errors=[]
    for m in ['A0','S0','S1']:
        k,f,_=a[m]
        x,y=(k[1:]+k[:-1])/2,(f[1:]+f[:-1])/2
        ok=(y>=.1)&(y<=3)
        errors.append(max(abs(reference(x[ok],y[ok],m)-y[ok]))*1e6)
    return errors

def run(old):
    old_p=load_old(old,'plate')
    old_e=load_old(old,'engine')
    roots=[float(bisect(lambda k:eq(k,FZ,'S1'),l,h)) for l,h in [(1.,1.07754),(1.07754,1.15)]]
    speeds=[]
    for k in roots:
        dx=1e-4
        y=reference(k+dx*np.array([-2,-1,1,2]),FZ,'S1')
        speeds.append(tau*1000*(y[0]-8*y[1]+8*y[2]-y[3])/(12*dx))
    ref_s0=tau/float(bisect(lambda k:eq(k,1.4,'S0'),1.8,2.1))
    print('S1 reference',roots,speeds,'S0 wavelength',ref_s0)
    print('version F A0_Hz S0_Hz S1_Hz S0_wavelength_error_mm S1_count velocities_m_s')
    for F in [3,6,12,15]:
        for version,p,e in [('2.7',old_p,old_e),('2.8',plate,engine)]:
            a=p.solve(P,D,F,cp_max=50000)
            errs=midpoints(a)
            s0=tau/next(e.hits(a,1.4,F,1,'S0'))[1]
            z=list(e.hits(a,FZ,F,1,'S1'))
            print(version,F,*[round(t,5).item() for t in errs],f'{abs(s0-ref_s0):.4g}',len(z),*[f'{g:.7f}' for _,_,g in z])
            if version=='2.8':
                assert max(errs)<1.001 and abs(s0-ref_s0)<1e-10
                np.testing.assert_allclose([k for _,k,g in z],roots,atol=1e-10,rtol=0)
                np.testing.assert_allclose([g for _,k,g in z],speeds,atol=1e-6,rtol=0)
                for name in ['A0','S0','S1']:
                    for k in [1.04,1.42,2.1,3.2]:
                        _,f,g=next(e.hits(a,k,F,0,name))
                        assert abs(reference(k,f,name)-f)<1e-10
if __name__=='__main__':run(sys.argv[1])
