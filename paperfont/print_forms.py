from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from form import PAGES,CORNERS,center,mark,CODES
root=Path(__file__).resolve().parents[1]
pdfmetrics.registerFont(TTFont('cn','C:/Windows/Fonts/msyh.ttc',subfontIndex=0))
pdfmetrics.registerFont(TTFont('cnB','C:/Windows/Fonts/msyhbd.ttc',subfontIndex=0))
def rect(x,y,w,h,fill=False):
    c.rect((x-w/2)*mm,(297-y-h/2)*mm,w*mm,h*mm,fill=int(fill),stroke=int(not fill))
def text(x,y,t,size,bold=False,align='L',gray=.12):
    c.setFillGray(gray)
    c.setFont('cnB' if bold else 'cn',size)
    {'L':c.drawString,'M':c.drawCentredString,'R':c.drawRightString}[align](x*mm,(297-y)*mm,t)
def make(path,pages):
    global c
    c=canvas.Canvas(str(path),pagesize=A4)
    c.setTitle('个人笔迹采集表 | PF01')
    for j in pages:
        c.setFillGray(0)
        for x,y in CORNERS:rect(x,y,5,5,True)
        for i,b in enumerate(CODES[j]):
            if b=='1':rect(*mark(i),2.8,2.8,True)
        text(18,15,'个人笔迹采集表',17,True)
        text(192,14.8,['01    常用字与基本结构','02    偏旁变化与复杂字'][j],12,True,'R')
        text(18,22,'看格子上方的字，在下方空格内写一次。用黑色笔，按平时习惯自然连笔，四边留一点空。',9.5)
        text(18,27.5,'不必描摹或刻意写工整。可以跳格，写错直接留着，别在原字上涂改。',9,gray=.32)
        c.setStrokeGray(.68)
        c.setLineWidth(.48)
        for i,ch in enumerate(PAGES[j]):
            x,y=center(i)
            text(x,y-9.15,ch,14,False,'M')
            rect(x,y,15,15)
        text(59,286.2,'PF01   /   整页扫描 300 dpi 或垂直拍照，保留四角黑块和左下方页码标记。',8.6,gray=.26)
        text(191,286.2,'%02d / 02'%(j+1),9,True,'R')
        c.showPage()
    c.save()
dest=root/'output/pdf'
dest.mkdir(exist_ok=True,parents=True)
make(dest/'PaperFont_A4.pdf',[0,1])
make(dest/'PaperFont_A4_100.pdf',[0])
