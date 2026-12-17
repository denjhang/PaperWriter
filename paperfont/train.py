"""Paper-only training. Run using the local PyTorch environment."""
import sys, json, zipfile, time, struct, io
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'paperfont'
OUT=ROOT/'build/paperfont'
OUT.mkdir(parents=True,exist_ok=True)
from gfont_io import encode_entry,decode_entry,load_base,hw_to_gfont
def read(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,o): p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf8')
def norm(a): return (a-(a.min(0)+a.max(0))/2)/max(np.ptp(a,0).max(),1.e-6)
def paper_points(im):
    a=np.asarray(im.convert('L'))
    pts=np.argwhere(a<150)[:,::-1]
    return norm(pts.astype(np.float32))
def paths(z,c):
    try:
        data=z.read(str(ord(c)))
        if struct.unpack_from('>H',data)[0]!=ord(c):return
        ss=[np.array(p,dtype='f') for p in decode_entry(data) if p]
        if not ss or len(ss)>80:return
        a=np.vstack(ss)
        if not np.isfinite(a).all() or np.ptp(a,axis=0).max()<1 or len(a)>4000:return
        return np.split(norm(a),np.cumsum(list(map(len,ss)))[:-1])
    except (KeyError,ValueError,IndexError,struct.error,zipfile.BadZipFile):return
def sample(ss,n=160):
    a=np.vstack(ss)
    lens=np.linalg.norm(np.diff(a,axis=0),axis=1)
    lens[np.cumsum(list(map(len,ss)))[:-1]-1]=0
    d=lens.cumsum()
    if not len(d) or d[-1]<1.e-6:return np.resize(a,(n,2))
    t=(np.arange(n)+.5)*d[-1]/n
    i=np.minimum(np.searchsorted(d,t),len(lens)-1)
    return (a[i+1]+(a[i]-a[i+1])*((d[i]-t)/np.maximum(lens[i],1e-8))[:,None]).astype('f')
def score(x,y):
    return float(50*(cKDTree(x).query(y)[0].mean()+cKDTree(y).query(x)[0].mean()))
def rank(train,inks):
    rows=[]
    for f in sorted((ROOT/'奎享字体库').glob('*.gfont')):
        with zipfile.ZipFile(f) as z:
            scores=[]
            for c in train:
                ss=paths(z,c)
                if ss:scores.append(score(sample(ss),inks[c][::3]))
            if len(scores)>=len(train)*.60:
                rows.append((np.mean(scores)+1.2*(1-len(scores)/len(train)),f.name,len(scores)))
    rows.sort()
    if not rows:raise ValueError('No compatible reference font')
    print('Ranked',len(rows),'references. First:',rows[:3],flush=True)
    return rows
def get_refs(chars,rows):
    refs={};origin={}
    for _,name,_ in rows[:10]:
        if len(refs)==len(chars):break
        with zipfile.ZipFile(ROOT/'奎享字体库'/name) as z:
            for c in chars:
                if c in refs:continue
                p=paths(z,c)
                if p: refs[c]=p;origin[c]=name
    for c in chars:
        if c not in refs:refs[c]=standard(c);origin[c]='standard'
    return refs,origin
def standard(c):
    ss=[np.array(p,dtype='f')*[1,-1] for p in db[c]['medians']]
    return np.split(norm(np.vstack(ss)).astype('f'),np.cumsum(list(map(len,ss)))[:-1])
def split_samples(chars):
    order = sorted(chars)
    if len(order) < 2:
        raise ValueError('Provide at least two usable PF01 characters for training and validation')
    np.random.default_rng(43).shuffle(order)
    size = min(19, max(1, len(order) // 5))
    return order[size:], order[:size]


def dataset():
    from sheets import collect
    root=ROOT/'scans/paper_only'
    images=collect()
    if (root/'accepted').is_dir() and (root/'split.json').is_file():
        split=read(root/'split.json')
        train,test=split['train'][:],split['test'][:]
        if set(images).intersection(train+test):
            raise ValueError('Overlapping historical and new samples')
        train.extend(images.keys())
        for c in split['train']+test:
            with Image.open(root/'accepted'/('u%04X.png'%ord(c))) as src:
                images[c]=src.convert('L')
    else:
        train,test=split_samples(images)
    inks={c:paper_points(im) for c,im in images.items()}
    assert not set(train).intersection(test)
    print('Train',len(train),'Test',len(test),flush=True)
    return train,test,inks,images
def all_chars():
    chars=''.join(bytes([i,j]).decode('gb2312','ignore') for i in range(176,248) for j in range(161,255))
    assert len(set(chars))==len(chars)==6763
    return chars
def setup():
    global db
    source=ROOT/'data/hanzi/all.json'
    if not source.is_file():raise FileNotFoundError('Provide data/hanzi/all.json with GB2312 medians. See paperfont/README.md')
    db=read(source)
    train,test,inks,ims=dataset()
    rows=rank(train,inks)
    save(OUT/'references.json',rows)
    chars=all_chars()
    refs,origin=get_refs(chars,rows)
    save(OUT/'origin.json',origin)
    print('Reference lookup:',len(chars)-list(origin.values()).count('standard'),'from gfont',flush=True)
    return train,test,inks,ims,refs,origin
if __name__=='__main__' and '--check' in sys.argv:setup()

def fit(train,inks,refs,model_file):
    import torch
    from torch import nn
    torch.manual_seed(43)
    torch.set_num_threads(4)
    device='cuda' if torch.cuda.is_available() else 'cpu'
    print('Training on',torch.cuda.get_device_name(0) if device=='cuda' else device,flush=True)
    def pack(v):return torch.as_tensor(np.asarray(v),device=device,dtype=torch.float32)
    def features(c):
        a=np.vstack(refs[c])
        return [*np.ptp(a,axis=0),*a.mean(0),*a.std(0),min(len(refs[c]),20)/20]
    # A single continuous displacement field per glyph preserves pen-up boundaries.
    net=nn.Sequential(nn.Linear(9,48),nn.Tanh(),nn.Linear(48,32),nn.Tanh(),nn.Linear(32,2),nn.Tanh()).to(device)
    def predict(x,f):
        return .15*net(torch.cat((x*2,f[:,None].expand(-1,x.shape[1],-1)),dim=2))
    def center(x):
        lo=x.amin(1,keepdim=True);hi=x.amax(1,keepdim=True)
        return (x-(lo+hi)/2)/(hi-lo).amax(2,keepdim=True).clamp_min(.01)
    def chamfer(q,y):
        # Compute nearest neighbour indices without retaining the entire distance graph.
        with torch.no_grad():
            d=torch.cdist(q,y)
            near=d.argmin(2);back=d.argmin(1)
        def dist(a,b,idx):
            return ((a-b.gather(1,idx[:,:,None].expand(-1,-1,2))).square().sum(2)+.000025).sqrt().mean(1)
        return .5*(dist(q,y,near)+dist(y,q,back))
    rng=np.random.default_rng(43)
    x=pack([sample(refs[c],256) for c in train])
    y=pack([inks[c][rng.choice(len(inks[c]),320,replace=len(inks[c])<320)] for c in train])
    f=pack([features(c) for c in train])
    optim=torch.optim.Adam(net.parameters(),lr=.007,weight_decay=1.e-5)
    for step in range(220):
        ix=torch.randint(len(train),(min(len(train),48),),device=device)
        delta=predict(x[ix],f[ix])
        loss=chamfer(center(x[ix]+delta),y[ix]).mean()+.35*delta.square().mean()
        optim.zero_grad();loss.backward();optim.step()
    # Per-scan correction is fitted only for known training characters.
    axis=torch.linspace(-.5,.5,6,device=device)
    anchors=torch.cartesian_prod(axis,axis)
    def basis(p):
        return (-torch.cdist(p.contiguous(),anchors[None].expand(p.shape[0],-1,-1))**2/.036).softmax(2)
    with torch.no_grad():
        seed=x+predict(x,f)
        B=basis(x)
        initial=chamfer(center(seed),y)
    field=torch.zeros(len(train),36,2,device=device,requires_grad=True)
    opt=torch.optim.Adam([field],lr=.012)
    for i in range(110):
        g=field.reshape(-1,6,6,2)
        smooth=(g[:,1:]-g[:,:-1]).square().mean()+(g[:,:,1:]-g[:,:,:-1]).square().mean()
        loss=chamfer(center(seed+B@field),y).mean()+.48*field.square().mean()+.4*smooth
        opt.zero_grad();loss.backward();opt.step()
    with torch.no_grad():
        field.clamp_(-.12,.12)
        field[chamfer(center(seed+B@field),y)>initial]=0
        torch.save(dict(model=net.cpu().state_dict(),fields=field.cpu(),train=train),OUT/model_file)
        net.to(device)
        offsets=dict(zip(train,field))
        result={}
        chars=list(refs)
        for start in range(0,len(chars),128):
            batch=chars[start:start+128]
            counts=[sum(map(len,refs[c])) for c in batch]
            a=np.zeros((len(batch),max(counts),2),dtype='f')
            for i,c in enumerate(batch):a[i,:counts[i]]=np.vstack(refs[c])
            p=pack(a)
            q=p+predict(p,pack([features(c) for c in batch]))
            for i,c in enumerate(batch):
                if c in offsets:q[i]+=basis(p[i:i+1])[0]@offsets[c]
            q=q.cpu().numpy()
            for c,v,n in zip(batch,q,counts):
                result[c]=np.split(norm(v[:n]),np.cumsum(list(map(len,refs[c])))[:-1])
    return result,device

def evaluate(test,inks,ims,refs,result):
    report={}
    s=Image.new('RGB',(920,1260),'white')
    d=ImageDraw.Draw(s)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
    for x in (0,460):
        for i,t in enumerate(['标准','奎享参考','训练后','原稿']):
            d.text((x+75+105*i,25),t,anchor='mm',font=font,fill='#203B45')
    for i,c in enumerate(test):
        x=i//10*460;y=i%10*120+110
        d.line((x,y-60,x+448,y-60),fill='#dce5e3')
        d.text((x+13,y),c,anchor='mm',font=font,fill='#577078')
        sets=[standard(c),refs[c],result[c]]
        report[c]=[round(score(sample(p,360),inks[c]),4) for p in sets]
        for j,ss in enumerate(sets):
            for p in ss:
                pts=list(map(tuple,p*82+[x+75+j*105,y]))
                if len(pts)>1:d.line(pts,width=2,fill='#106E60' if j==2 else '#465260',joint='curve')
                else:d.point(pts[0],fill='black')
        im=ims[c];box=np.argwhere(np.array(im)<150)[:,::-1]
        im=im.crop(tuple(np.r_[box.min(0)-3,box.max(0)+4]))
        k=82/(max(im.size)-7)
        im=im.resize(tuple(round(k*v) for v in im.size),Image.LANCZOS)
        s.paste(im,(x+390-im.width//2,y-im.height//2))
    s.save(OUT/'validation.png')
    a=np.array(list(report.values()))
    return dict(columns=['standard','reference','trained'],scores=report,mean=a.mean(0).tolist(),wins_vs_reference=int((a[:,2]<a[:,1]).sum()),wins_vs_standard=int((a[:,2]<a[:,0]).sum()))
def export(result,refs):
    buf=io.BytesIO()
    preview=[]
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for c in all_chars():
            p=result[c]
            ref=np.vstack(hw_to_gfont(db[c]['medians']))
            center=(ref.max(0)+ref.min(0))/2
            scale=np.ptp(ref,axis=0).max()
            pts=[s*scale+center for s in p]
            assert np.isfinite(np.vstack(pts)).all()
            raw=encode_entry(ord(c),pts)
            z.writestr(str(ord(c)),raw)
            if c in '永和的是明音好中国人我想看山水风花月写字世界你好春夏秋冬天地':
                preview.append(raw[:2]+struct.pack('>I',struct.unpack_from('>H',raw,4)[0])+raw[6:])
    def text(s):
        b=s.encode('utf8')
        return struct.pack('>H',len(b))+b
    head=b'\0\0\0\3\0\7kvenjoy'+struct.pack('>I',4)+b''.join(map(text,['Paper6763','Paper','GB2312','']))
    path=OUT/'Paper6763.gfont'
    temp=path.with_suffix('.partial')
    temp.write_bytes(head+struct.pack('>HHHHI',650,0,len(result),0,len(preview))+b''.join(preview)+buf.getvalue())
    with zipfile.ZipFile(temp) as z:
        assert len(z.namelist())==6763
        for c in all_chars():
            decoded=decode_entry(z.read(str(ord(c))))
            assert list(map(len,decoded))==list(map(len,refs[c]))
            assert np.allclose(norm(np.vstack(decoded)),np.vstack(result[c]),atol=.0001)
    temp.replace(path)
def production_preview():
    from PIL import ImageDraw,ImageFont
    # Render from the verified output, not from a separate text font.
    sentences=['今天我们一起去看看','山水之间春风十里','写字的时候慢一点','窗外的花开了','我想把这段话写下来']
    glyphs=load_base(OUT/'Paper6763.gfont')
    canvas=Image.new('RGB',(3240,2310),'#fcfbf7')
    d=ImageDraw.Draw(canvas)
    f=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',54)
    for row,line in enumerate(sentences):
        y=94+row*152
        d.text((90,(y-84)*3),line,font=f,fill='#5a746f')
        for i,c in enumerate(line):
            for path in glyphs[ord(c)]:
                pts=[((80+110*i+x*.19)*3,(y+(v+168)*.19)*3) for x,v in path]
                if len(pts)>1:d.line(pts,fill='#20252b',width=7,joint='curve')
                else:d.point(pts[0],fill='#20252b')
        d.line((84,(y+50)*3,3120,(y+50)*3),fill='#dcdcd3')
    canvas.resize((1080,770),Image.LANCZOS).save(OUT/'preview.png')
def scan_errors(result,inks,final):
    errors={c:score(sample(result[c],360),inks[c]) for c in final}
    save(OUT/'scan_fit.json',dict(sorted(errors.items(),key=lambda kv:-kv[1])))
if __name__=='__main__' and '--check' not in sys.argv:
    start=time.time()
    train,test,inks,ims,refs,origin=setup()
    result,device=fit(train,inks,refs,'evaluation.pt')
    report=evaluate(test,inks,ims,refs,result)
    print('Mean errors',report['mean'],'Wins vs reference',report['wins_vs_reference'],flush=True)
    # Only the production fit includes the held-out scans.
    final=train+test
    print('Production fit with all',len(final),'scans',flush=True)
    result,device=fit(final,inks,refs,'model.pt')
    export(result,refs)
    report.update(production_samples=len(final),production_model='model.pt',validation_model='evaluation.pt')
    production_preview()
    scan_errors(result,inks,final)
    report.update(device=device,training=train,test=test,verified=6763,standard_fallback=list(origin.values()).count('standard'),seconds=round(time.time()-start))
    save(OUT/'report.json',report)
    print('Verified 6763 glyphs in',report['seconds'],'seconds',flush=True)
