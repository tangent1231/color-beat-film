import numpy as np, sys
from PIL import Image, ImageDraw
o, low, rms = np.load(sys.argv[1]); fps=22050/512
def fit(o, a, b):
    seg=o[int(a*fps):int(b*fps)]
    best=None
    for bpm in np.arange(85,100,0.02):
        p=60/bpm*fps
        for ph in np.arange(0,p,0.25):
            idx=np.round(ph+np.arange(0,len(seg)-1-ph,p)).astype(int)
            s=seg[idx].mean()
            if best is None or s>best[0]: best=(s,bpm,ph/fps+a)
    return best
for a in [0,10,30,60,90,120,150]:
    s,bpm,ph=fit(o,a,a+30 if a+30<184 else 184)
    print(a, "bpm %.2f phase %.3f score %.2f"%(bpm,ph,s), "mean %.2f"%o[int(a*fps):int((a+30)*fps)].mean())
# plot 0-40s
W,H=4000,600
img=Image.new("RGB",(W,H),"white"); d=ImageDraw.Draw(img)
seg=o[:int(40*fps)]; seg=seg/seg.max()
for i,v in enumerate(seg):
    x=i/len(seg)*W; d.line([(x,H/2),(x,H/2-v*H/2)],fill="black")
r=rms[:int(40*fps)]; r=r/r.max()
for i,v in enumerate(r):
    x=i/len(r)*W; d.point((x,H-v*H/2),fill="red")
for s in range(41):
    x=s/40*W; d.line([(x,0),(x,10)],fill="blue"); d.text((x+2,12),str(s),fill="blue")
img.save(sys.argv[2])
