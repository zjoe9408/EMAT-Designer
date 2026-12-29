import os,tempfile
os.environ['QT_QPA_PLATFORM']='offscreen'
import designer as ui
from pathlib import Path
app=ui.QApplication([])
app.setStyle('Fusion')
with tempfile.TemporaryDirectory() as temp:
    ui.STORE=Path(temp)/'materials.json'
    w=ui.App()
    w.show()
    app.processEvents()
    assert w.font_size.value()==10
    data=w.data
    widths=[]
    for size in (8,10,16,12):
        w.font_size.setValue(size)
        app.processEvents()
        t=w.tables[2]
        widths.append(t.columnWidth(1))
        assert w.data is data and t.rowCount()
        assert t.font().pointSize()==size
        assert w.font_size.width()>=w.font_size.minimumSizeHint().width()
        assert w.plots[2].getAxis('left').style['tickFont'].pointSize()==size
    print(widths)
    assert widths[0]<widths[1]<widths[2]
    other=ui.App()
    assert other.font_size.value()==12
    print('Font settings OK')
