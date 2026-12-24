import os,tempfile
from pathlib import Path
os.environ['QT_QPA_PLATFORM']='offscreen'
import designer as ui
from designer import *
def error(self,e): raise e
App.warn=error
app=QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    ui.STORE=Path(tmp)/'materials.json'
    w=App()
    w.cpmax.setText("0")
    assert w.tabs.count()==4 and w.tabs.currentIndex()==2
    w.path.setText('nonexistent.xlsx')
    w.load(True)
    assert w.src and w.tables[2].rowCount()>0
    w.entry.setText('4');w.run()
    assert all(w.tables[2].item(i,0).text()=='4' for i in range(w.tables[2].rowCount()))
    w.lookup.setCurrentIndex(1);w.entry.setText('1.4');w.run()
    assert all(w.tables[2].item(i,1).text()=='1.4' for i in range(w.tables[2].rowCount()))
    w.lookup.setCurrentIndex(0)
    assert w.entry.text()=='4'
    w.controls[2]['name'].setText('Sample')
    w.save()
    assert App().custom['Sample']==PRESETS['铝（预置）']
    for d in [1.5,2.0]:
        w.d.setText(str(d))
        p=HOME/f'DispersionCurves{d}mm.xlsx'
        w.path.setText(str(p))
        w.load(False)
        for key,x in workbook(p,d,True).items():
            assert np.allclose(x,w.data[key],equal_nan=True)
        f=[r[2] for r in query(w.data,3,20,0,0,dict(B=10,J=4,M='A0'))[1]]
        assert np.allclose(f,[.85877998876,.25308471305] if d==1.5 else [.92551094849,.29992631714])
        for name in [None,*PRESETS]:
            if name:
                w.material.setCurrentText(name);w.load(True)
                cl,ct=speeds(*PRESETS[name])
                k,f,g=w.data['SH0']
                assert np.allclose(f,k*ct/tau/1000) and np.allclose(g,ct)
                assert np.isclose(w.data['SH1'][1][0],ct/2000/d)
                k,f,g=w.data['S0']
                assert abs(f[1]*tau*1000/k[1]-g[0])<.1
                for m,(k,f,g) in w.data.items():
                    if m.startswith('SH'):continue
                    K=k[1:]*d/2;U=f[1:]*np.pi*d*1000/ct
                    P=np.sqrt((U*ct/cl)**2-K*K+0j);Q=np.sqrt(U*U-K*K+0j)
                    lhs=(Q**2-K*K)**2*np.sin(Q)*np.cos(P)
                    rhs=4*K*K*P*Q*np.cos(Q)*np.sin(P)
                    if m[0]=='A':
                        lhs=(Q**2-K*K)**2*np.cos(Q)*np.sin(P)
                        rhs=4*K*K*P*Q*np.sin(Q)*np.cos(P)
                    assert np.max(abs(lhs+rhs)/(1+abs(lhs)+abs(rhs)))<1e-7
            for i in range(3):
                w.tabs.setCurrentIndex(i)
                for j in range(len(methods[i])):
                    w.method[i].setCurrentIndex(j);w.run()
                    assert '条结果' in w.notes[i].text(),w.notes[i].text()
                    if i==2:
                        for q in [1,2,0]:
                            w.lookup.setCurrentIndex(q)
                            assert w.tables[i].rowCount()>0,w.notes[i].text()
                    if i==0 and j==1:
                        w.run(nearest=True)
                        assert w.tables[0].rowCount()>0
            w.tabs.setCurrentIndex(3)
            if w.src:
                for mode in ['A0','S0','SH0']:
                    w.shape_mode.setCurrentText(mode);w.shape_frequency.setText('1.0');w.run_shapes()
                    assert w.shape_table.rowCount()>0,w.shape_note.text()
                    assert len(w.shape_plot.listDataItems())>0
            else:
                w.run_shapes()
                assert w.shape_table.rowCount()==0 and '仅适用于解析计算' in w.shape_note.text()
            print(d,name,'OK')


