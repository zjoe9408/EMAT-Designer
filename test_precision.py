"""Numerical regressions for v2.8, runnable without pytest."""
import numpy as np
from plate import solve
from engine import hits
from mode_shapes import displacement_shape
from compare_accuracy import P,D,FZ,reference

def test_turning_point():
    for F in (3,6,12,15):
        a=solve(P,D,F,cp_max=50000)
        z=list(hits(a,FZ,F,1,'S1'))
        np.testing.assert_allclose([k for _,k,g in z],[1.072505186104717,1.0825564015808866],atol=1e-10,rtol=0)
        np.testing.assert_allclose([g for _,k,g in z],[-13.88375927,13.93076178],atol=1e-6,rtol=0)
        for m,k,g in z:
            assert displacement_shape(P,D,k,FZ,m)['traction_error']<1e-8
        low=min(a['S1'][1])
        assert len(list(hits(a,low,F,1,'S1')))==1
        assert not list(hits(a,low-1e-9,F,1,'S1'))
        for m in ('A0','S0','S1'):
            for k in (1.04,1.42,2.1,3.2):
                _,f,g=next(hits(a,k,F,0,m))
                assert abs(reference(k,f,m)-f)<1e-10
                step=1e-4
                y=reference(k+step*np.array([-2,-1,1,2]),f,m)
                ref=np.dot(y,[1,-8,8,-1])/(12*step)*2*np.pi*1000
                assert abs(g-ref)<1e-5
            assert list(hits(a,F,F,1,m))

def test_close_cutoffs():
    a=solve([69,.333,2700],D,3)
    assert 0<a['S2'][1][0]-a['S1'][1][0]<.003
    for n in (4000,8000):
        assert len(list(hits(solve(P,D,3,n),FZ,3,1,'S1')))==2

if __name__=='__main__':
    test_turning_point()
    test_close_cutoffs()
    print('Precision checks passed')

