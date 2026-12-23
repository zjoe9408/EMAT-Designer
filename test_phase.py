from plate import *
from curve_io import *
from engine import query
from tempfile import TemporaryDirectory
for p in PRESETS.values():
    for d in (1.5,2):
        curves=solve(p,d,3)
        assert limit_phase(curves,0,3) is curves
        for cap in [2500,4000,6000,50000]:
            clipped=limit_phase(curves,cap,3)
            for k,f,g in clipped.values():
                assert np.all(f*tau*1000<=cap*k+1e-7)
            for direction,s in enumerate(['3,4,5','0.9,1.4']):
                rows=query(clipped,3,20,2,direction,{'list':s})[1]
                assert all(row[3]<=cap+1e-7 for row in rows)
            with TemporaryDirectory() as tmp:
                path=Path(tmp)/'test.csv'
                save_curves(path,clipped,'test',d,3)
                saved,_=read_curves(path,d)
                assert all(np.all(f*tau*1000<=cap*k+1e-7) for k,f,c in saved.values())
        print(p,d,'OK')
a={'S':np.array([[1,2,3,4,5],[1,1,4,3,4],[1,2,3,4,5]])}
assert len(limit_phase(a,6300,5))==2

