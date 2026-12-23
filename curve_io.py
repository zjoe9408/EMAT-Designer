"""Round-trip exports, including 2.1 CSV files."""
from pathlib import Path
from math import isfinite,tau
import csv
import numpy as np
from engine import workbook

HEADER=['source','d_mm','mode','f_MHz','k_rad_mm','cp_m_s','cg_m_s']
def records(data,source,depth,limit):
    yield HEADER
    for mode,(k,f,g) in data.items():
        for x,y,z in zip(k,f,g):
            if y<=limit:
                yield [source,depth,mode,float(y),float(x),float(tau*y*1000/x) if x else None,float(z) if isfinite(z) else None]

def save_curves(path,data,source,depth,limit):
    path=Path(path)
    if not any(np.any(f<=limit) for _,f,_ in data.values()):
        raise ValueError('当前频率范围内没有曲线可导出')
    rows=records(data,source,depth,limit)
    if path.suffix.lower()=='.csv':
        with path.open('w',newline='',encoding='utf-8-sig') as file:
            csv.writer(file).writerows(rows)
    elif path.suffix.lower()=='.xlsx':
        import openpyxl
        book=openpyxl.Workbook(write_only=True)
        sheet=book.create_sheet('Dispersion')
        sheet.freeze_panes='D2'
        for i,width in zip('ABCDEFG',[48,12,14,22,22,22,22]):sheet.column_dimensions[i].width=width
        for row in rows:
            sheet.append(row)
        book.save(path)
    else:raise ValueError('请保存为 .csv 或 .xlsx')

def parse(rows,header):
    cols=[header.index(h) for h in ('d_mm','mode','f_MHz','k_rad_mm','cg_m_s')]
    data={};depth=None
    for n,row in enumerate(rows,2):
        if not any(str(x or '').strip() for x in row):continue
        try:
            d,m,f,k,g=[row[i] for i in cols]
            d,f,k=float(d),float(f),float(k)
            g=float(g) if g not in (None,'') else np.nan
            m=str(m or '').strip()
            if not m or not all(map(isfinite,(d,f,k))) or d<=0 or min(f,k)<0 or np.isinf(g):raise ValueError
        except (TypeError,ValueError,IndexError):
            raise ValueError(f'第 {n} 行的板厚、模态、频率、波数或群速度无效') from None
        if depth is not None and d!=depth:raise ValueError(f'第 {n} 行板厚不一致，请每个文件仅保存一种板厚')
        depth=d
        data.setdefault(m,[]).append((k,f,g))
    if not data:raise ValueError('文件没有有效数据')
    return {m:np.array(v,dtype=float).T for m,v in data.items()},depth

def read_curves(path,d,force=False):
    path=Path(path)
    ext=path.suffix.lower()
    if ext=='.csv':
        with path.open(encoding='utf-8-sig',newline='') as file:
            rows=csv.reader(file)
            header=[s.strip() for s in next(rows,[])]
            if not set(HEADER[1:5]+['cg_m_s'])<=set(header):
                raise ValueError('请选择软件导出的 CSV，需要 d_mm、mode、f_MHz、k_rad_mm、cg_m_s 列')
            return parse(rows,header)
    if ext=='.xlsx':
        import openpyxl
        book=openpyxl.load_workbook(path,read_only=True,data_only=True)
        try:
            rows=iter(book.worksheets[0].values)
            header=[str(s).strip() for s in next(rows,[])]
            if 'd_mm' in header and 'mode' in header:
                return parse(rows,header)
        finally:book.close()
    elif ext!='.xls':raise ValueError('请选择 CSV、XLSX 或 XLS 文件')
    return workbook(path,d,force),None

