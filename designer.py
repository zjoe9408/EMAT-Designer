import sys,os,json
from zh import install,localize_plot,mode_label,error_text
from curve_io import save_curves,read_curves
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt,QStandardPaths,QSettings
from PySide6.QtGui import QIcon,QColor
import pyqtgraph as pg
from engine import *
from plate import solve,speeds,PRESETS
from mode_shapes import displacement_shape

HOME=Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
STORE=Path(os.getenv('APPDATA',str(Path.home())))/'EMATDesigner'/'materials.json'
titles=['正向设计','逆向设计','单层板频散曲线']
methods=[['查询指定模态的频率','同频模态配对'],['两个模态与共同频率','两个目标波长'],['波数 (rad/mm)','相速度 (m/s)','群速度 (m/s)']]
labels={'B':'磁体空间周期 λB (mm)','J':'线圈空间周期 λJ (mm)','M':'目标模态','N':'模态 2','f':'共同频率 (MHz)','x':'目标波长 λ1 (mm)','y':'目标波长 λ2 (mm)','list':'线圈空间周期 (mm)','name':'材料名称','E':'杨氏模量 E (GPa)','nu':'泊松比 ν','rho':'密度 ρ (kg/m³)'}
defaults={'B':'10','J':'4','f':'1.4','x':str(np.pi),'y':str(np.pi/2),'list':'3, 4, 5','name':'','E':'69','nu':'0.33','rho':'2700'}
colors=['#1264ae','#e06326','#178363','#8652ae','#be375c','#8a6519']
def button(text,fn):
    w=QPushButton(text);w.clicked.connect(lambda checked=False:fn());return w
def combo(items):
    w=QComboBox();w.addItems(items);return w
def row(box,*ws):
    h=QHBoxLayout()
    for w in ws:h.addWidget(w if not isinstance(w,str) else QLabel(w))
    box.addLayout(h)
def num(w,allow=False):
    x=float(w.text())
    if not isfinite(x) or x<0 or (not allow and x==0):raise ValueError('参数应为有限正数，容差和共同频率允许为零')
    return x
def checklib(d):
    if not isinstance(d,dict): raise ValueError('材料库格式错误')
    for key,p in d.items():
        if not key.strip() or not isinstance(p,list) or len(p)!=3:raise ValueError('材料名称或参数错误')
        speeds(*p)
    if any(k in PRESETS for k in d):
        result={}
        for key,params in d.items():
            while key in PRESETS or key in result:key+='（自定义）'
            result[key]=params
        return result
    return d

def result_item(x):
    if isinstance(x, (float, np.floating)):
        if isfinite(x):
            item=QTableWidgetItem(f'{x:.2f}' if abs(x)>=0.005 else '0.00')
            item.setToolTip(f'{x:.11g}')
            return item
        return QTableWidgetItem('∞' if x==inf else '—')
    return QTableWidgetItem(mode_label(x))

STYLE="""
    QWidget {font-family:'Microsoft YaHei UI'; font-size:@size@pt; color:#21344b; background:#f6f7fa}
    QLineEdit,QComboBox,QTableWidget,QAbstractItemView {background:white;alternate-background-color:#f5f8fc}
    QLineEdit,QComboBox,QPushButton {padding:5px;border:1px solid #c0cad6;border-radius:3px}
    QPushButton {background:#edf2f7} QPushButton:hover {background:#e0eaff}
    QPushButton#primary {background:#1767ab;color:white;padding:10px}
    QLabel#title {font-size:@title@pt;font-weight:bold;padding:8px}
    QLabel#note {background:#e9eff5;padding:12px}
    QTabBar::tab {padding:9px 12px} QTabBar::tab:selected {background:white;border-bottom:3px solid #1767ab}
    QWidget:disabled {color:#9aa7b4}
    """

class App(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('双波数电磁超声换能器设计工具 3.0')
        self.setWindowIcon(QIcon(str(HOME/'EMAT_icon.ico')))
        self.resize(1500,900)
        self.resize(self.size().boundedTo(self.screen().availableGeometry().size()*.93))
        self.data={};self.custom={};self.src=None;self.lists=['3, 4, 5','0.9, 1.4'];self.lastmethod=0
        if STORE.exists():
            try:self.custom=checklib(json.loads(STORE.read_text(encoding='utf8')))
            except Exception as e:self.warn(e)
        box=QVBoxLayout(self)
        self.path=QLineEdit('DispersionCurves1.5mm.xlsx')
        self.path.setToolTip(f'相对路径从程序所在目录读取：{HOME}')
        self.path.setMinimumWidth(100)

        self.d,self.tol,self.F=map(QLineEdit,['1.5','20','3'])
        self.status=QLabel()
        self.tabs=QTabWidget();box.addWidget(self.tabs)
        corner=QWidget()
        bar=QHBoxLayout(corner)
        bar.setContentsMargins(4,0,4,0)
        bar.addWidget(self.status)
        bar.addSpacing(12)
        bar.addWidget(QLabel('字号'))
        self.settings=QSettings(str(STORE.with_name('display.ini')),QSettings.Format.IniFormat)
        self.font_size=QSpinBox()
        self.font_size.setRange(8,16)
        self.font_size.setSuffix(' pt')
        self.font_size.setKeyboardTracking(False)
        self.font_size.setToolTip('全局字号，默认 10 磅。修改后自动保存。')
        try: size=int(self.settings.value('fontSize',10))
        except (TypeError,ValueError): size=10
        self.font_size.setValue(size if 8<=size<=16 else 10)
        bar.addWidget(self.font_size)
        self.tabs.setCornerWidget(corner,Qt.Corner.TopRightCorner)
        self.tol.setToolTip('同频模态配对允许的最大频差，适用于正向与逆向设计。')
        self.F.setToolTip('所有页面共用的频率上限。')
        self.controls=[];self.plots=[];self.tables=[];self.notes=[];self.method=[];self.forms=[]
        for i,keys in enumerate(['B J M','M N f x y','name E nu rho']):
            tab=QSplitter();self.tabs.addTab(tab,titles[i])
            scroll=QScrollArea();scroll.setWidgetResizable(True);tab.addWidget(scroll)
            panel=QWidget();scroll.setWidget(panel);left=QVBoxLayout(panel)
            title=QLabel(['设计参数与结果','设计目标','自由边界 · 均匀各向同性板'][i])
            title.setObjectName('title');left.addWidget(title)
            if i==2:
                shared=QGridLayout()
                shared.setHorizontalSpacing(8)
                shared.setVerticalSpacing(3)
                for col,(unit,field) in enumerate(zip(
                        ['板厚 (mm)','频差容限 (kHz)','频率上限 (MHz)'],
                        [self.d,self.tol,self.F])):
                    shared.addWidget(QLabel(unit),0,col)
                    shared.addWidget(field,1,col)
                    shared.setColumnStretch(col,1)
                left.addLayout(shared)
            method=combo(methods[i]);self.method.append(method);left.addWidget(method)
            if i==2:
                self.material=combo(list(PRESETS)+list(self.custom));left.addWidget(self.material)
                self.material.currentTextChanged.connect(self.fill)
            form=QFormLayout();left.addLayout(form);self.forms.append(form)
            inputs={};self.controls.append(inputs)
            for key in keys.split():
                w=combo([]) if key in ['M','N'] else QLineEdit(defaults[key])
                inputs[key]=w;form.addRow('模态 1' if i==1 and key=='M' else labels[key],w)
                if i==0:
                    (w.currentIndexChanged if isinstance(w,QComboBox) else w.editingFinished).connect(self.run)
            if i==2:
                self.cpmax=QLineEdit('50000')
                self.cpmax.setToolTip('仅用于解析计算。输入 0 表示不限，点击计算后应用。')
                form.addRow('相速度上限 (m/s)',self.cpmax)
                self.fill(self.material.currentText())
                row(left,button('保存材料',self.save),button('删除自定义',self.remove))
                row(left,button('导入材料库',self.importlib),button('导出材料库',self.exportlib))
                hint=QLabel('相速度上限填 0 表示不限。点击计算后应用到曲线、查询及导出。')
                hint.setWordWrap(True);left.addWidget(hint)
            action=button(['计算','计算设计参数','计算并应用至全部页面'][i],self.run if i!=2 else lambda:self.load(True))
            action.setObjectName('primary');left.addWidget(action)
            if i==0:
                self.near=button('显示频差最小的 20 对',lambda:self.run(nearest=True));left.addWidget(self.near)
                left.addWidget(QLabel('kΣ = 2π/λB + 2π/λJ\nkΔ = |2π/λB − 2π/λJ|'))
            if i==2:
                self.checks={}
                self.count=QLabel('显示模态')
                row(left,self.count,button('全选',lambda:self.select_modes(True)),button('取消全选',lambda:self.select_modes(False)))
                self.mode_grid=QGridLayout()
                left.addLayout(self.mode_grid)
                export=button('导出全部曲线 · CSV / XLSX',self.export)
                export.setToolTip('模态勾选仅影响本页显示，导出保留全部计算结果。')
                left.addWidget(export)
            note=QLabel();note.setWordWrap(True);note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            note.setObjectName('note');left.addWidget(note);self.notes.append(note);left.addStretch()
            right=QSplitter(Qt.Orientation.Vertical);tab.addWidget(right)
            plot=pg.PlotWidget(background='w');localize_plot(plot);right.addWidget(plot);self.plots.append(plot)
            if i==2:plot.addLegend(offset=(-10,10),colCount=2,brush='#ffffffdd',labelTextColor='#183347')
            plot.setLabel('bottom','频率 f (MHz)');plot.showGrid(x=True,y=True,alpha=.22)
            table=QTableWidget();self.tables.append(table)
            if i==2:
                lower=QWidget();right.addWidget(lower);grid=QVBoxLayout(lower)
                grid.setContentsMargins(0,3,0,0)
                self.lookup=combo(['波长 → 频率','频率 → 波长','模态概览'])
                self.unit=QLabel('波长 (mm)')
                self.lookup.setToolTip("曲折线圈也称蛇形线圈。λJ 为完整空间周期。")
                self.entry=QLineEdit(self.lists[0])
                self.entry.setPlaceholderText('多个数值以逗号或空格分隔')
                self.go=button('查询',self.run);self.go.setObjectName('primary')
                row(grid,'曲折线圈查询',self.lookup,self.unit,self.entry,self.go)
                grid.addWidget(table)
                self.entry.returnPressed.connect(self.run)
                self.entry.textEdited.connect(lambda _:self.tables[2].setRowCount(0))
                self.lookup.currentIndexChanged.connect(self.switch_lookup)
            else:right.addWidget(table)
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            table.setAlternatingRowColors(True);table.horizontalHeader().setResizeContentsPrecision(-1)
            right.setSizes([420,300]);tab.setSizes([390,1050]);tab.setStretchFactor(1,1)
            method.currentIndexChanged.connect(self.change)
        self.build_shape_page()
        self.apply_size(self.font_size.value(),False)
        self.font_size.valueChanged.connect(self.apply_size)
        row(box,'可选曲线文件（不参与解析求解）',self.path,button('浏览…',self.browse),button('应用文件',lambda:self.load(False,True)))
        self.tabs.currentChanged.connect(self.run)
        self.tol.editingFinished.connect(self.run)
        for w in [self.d,self.F]:w.editingFinished.connect(lambda:self.load(bool(self.src),reuse=True))
        self.load(True)
        self.tabs.setCurrentIndex(2)
    def apply_size(self,size,save=True):
        self.plot_size=f'{size}pt'
        QApplication.instance().setStyleSheet(STYLE.replace('@size@',str(size)).replace('@title@',str(size+2)))
        font=self.font()
        font.setPointSize(size)
        for plot in [*self.plots,self.shape_plot]:
            for side in ('bottom','left'):
                axis=plot.getAxis(side)
                axis.setStyle(tickFont=font)
                axis.setLabel(axis.labelText,**{'font-size':self.plot_size})
            item=plot.plotItem
            if item.legend is not None:
                item.legend.setLabelTextSize(self.plot_size)
            if item.titleLabel.text:
                plot.setTitle(item.titleLabel.text,color='#284465',size=self.plot_size)
        for table in [*self.tables,self.shape_table]:
            table.verticalHeader().setDefaultSectionSize(max(30,table.fontMetrics().height()+10))
            table.resizeColumnsToContents()
        if save:
            self.settings.setValue('fontSize',size)
            self.settings.sync()

    def build_shape_page(self):
        tab=QSplitter();self.tabs.addTab(tab,'波结构')
        scroll=QScrollArea();scroll.setWidgetResizable(True);tab.addWidget(scroll)
        panel=QWidget();scroll.setWidget(panel);left=QVBoxLayout(panel)
        title=QLabel('选定频率 · 板厚方向位移');title.setObjectName('title');left.addWidget(title)
        form=QFormLayout();left.addLayout(form)
        self.shape_mode=combo([]);form.addRow('目标模态',self.shape_mode)
        self.shape_frequency=QLineEdit('1.0');form.addRow('频率 (MHz)',self.shape_frequency)
        action=button('计算并绘制波结构',self.run_shapes);action.setObjectName('primary');left.addWidget(action)
        hint=QLabel('位移按最大绝对振幅归一化。Lamb 波显示面内 Ux 和离面 Uz；SH 波显示 Uy。同一频率存在多个交点时分别绘制。')
        hint.setWordWrap(True);left.addWidget(hint)
        self.shape_note=QLabel();self.shape_note.setWordWrap(True);self.shape_note.setObjectName('note');left.addWidget(self.shape_note);left.addStretch()
        right=QSplitter(Qt.Orientation.Vertical);tab.addWidget(right)
        self.shape_plot=pg.PlotWidget(background='w');localize_plot(self.shape_plot);right.addWidget(self.shape_plot)
        self.shape_plot.addLegend(offset=(-10,10),colCount=2,brush='#ffffffdd',labelTextColor='#183347')
        self.shape_plot.setLabel('bottom','归一化位移振幅');self.shape_plot.setLabel('left','厚度坐标 z (mm)')
        self.shape_plot.showGrid(x=True,y=True,alpha=.22)
        self.shape_table=QTableWidget();right.addWidget(self.shape_table)
        self.shape_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.shape_table.setAlternatingRowColors(True);self.shape_table.horizontalHeader().setResizeContentsPrecision(-1)
        right.setSizes([600,220]);tab.setSizes([390,1050]);tab.setStretchFactor(1,1)
        self.shape_frequency.returnPressed.connect(self.run_shapes)
    def refresh_shape_modes(self):
        old=self.shape_mode.currentData();self.shape_mode.blockSignals(True);self.shape_mode.clear()
        for mode in self.data:self.shape_mode.addItem(mode_label(mode),mode)
        self.shape_mode.setCurrentIndex(self.shape_mode.findData(old) if old in self.data else 0)
        self.shape_mode.blockSignals(False)
    def run_shapes(self):
        plot=self.shape_plot;table=self.shape_table;note=self.shape_note
        plot.clear();table.setRowCount(0);note.clear()
        try:
            if not self.src:raise ValueError('波结构仅适用于解析计算。请先点击“计算并应用至全部页面”，不要直接使用外部曲线文件。')
            mode=self.shape_mode.currentData()
            if mode not in self.data:raise ValueError('请选择有效模态')
            f=num(self.shape_frequency)
            if f>self.limit:raise ValueError('输入频率超过当前频率上限')
            found=list(hits(self.data,f,self.limit,1,mode))
            if not found:raise ValueError('该模态在所选频率下没有实波数交点')
            plot.addLine(x=0,pen=pg.mkPen('#8b98a5',style=Qt.PenStyle.DashLine))
            rows=[];max_traction=0.;max_phase=0.
            for j,(name,k,cg) in enumerate(found):
                shape=displacement_shape(self.src[1],self.depth,k,f,mode)
                z=shape['z_mm']
                for component,values in shape['components'].items():
                    label={'Ux':'Ux（面内）','Uz':'Uz（离面）','Uy':'Uy（SH）'}[component]
                    style=Qt.PenStyle.SolidLine if component!='Uz' else Qt.PenStyle.DashLine
                    plot.plot(values,z,pen=pg.mkPen(colors[j%len(colors)],width=2,style=style),
                              name=f'{label} · k = {k:.5g}')
                cp=tau*1000*f/k if k>1e-12 else inf
                rows.append((mode,f,k,cp,cg,shape['traction_error']))
                max_traction=max(max_traction,shape['traction_error']);max_phase=max(max_phase,shape['phase_error'])
            cols='模态|频率 (MHz)|波数 (rad/mm)|相速度 (m/s)|群速度 (m/s)|自由表面残差'.split('|')
            table.setColumnCount(len(cols));table.setHorizontalHeaderLabels(cols);table.setRowCount(len(rows))
            for r,vals in enumerate(rows):
                for j,x in enumerate(vals):
                    table.setItem(r,j,result_item(x))
            table.resizeColumnsToContents()
            plot.setTitle(f'{mode_label(mode)} · f = {f:g} MHz · 板厚 {self.depth:g} mm',color='#284465',size=self.plot_size)
            plot.autoRange();plot.setYRange(-self.depth/2,self.depth/2,padding=0)
            note.setText(self.source+f'\n共 {len(rows)} 个同频交点，厚度采样 201 点。位移幅值不是 EMAT 实际激励幅值。'
                         f'\n最大自由表面相对残差 = {max_traction:.3g}；相位实数化残差 = {max_phase:.3g}')
        except Exception as e:note.setText(error_text(e))
    def warn(self,e):QMessageBox.warning(self,'提示',error_text(e))
    def fill(self,key):
        if key:
            for k,x in zip(['name','E','nu','rho'],[key]+{**PRESETS,**self.custom}[key]):self.controls[2][k].setText(str(x))
    def params(self):
        p=[float(self.controls[2][k].text()) for k in ('E','nu','rho')]
        speeds(*p);return p
    def commit(self,d,key):
        STORE.parent.mkdir(parents=True,exist_ok=True)
        tmp=STORE.with_suffix('.tmp');tmp.write_text(json.dumps(checklib(d),ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(STORE)
        self.custom=d
        self.material.clear();self.material.addItems(list(PRESETS)+list(d));self.material.setCurrentText(key)
    def save(self):
        try:
            key=self.controls[2]['name'].text().strip()
            if not key or key in PRESETS:raise ValueError('请填写新的材料名称，预置材料只读')
            if key in self.custom and QMessageBox.question(self,'覆盖',key+' 已存在，覆盖？')!=QMessageBox.StandardButton.Yes:return
            self.commit({**self.custom,key:self.params()},key)
        except Exception as e:self.warn(e)
    def remove(self):
        key=self.material.currentText()
        if key in self.custom and QMessageBox.question(self,'删除',key+'？')==QMessageBox.StandardButton.Yes:
            try:self.commit({k:v for k,v in self.custom.items() if k!=key},next(iter(PRESETS)))
            except Exception as e:self.warn(e)
    def exportlib(self):
        path=QFileDialog.getSaveFileName(self,'导出自定义材料', '自定义材料.json','材料库 (*.json)')[0]
        if path:
            try:Path(path).write_text(json.dumps(self.custom,ensure_ascii=False,indent=2),encoding='utf8')
            except Exception as e:self.warn(e)
    def importlib(self):
        path=QFileDialog.getOpenFileName(self,'导入自定义材料','','材料库 (*.json)')[0]
        if path:
            try:
                d=checklib(json.loads(Path(path).read_text(encoding='utf-8-sig')))
                if self.custom.keys() & d.keys() and QMessageBox.question(self,'导入','覆盖同名材料？')!=QMessageBox.StandardButton.Yes:return
                self.commit({**self.custom,**d},next(iter(d),next(iter(PRESETS))))
            except Exception as e:self.warn(e)
    def export(self):
        if not self.data:return
        path,fmt=QFileDialog.getSaveFileName(self,'导出曲线','频散曲线','逗号分隔文件 (*.csv);;工作簿 (*.xlsx)')
        if path:
            if not Path(path).suffix:path+='.xlsx' if 'xlsx' in fmt else '.csv'
            try:save_curves(path,self.data,self.source,self.depth,self.limit)
            except Exception as e:self.warn(e)
    def browse(self):
        p=QFileDialog.getOpenFileName(self,'选择频散曲线文件',str(HOME),'曲线文件 (*.csv *.xlsx *.xls);;逗号分隔文件 (*.csv);;工作簿 (*.xlsx *.xls)')[0]
        if p:
            selected=Path(p)
            self.path.setText(str(selected.relative_to(HOME) if selected.is_relative_to(HOME) else selected))
    def load(self,analytic,force=False,reuse=False):
        try:
            self.depth=d=num(self.d);self.limit=F=num(self.F)
            if analytic:
                if self.src and reuse:name,p=self.src
                else:name,p=self.controls[2]['name'].text().strip(),self.params()
                cap=self.applied_cp if reuse and self.src else float(self.cpmax.text())
                if not isfinite(cap) or cap<0:raise ValueError('请输入非负相速度上限，0 表示不限')
                self.data=solve(p,d,F,cp_max=cap)
                self.applied_cp=cap
                self.src=(name,p);self.source=f'解析 · {name} · E = {p[0]:g} GPa · ν = {p[1]:g} · ρ = {p[2]:g} kg/m³' + (f' · 相速度 ≤ {cap:g} m/s' if cap else ' · 相速度不限')
            else:
                path=self.active_file if reuse and hasattr(self,'active_file') else HOME / self.path.text().strip().strip(chr(34))
                self.data,fixed=read_curves(path,d,force)
                self.active_file=path
                if fixed is not None:
                    self.depth=fixed
                    self.d.setText(str(fixed))
                self.src=None;self.source=Path(path).suffix[1:].upper()+' · '+Path(path).name
            locked=not analytic and fixed is not None
            self.d.setReadOnly(locked)
            self.d.setToolTip('板厚来自文件，切换到解析计算后可编辑' if locked else '')
            if locked:self.source+=f' · 文件板厚 {self.depth:g} mm'
            self.status.setText(('解析计算 · 自适应' if analytic else ('文件 · 解析校正' if hasattr(next(iter(self.data.values())), 'model') else '文件 · 插值')) + f'  |  {len(self.data)} 个模态');self.status.setToolTip(self.source)
            self.reset_modes()
            self.refresh_shape_modes()
            for i,fields in enumerate(self.controls):
                for key in ('M','N'):
                    if key not in fields:continue
                    w=fields[key];old=w.currentData();w.blockSignals(True);w.clear()
                    for mode in self.data:w.addItem(mode_label(mode),mode)
                    w.setCurrentIndex(w.findData(old) if old in self.data else (min(2,len(self.data)-1) if key=='N' else 0));w.blockSignals(False)
            self.run()
        except Exception as e:
            self.data={};self.reset_modes();self.refresh_shape_modes();self.status.setText('加载失败')
            for t,g,n in zip(self.tables,self.plots,self.notes):t.setRowCount(0);g.clear();n.clear()
            self.warn(e)
    def reset_modes(self):
        chosen={m for m,w in self.checks.items() if w.isChecked()}
        show_all=len(chosen)==len(self.checks)
        for w in self.checks.values():
            self.mode_grid.removeWidget(w)
            w.hide()
            w.deleteLater()
        self.checks={}
        for j,m in enumerate(self.data):
            w=QCheckBox(mode_label(m))
            w.setChecked(show_all or m in chosen)
            w.toggled.connect(self.selection_changed)
            self.mode_grid.addWidget(w,j//3,j%3)
            self.checks[m]=w
        self.update_count()
    def update_count(self):
        self.count.setText(f'显示模态 {sum(w.isChecked() for w in self.checks.values())}/{len(self.checks)}')
    def select_modes(self,state):
        for w in self.checks.values():
            w.blockSignals(True)
            w.setChecked(state)
            w.blockSignals(False)
        self.selection_changed()
    def selection_changed(self,*args):
        self.update_count()
        if self.tabs.currentIndex()==2:self.run()
    def switch_lookup(self,index):
        if self.lastmethod<2:self.lists[self.lastmethod]=self.entry.text()
        self.lastmethod=index
        for w in (self.unit,self.entry,self.go):w.setVisible(index<2)
        if index<2:
            self.unit.setText(['波长 (mm)','频率 (MHz)'][index])
            self.entry.setText(self.lists[index])
        self.run()
    def change(self,*args):
        self.run()
    def run(self,*args,nearest=False):
        if not self.data:return
        i=self.tabs.currentIndex()
        if i==3:self.run_shapes();return
        method=self.method[i].currentIndex()
        plot=self.plots[i];table=self.tables[i];note=self.notes[i]
        plot.clear();table.setRowCount(0);note.clear()
        F=self.limit
        shown={m:x for m,x in self.data.items() if self.checks[m].isChecked()} if i==2 else self.data
        try:
            if i==2:
                head='模态|最低频率 (MHz)|最高频率 (MHz)|最大波数 (rad/mm)|采样点数'
                rows=[];dots=[];lines=[];active=list(self.data)
                info='材料：'+self.src[0] if self.src else self.source
                if self.src:
                    cl,ct=speeds(*self.src[1]);info+=f'\n纵波声速 = {cl:.3f} m/s\n横波声速 = {ct:.3f} m/s\n自适应加密 · 解析求根 · 隐函数求导'
                else:info+='\n当前显示文件曲线，请点击计算以应用材料。'
                direction=self.lookup.currentIndex()
                if direction<2:
                    try:
                        _,rows,points,_,_,summary=query(shown,F,0,2,direction,{'list':self.entry.text()})
                        info+='\n'+summary
                        dots=[(f,(k,rec[3],rec[4])[method]) for (f,k),rec in zip(points,rows)
                              if isfinite(rec[method+2] if method else k) ]
                    except ValueError as e:
                        rows=[];info+='\n'+error_text(e)
                    head='线圈空间周期 (mm)|波数 (rad/mm)|模态频率 (MHz)|模态|相速度 (m/s)|群速度 (m/s)'
                    rows=[(period,k,f,m,cp,cg) for (period,f,m,cp,cg),(_,k) in zip(rows,points)] if rows else []
                elif direction==2:
                    for m,(k,f,c) in shown.items():
                        ok=f<=F
                        if ok.any():rows.append((m,min(f[ok]),max(f[ok]),max(k[ok]),int(ok.sum())))
            else:
                self.near.setEnabled(bool(self.method[0].currentIndex()))
                v={}
                for key,w in self.controls[i].items():
                    enabled=not ((i==0 and key=='M' and method) or (i==1 and ((key in ['x','y'])!=bool(method))))
                    w.setEnabled(enabled)
                    if enabled:v[key]=w.currentData() if isinstance(w,QComboBox) else w.text() if key=='list' else num(w,key=='f')
                v.setdefault('M',None)
                head,rows,dots,lines,active,info=query(self.data,F,num(self.tol,True),i,method,v,nearest)
            if i==2 and not shown:info='未选择模态，请勾选需要显示的模态。'
            note.setText(info+f'\n共 {len(rows)} 条结果')
            plot.setLabel('left',methods[2][method if i==2 else 0],**{'font-size':self.plot_size})
            plot.setTitle(self.source if shown else '请勾选要显示的模态',color='#284465',size=self.plot_size)
            for j,(m,(k,f,c)) in enumerate(shown.items()):
                ok=f<=F;y=k
                if i==2 and method:
                    if method==1:
                        y=tau*1000*f/np.where(k>0,k,np.nan);ok=ok & (k>0)
                    else:y=c
                pen=pg.mkPen(colors[active.index(m)%len(colors)],width=2) if m in active else pg.mkPen('#acb6c4')
                plot.plot(f[ok],y[ok],pen=pen,name=mode_label(m),connect='finite')
            for val,col in zip(lines,['#d23e28','#215fc8']):
                plot.addLine(y=val,pen=pg.mkPen(col,style=Qt.PenStyle.DashLine))
            if dots:
                if i==0 and method or i==1:
                    for a,b in zip(dots[::2],dots[1::2]):plot.plot([a[0],b[0]],[a[1],b[1]],pen=pg.mkPen('#445566',style=Qt.PenStyle.DotLine))
                plot.plot(*zip(*dots),pen=None,symbol='o',symbolSize=8,symbolBrush='#e05324',symbolPen='w')
            plot.autoRange();plot.setXRange(0,F,padding=0)
            cols=head.split('|');table.setColumnCount(len(cols));table.setHorizontalHeaderLabels(cols)
            table.setRowCount(len(rows))
            for r,vals in enumerate(rows):
                for j,x in enumerate(vals):
                    item=result_item(x)
                    if i==2 and j==(0 if direction==2 else 3):item.setForeground(QColor(colors[active.index(vals[j])%len(colors)]))
                    if (i==0 and j in ((3,6) if method else (1,2))) or (i==1 and j in (1,2,3,4)) or (i==2 and direction<2 and j<3):item.setBackground(QColor('#e1efff'))
                    table.setItem(r,j,item)
            table.resizeColumnsToContents()
            if i==2 and method==1 and self.src and self.applied_cp:
                plot.setYRange(0,self.applied_cp,padding=0)
        except Exception as e:note.setText(error_text(e))
if __name__=='__main__':
    app=QApplication(sys.argv);install(app)
    app.setStyle('Fusion')
    if '--check' in sys.argv:
        def fail(self,e):raise e
        App.warn=fail
        win=App()
        assert all(win.tabs.widget(2).isAncestorOf(w) for w in (win.d,win.tol,win.F))
        assert win.src and 'A0' in win.data
        import tempfile
        win.select_modes(False)
        assert not win.plots[2].listDataItems() and not win.tables[2].rowCount()
        for m in ['A0','S0']:win.checks[m].click()
        assert [line.name() for line in win.plots[2].listDataItems() if line.name()]==['A0','S0']
        assert {win.tables[2].item(r,3).text() for r in range(win.tables[2].rowCount())}=={'A0','S0'}
        win.select_modes(True)
        win.F.setText('15');win.load(True)
        win.tabs.setCurrentIndex(3)
        win.shape_mode.setCurrentText('S1')
        win.shape_frequency.setText('1.867550')
        win.run_shapes()
        assert win.shape_table.rowCount()==2,win.shape_note.text()
        win.shape_frequency.setText('1.0')
        win.tabs.setCurrentIndex(2)
        win.F.setText('3')
        win.cpmax.setText('6000');win.load(True)
        assert all(np.all(tau*1000*f<=6000*k+1e-7) for k,f,c in win.data.values())
        win.method[2].setCurrentIndex(1)
        assert abs(win.plots[2].viewRange()[1][1]-6000)<1e-5
        win.cpmax.setText('0');win.load(True)
        assert win.data['SH1'][0][0]==0
        original=win.path.text()
        with tempfile.TemporaryDirectory() as tmp:
            for ext in ['csv','xlsx']:
                file=Path(tmp)/('测试.'+ext)
                save_curves(file,win.data,win.source,win.depth,win.limit)
                win.path.setText(str(file));win.load(False,True)
                assert win.d.isReadOnly() and 'A0' in win.data and win.tables[2].rowCount()
        win.path.setText(original)
        win.load(False,True)
        assert len(win.data)==15 and win.active_file==HOME/'DispersionCurves1.5mm.xlsx'
        for name in [None,*PRESETS]:
            if name:
                win.material.setCurrentText(name);win.load(True)
                assert 'SH0' in win.data
            for i in range(3):
                win.tabs.setCurrentIndex(i)
                for j in range(len(methods[i])):
                    win.method[i].setCurrentIndex(j);win.run()
                    if i==2:
                        for q in [1,2,0]:
                            win.lookup.setCurrentIndex(q)
                            assert win.tables[2].rowCount()>0
                    assert '条结果' in win.notes[i].text(),win.notes[i].text()
        win.tabs.setCurrentIndex(3)
        for mode in ['A0','S0','SH0']:
            win.shape_mode.setCurrentText(mode);win.shape_frequency.setText('1.0');win.run_shapes()
            assert win.shape_table.rowCount()>0,win.shape_note.text()
            assert len(win.shape_plot.listDataItems())>0
        sys.exit(0)
    win=App();win.show()
    sys.exit(app.exec())
