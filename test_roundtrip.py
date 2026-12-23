from curve_io import *
from engine import query
from plate import solve,PRESETS
from tempfile import TemporaryDirectory
with TemporaryDirectory() as tmp:
    curves=solve(PRESETS['铜（预置）'],2,3)
    for ext in ['csv','xlsx']:
        path=Path(tmp)/('铜板, 导出.'+ext)
        save_curves(path,curves,'解析 · 铜 [110, 0.34, 8960]',2,3)
        data,d=read_curves(path,1.5,True)
        assert d==2 and list(curves)==list(data)
        for m,(k,f,c) in curves.items():
            np.testing.assert_allclose(data[m],np.array([k,f,c])[:,f<=3],rtol=1e-13,atol=1e-12)
        for direction,s in enumerate(['3,4,5','0.9,1.4']):
            a,b=[query(x,3,20,2,direction,{'list':s})[1] for x in (curves,data)]
            assert [r[2] for r in a]==[r[2] for r in b]
            numbers=lambda rows:[(r[0],r[1],r[3],r[4]) for r in rows]
            np.testing.assert_allclose(numbers(a),numbers(b),rtol=1e-10)
            print(ext,direction,len(a),'passed')
    path=Path(tmp)/'old.csv'
    path.write_text('source,d_mm,mode,f_MHz,k_rad_mm,cp_m_s,cg_m_s\n"铝,示例",1.5,A0,0,0,,0\n"铝,示例",1.5,A0,1,2,3141.59,nan\n',encoding='utf-8-sig')
    data,d=read_curves(path,2)
    assert d==1.5 and data['A0'][0,0]==0 and np.isnan(data['A0'][2,1])

