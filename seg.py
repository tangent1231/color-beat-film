# Color-region segmentation: one merged region per color class (disconnected OK)
import numpy as np, json, sys, os
from PIL import Image, ImageFilter, ImageDraw, ImageOps
D=os.path.dirname(os.path.abspath(__file__))
IDS=["4593","4590","4585","4583","4584","4588","4594","4595","4587"]
LW,LH=960,720

def hsv(a):
    a=a.astype(np.float32)/255
    r,g,b=a[...,0],a[...,1],a[...,2]
    mx=a.max(-1); mn=a.min(-1); c=mx-mn
    h=np.zeros_like(mx)
    m=c>1e-6
    rc=(mx==r)&m; gc=(mx==g)&m&~rc; bc=m&~rc&~gc
    h[rc]=((g-b)[rc]/c[rc])%6
    h[gc]=((b-r)[gc]/c[gc])+2
    h[bc]=((r-g)[bc]/c[bc])+4
    h=h*60
    s=np.where(mx>0,c/np.maximum(mx,1e-6),0)
    return h,s,mx

def hin(h,a,b):
    return (h>=a)&(h<=b) if a<=b else (h>=a)|(h<=b)

CLASSES={
 "sky":    lambda h,s,v: hin(h,195,235)&(s>0.15)&(v>0.5),
 "mint":   lambda h,s,v: hin(h,95,185)&(s>0.08)&(s<0.5)&(v>0.55),
 "green":  lambda h,s,v: hin(h,100,185)&(s>0.2)&(v>0.18)&(v<=0.6),
 "leaf":   lambda h,s,v: hin(h,55,100)&(s>0.2)&(v>0.08),
 "yellow": lambda h,s,v: hin(h,28,58)&(s>0.15)&(v>0.4),
 "orange": lambda h,s,v: hin(h,355,28)&(s>0.3)&(v>0.4),
 "wood":   lambda h,s,v: hin(h,340,35)&(s>0.3)&(v>0.08)&(v<=0.45),
 "vivid":  lambda h,s,v: (s>0.65)&(v>0.5),
 "red":    lambda h,s,v: (((h>=345)|(h<=10))&(s>0.4)&(v>0.35)),
 "blue":   lambda h,s,v: hin(h,235,262)&(s>0.28)&(v>0.3),
 "pink":   lambda h,s,v: hin(h,290,340)&(s>0.13)&(v>0.45),
}

def morph(m, ko=5, kc=9):
    im=Image.fromarray((m*255).astype(np.uint8))
    im=im.filter(ImageFilter.MinFilter(ko)).filter(ImageFilter.MaxFilter(ko))   # open: remove specks
    im=im.filter(ImageFilter.MaxFilter(kc)).filter(ImageFilter.MinFilter(kc))   # close: fill gaps
    return np.array(im)>127

def load(i):
    return ImageOps.exif_transpose(Image.open(f"/Users/tanjie/Downloads/IMG_{i}.JPG")).convert("RGB")

if __name__=="__main__":
    os.makedirs(f"{D}/seg",exist_ok=True)
    palette=[(255,0,0),(0,200,0),(0,90,255),(255,200,0),(255,0,255),(0,220,220),(255,120,0),(140,0,255),(120,255,120),(255,120,180),(0,0,0),(160,100,40)]
    allinfo={}
    for i in IDS:
        im=load(i); small=im.resize((LW,LH),Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.5))
        a=np.array(small); h,s,v=hsv(a)
        claimed=np.zeros((LH,LW),bool); info=[]; cid=0
        for cname,f in CLASSES.items():
            m=morph(f(h,s,v)&~claimed)&~claimed
            area=float(m.mean())
            if area<0.004: continue
            cid+=1; claimed|=m
            ys,xs=np.nonzero(m)
            info.append(dict(id=cid,cls=cname,area=round(area,3),cx=int(xs.mean()),cy=int(ys.mean())))
            np.save(f"{D}/seg/{i}_{cid}.npy",np.packbits(m))
        allinfo[i]=info
        # preview: 2 rows - original, all-mask overlay, then per-class panels
        ov=(a*0.25).astype(np.uint8).copy()
        for c in info:
            mm=np.unpackbits(np.load(f"{D}/seg/{i}_{c['id']}.npy"))[:LH*LW].reshape(LH,LW).astype(bool)
            ov[mm]=(a[mm]*0.5+np.array(palette[c['id']%len(palette)])*0.5).astype(np.uint8)
        P=Image.fromarray(ov); dr=ImageDraw.Draw(P)
        for c in info:
            dr.text((c["cx"],c["cy"]),f"{c['id']}:{c['cls']}",fill="white",stroke_width=2,stroke_fill="black")
        sheet=Image.new("RGB",(LW*2,LH))
        sheet.paste(small,(0,0)); sheet.paste(P,(LW,0))
        sheet.save(f"{D}/seg/sheet_{i}.jpg",quality=85)
    json.dump(allinfo,open(f"{D}/seg/info.json","w"),indent=0)
    print({k:[(c['id'],c['cls'],c['area']) for c in v] for k,v in allinfo.items()})
