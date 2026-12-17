"""Locate independent cells using the four corner marks and PF01 page code."""
from pathlib import Path
import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageOps
from form import PAGES,CORNERS,CODES,center,mark
HERE=Path(__file__).resolve().parent
def rectify(im):
    import cv2
    a=np.array(ImageOps.exif_transpose(im).convert('L'))
    scale=1900/max(a.shape)
    if scale>2.5:raise ValueError('Scan resolution too low')
    g=cv2.resize(a,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    h,w=g.shape
    candidates=[]
    for t in [90,135]:
        bw=cv2.threshold(g,t,255,cv2.THRESH_BINARY_INV)[1]
        contours=cv2.findContours(bw,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
        for cnt in contours:
            x,y,u,v=cv2.boundingRect(cnt)
            if 15<=min(u,v) and max(u,v)<66 and .58<u/v<1.72 and cv2.contourArea(cnt)>.57*u*v:
                candidates.append([x+u/2,y+v/2])
        if len(candidates)<4:continue
        p=np.float32(candidates)
        corners=np.float32([p[np.argmin(((p-q)**2).sum(1))] for q in [(0,0),(w,0),(w,h),(0,h)]])
        if cv2.contourArea(corners)<.31*h*w:continue
        for r in range(4):
            H=cv2.getPerspectiveTransform(np.roll(corners,r,axis=0)/scale,np.float32(CORNERS)*10)
            # Only decode the footer until the orientation is known.
            tile=cv2.warpPerspective(a,np.array([[1.,0,-180],[0,1,-2820],[0,0,1]])@H,(360,60),borderValue=255)
            bits=''
            for i in range(8):
                x=mark(i)[0]*10-180
                bits+=str(int(np.median(tile[22:38,x-8:x+8])<132))
            if bits in CODES:
                return CODES.index(bits),cv2.warpPerspective(a,H,(2100,2970),borderValue=255)
    raise ValueError('PF01 page not identified. Keep all four corners and footer visible.')
def extract(img):
    import cv2
    page,a=rectify(img)
    samples={};skipped={}
    for i,c in enumerate(PAGES[page]):
        u,v=center(i);x=round(u*10);y=round(v*10)
        tile=a[y-68:y+68,x-68:x+68].astype('f')
        tile=np.minimum(255,tile*248/max(100,np.percentile(tile,90))).astype('uint8')
        _,labels,stats,_=cv2.connectedComponentsWithStats((tile<150).astype('uint8'),8)
        keep=stats[:,4]>=7;keep[0]=False
        mask=keep[labels]
        pts=np.argwhere(mask)
        if len(pts)<36 or np.ptp(pts,axis=0).max()<15:reason='empty'
        elif pts.min()<=1 or pts.max()>=134:reason='edge'
        elif len(pts)>5500:reason='dense'
        else:
            tile[(tile<150)&~mask]=255
            samples[c]=Image.fromarray(tile)
            continue
        skipped[c]=reason
    return page,samples,skipped
def collect():
    folder=HERE/'inbox'
    folder.mkdir(exist_ok=True)
    out=HERE.parent/'build/paperfont'
    result={};log={};pages=set()
    ignored=(HERE/'skip.txt').read_text(encoding='utf-8-sig') if (HERE/'skip.txt').exists() else ''
    for f in sorted(folder.iterdir()):
        if f.suffix.lower() not in ['.png','.jpg','.jpeg','.tiff','.tif','.bmp']:continue
        try:
            with Image.open(f) as im:
                if getattr(im,'n_frames',1)!=1:raise ValueError('One page per image required')
                page,items,skips=extract(im)
        except Exception as e:raise RuntimeError(f.name+' '+str(e)) from e
        if page in pages:raise ValueError('Duplicate page '+str(page+1))
        pages.add(page)
        for c in list(items):
            if c in ignored:del items[c];skips[c]='excluded'
        result.update(items)
        sheet=Image.new('RGB',(1100,1200),'white')
        d=ImageDraw.Draw(sheet)
        font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
        for i,c in enumerate(PAGES[page]):
            x=i%10*110;y=i//10*120
            if c in items:sheet.paste(items[c].resize((94,94)),(x+4,y+22))
            d.text((x+4,y),c+' '+skips.get(c,''),font=font,fill='red' if c in skips else '#116357')
        sheet.save(out/('page%d.png'%(page+1)))
        log[f.name]=dict(page=page+1,accepted=''.join(items),skips=skips)
        print('Sheet',page+1,'accepted',len(items),'skipped',len(skips),flush=True)
        if not items:raise ValueError('No usable writing found in '+f.name)
    (out/'sheets.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf8')
    return result
