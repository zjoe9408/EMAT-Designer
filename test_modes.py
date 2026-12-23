import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from designer import App,QApplication
app=QApplication([])
w=App()
for analytic in (True,False):
    w.load(analytic)
    w.select_modes(False)
    assert w.tables[2].rowCount()==0 and not w.plots[2].listDataItems()
    for name in ['S0','A0']:w.checks[name].click()
    for mode in range(3):
        w.method[2].setCurrentIndex(mode)
        for direction in range(3):
            w.lookup.setCurrentIndex(direction)
            t=w.tables[2]
            assert {t.item(r,0 if direction==2 else 2).text() for r in range(t.rowCount())}=={'A0','S0'}
            assert {line.name() for line in w.plots[2].listDataItems() if line.name()}=={'A0','S0'}
            assert len(w.plots[2].plotItem.legend.items)==2
    w.load(analytic)
    assert sum(x.isChecked() for x in w.checks.values())==2
    w.tabs.setCurrentIndex(0)
    assert w.controls[0]['M'].count()==len(w.data)
    w.tabs.setCurrentIndex(2)
    w.select_modes(True)
    assert len(w.plots[2].plotItem.legend.items)==len(w.data)
print('Mode selection passed')

