"""Chinese display helpers. Keep file keys and material IDs unchanged."""
from PySide6.QtCore import QTranslator,QLibraryInfo
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget,QLabel,QAbstractButton
import re,json

def install(app):
    app.zh=QTranslator(app)
    folder=QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if app.zh.load('qtbase_zh_CN',folder):app.installTranslator(app.zh)

def mode_label(s):
    return re.sub(r'^Mode(\d+)$',r'模态 \1',str(s))

def error_text(err):
    if isinstance(err,FileNotFoundError):return '找不到文件，请检查文件名和路径。'
    if isinstance(err,PermissionError):return '无法访问文件，请关闭占用该文件的程序并检查读写权限。'
    if isinstance(err,json.JSONDecodeError):return '材料库格式错误，请检查所选文件。'
    if isinstance(err,UnicodeError):return '文件编码错误，请使用 UTF-8 编码。'
    msg=str(err)
    if msg.startswith('could not convert string to float'):return '请输入有效数字，多个数值请用逗号或空格分隔。'
    if re.search('[一-龥]',msg):return msg
    if isinstance(err,OSError):return '文件读写失败，请检查路径和可用空间。'
    return '操作失败，请检查输入参数或文件格式。'

TERMS=dict(line.split('|',1) for line in """ViewBox options|视图选项
View All|显示全部
X axis|横轴
Y axis|纵轴
Mouse Mode|鼠标操作方式
3 button|三键模式
1 button|单键模式
Link Axis:|关联坐标轴
Auto|自动
Manual|手动
Invert Axis|反转坐标轴
Mouse Enabled|启用鼠标操作
Visible Data Only|仅可见数据
Auto Pan Only|仅自动平移
Plot Options|绘图选项
Transforms|变换
Downsample|降采样
Average|平均
Alpha|透明度
Grid|网格
Points|数据点
Log X|横轴对数刻度
Log Y|纵轴对数刻度
Y vs. Y'|函数与导数的关系
Power Spectrum (FFT)|功率谱（快速傅里叶变换）
Subtract Mean|减去均值
Clip to View|仅绘制可见范围
Max Traces:|最大曲线数
Peak|峰值
Forget hidden traces|忽略隐藏曲线
Mean|均值
Subsample|抽取样本
Show X Grid|显示横轴网格
Show Y Grid|显示纵轴网格
Opacity|不透明度
Export...|导出图形…
Plot options|绘图选项
Entire Scene|整个场景
Plot|曲线图
Export|导出
Copy|复制
Close|关闭
Item to export|导出对象
Export format|导出格式
Export options|导出选项
Image File (PNG, TIF, JPG, ...)|位图（PNG、TIF、JPG 等）
Scalable Vector Graphics (SVG)|可缩放矢量图（SVG）
CSV of original plot data|原始曲线数据（CSV）
width|宽度
height|高度
antialias|抗锯齿
background|背景色
invertValue|反转明暗
precision|精度
separator|分隔符
columnMode|列模式
includeheader|包含表头""".splitlines())

def localize_plot(plot):
    for menu in [plot.getViewBox().menu,plot.plotItem.ctrlMenu]:
        menu.setTitle(TERMS.get(menu.title(),menu.title()))
        for w in menu.findChildren(QAction)+menu.findChildren(QAbstractButton)+menu.findChildren(QLabel):
            if w.text() in TERMS:w.setText(TERMS[w.text()])
    for action in plot.scene().contextMenu:
        if action.text() in TERMS:action.setText(TERMS[action.text()])

    tips={
        'clipToViewCheck':'仅绘制当前视野内的曲线，适用于横坐标等间距的数据。',
        'maxTracesCheck':'限制同时显示的曲线数量。','peakRadio':'保留各段的最大值和最小值，绘制较慢。',
        'maxTracesSpin':'设置同时显示的最大曲线数。','forgetTracesCheck':'释放隐藏曲线的数据，之后无法直接恢复显示。',
        'meanRadio':'每组采样点取平均值。','subsampleRadio':'每组取第一个采样点，速度快但精度较低。',
        'autoDownsampleCheck':'按可见范围自动降采样，适用于等间距数据。','downsampleSpin':'设置绘图时的降采样间隔。',
        'averageGroup':'显示所选曲线的平均值。','linkCombo':'与另一视图同步坐标轴范围。',
        'autoPercentSpin':'自动缩放时显示的数据百分比。','autoRadio':'根据数据自动调整坐标范围。',
        'manualRadio':'手动指定显示范围，关闭自动缩放。','minText':'坐标轴最小值','maxText':'坐标轴最大值',
        'invertCheck':'反转坐标轴方向。','mouseCheck':'用鼠标平移和缩放。','visibleOnlyCheck':'仅按另一坐标轴可见范围内的数据缩放。',
        'autoPanCheck':'平移到数据中心并保持缩放比例。'}
    for menu in [plot.getViewBox().menu,plot.plotItem.ctrlMenu]:
        for w in menu.findChildren(QWidget):
            if w.objectName() in tips:w.setToolTip(tips[w.objectName()])
    scene=plot.scene()
    for action in scene.contextMenu:
        if action.text()=='导出图形…':
            action.triggered.connect(lambda checked=False:export_labels(scene.exportDialog))

def export_labels(d):
    if d is None:return
    extra={'Item to export:':'导出对象','Matplotlib Window':'Matplotlib 绘图窗口','scaling stroke':'线宽随图形缩放',
           'comma':'逗号','tab':'制表符','(x,y) per plot':'每条曲线独立保存横纵坐标','(x,y,y,y) for all plots':'所有曲线共用横坐标',
           'params':'参数','ViewBox':'绘图区'}
    translate={**TERMS,**extra}
    def refresh(*args):
        for w in d.findChildren(QLabel)+d.findChildren(QAbstractButton):
            if w.text() in translate:w.setText(translate[w.text()])
        for i in range(d.ui.formatList.count()):
            item=d.ui.formatList.item(i)
            item.setText(translate.get(item.text(),item.text()))
        def tree(item):
            if item.text(0) in translate:item.setText(0,translate[item.text(0)])
            for i in range(item.childCount()):tree(item.child(i))
        tree(d.ui.itemTree.invisibleRootItem())
        exp=getattr(d,'currentExporter',None)
        params=exp.parameters() if exp else None
        if params is not None:
            for param in params.children():
                if param.name() in translate:param.setOpts(title=translate[param.name()])
                options=param.opts.get('limits')
                if isinstance(options,list) and options and all(o in translate for o in options):
                    param.setLimits({translate[o]:o for o in options})
    d.setWindowTitle('导出图形')
    if not getattr(d,'zh_ready',False):
        d.ui.formatList.currentItemChanged.connect(refresh)
        d.ui.itemTree.currentItemChanged.connect(refresh)
        d.zh_ready=True
    refresh()
