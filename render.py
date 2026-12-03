# Color beat-sync renderer: B&W base + beat-timed color region reveals
import numpy as np, subprocess, os, sys, time, json
from PIL import Image, ImageOps, ImageFilter

D = os.path.dirname(os.path.abspath(__file__))
MUSIC = os.path.join(D, "ref/cedar_shed.wav")
OUT = os.path.join(D, "校园色彩卡点_CedarShed版.mp4")

BPM = 140.02; DT = 60.0/BPM; T0 = 0.0    # Cedar Shed (Koloto), fitted grid
MUSIC_START = 27.395                     # drum section start (beat-aligned, strong hit at 27.376s)
FPS = 30
OW, OH = 1920, 1440      # output 4:3
WW, WH = 2112, 1584      # working size (1.1x for zoom headroom)
POP = 0.12               # region pop duration (s)
FLOOD = 0.35             # full-color flood duration (s)
FLASH = 0.09             # white flash on cut

# plan.json: 8 pop groups per photo; pops on beats 1.0-4.5 (every half beat), flood at 5, cut at 6
PLAN = json.load(open(os.path.join(D, "plan.json")))
POP_BEATS = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]
SLOTS = [(pid, groups, 6, POP_BEATS, 5.0) for pid, groups in PLAN]
MONTAGE_ORDER = [s[0] for s in SLOTS]

def load_mask(pid, rid):
    b = np.unpackbits(np.load(f"{D}/seg/{pid}_{rid}.npy"))[:720*960].reshape(720,960)
    im = Image.fromarray((b*255).astype(np.uint8)).resize((WW,WH), Image.BILINEAR)
    im = im.filter(ImageFilter.GaussianBlur(3))
    return np.asarray(im, np.float32)/255.0

class Photo:
    def __init__(self, pid):
        im = ImageOps.exif_transpose(Image.open(f"/Users/tanjie/Downloads/IMG_{pid}.JPG")).convert("RGB")
        im = im.resize((WW,WH), Image.LANCZOS)
        self.color = np.asarray(im, np.float32)
        g = im.convert("L")
        g = ImageOps.autocontrast(g, cutoff=1)
        self.gray = np.repeat(np.asarray(g, np.float32)[...,None], 3, axis=2)
        self.masks = {}
    def mask(self, rid):
        if rid not in self.masks: self.masks[rid] = load_mask(self.pid, rid)
        return self.masks[rid]

photos = {}
def get_photo(pid):
    if pid not in photos:
        p = Photo(pid); p.pid = pid; photos[pid] = p
    return photos[pid]

class Patch:
    """merged reveal group: color patch + alpha, centroid, bbox"""
    def __init__(self, photo, ids):
        A = np.zeros((WH and WH, WW), np.float32) if False else None
        A = None
        for rid in ids:
            m = photo.mask(rid)
            A = m if A is None else np.maximum(A, m)
        self.A = A
        sel = A > 0.03
        ys, xs = np.nonzero(sel)
        self.y0,self.y1,self.x0,self.x1 = ys.min(),ys.max()+1,xs.min(),xs.max()+1
        w = A[sel]
        self.cx = float((xs*w).sum()/w.sum()); self.cy = float((ys*w).sum()/w.sum())
        self.pcolor = photo.color[self.y0:self.y1, self.x0:self.x1]
        self.palpha = A[self.y0:self.y1, self.x0:self.x1]
        self.ph, self.pw = self.palpha.shape

    def apply_rest(self, base):
        # permanent composite at rest
        a = self.palpha[...,None]
        roi = base[self.y0:self.y1, self.x0:self.x1]
        roi[:] = roi*(1-a) + self.pcolor*a

    def apply_pop(self, frame, p):
        # scale pulse around centroid; p: 0->1
        s = 1.0 + 0.28*(1-p)**1.5
        alpha = min(1.0, p*1.8)
        nw, nh = max(1,int(self.pw*s)), max(1,int(self.ph*s))
        pc = Image.fromarray(self.pcolor.astype(np.uint8)).resize((nw,nh), Image.BILINEAR)
        pa = Image.fromarray((self.palpha*255).astype(np.uint8)).resize((nw,nh), Image.BILINEAR)
        pc = np.asarray(pc, np.float32); pa = np.asarray(pa, np.float32)/255.0*alpha
        ox = int(round(self.cx - (self.cx-self.x0)*s)); oy = int(round(self.cy - (self.cy-self.y0)*s))
        x0,y0,x1,y1 = ox,oy,ox+nw,oy+nh
        cx0,cy0 = max(0,-x0), max(0,-y0)
        x0c,y0c = max(0,x0), max(0,y0)
        x1c,y1c = min(WW,x1), min(WH,y1)
        if x1c<=x0c or y1c<=y0c: return
        a = pa[cy0:cy0+(y1c-y0c), cx0:cx0+(x1c-x0c)][...,None]
        c = pc[cy0:cy0+(y1c-y0c), cx0:cx0+(x1c-x0c)]
        roi = frame[y0c:y1c, x0c:x1c]
        roi[:] = roi*(1-a) + c*a

# ---- timeline ----
entries = []  # dict(type='slot'|'mont', photo, start, end, ...)
t = T0
for pid, groups, nbeats, popbeats, fbeat in SLOTS:
    start = t; end = t + nbeats*DT
    PRE = 0.09  # pre-fire: pop completes right on the drum hit
    reveals = [(start + b*DT - PRE, g) for b,g in zip(popbeats, groups)]
    entries.append(dict(type="slot", pid=pid, start=start, end=end,
                        reveals=reveals, flood=start+fbeat*DT-0.05))
    t = end
mont_start = t
for i, pid in enumerate(MONTAGE_ORDER[:-1]):
    entries.append(dict(type="mont", pid=pid, start=t, end=t+DT))
    t += DT
# final photo: punch beat + 3-beat hold, fade to black in last 1.5 beats
entries.append(dict(type="final", pid=MONTAGE_ORDER[-1], start=t, end=t+4*DT,
                    fade=t+4*DT-1.5*DT))
t += 4*DT
TOTAL = t
print(f"total {TOTAL:.2f}s  frames {int(TOTAL*FPS)}  montage at {mont_start:.2f}s", flush=True)

# ---- render ----
af = f"atrim=0:{TOTAL:.3f},afade=t=out:st={TOTAL-2.0:.3f}:d=2"
proc = subprocess.Popen([
    "ffmpeg","-y","-loglevel","error",
    "-f","rawvideo","-pix_fmt","rgb24","-s",f"{OW}x{OH}","-r",str(FPS),"-i","-",
    "-ss",str(MUSIC_START),"-i",MUSIC,"-map","0:v","-map","1:a",
    "-c:v","libx264","-preset","medium","-crf","18","-pix_fmt","yuv420p",
    "-c:a","aac","-b:a","192k","-af",af,"-shortest",OUT], stdin=subprocess.PIPE)

state = dict(key=None, base=None, patches=None, done=None)
drift_sign = 1
nframes = int(TOTAL*FPS)
t_start = time.time()
for f in range(nframes):
    ft = f/FPS
    e = next((en for en in entries if en["start"] <= ft < en["end"]), None)
    if e is None: e = entries[0] if ft < entries[0]["start"] else entries[-1]
    key = (e["pid"], e["start"])
    if key != state["key"]:
        ph = get_photo(e["pid"])
        state["key"] = key
        state["photo"] = ph
        if e["type"] == "slot":
            state["base"] = ph.gray.copy()
            state["patches"] = [(rt, Patch(ph, g)) for rt, g in e["reveals"]]
            state["done"] = set()
        drift_sign = -drift_sign
    ph = state["photo"]
    lt = ft - e["start"]; dur = e["end"] - e["start"]; prog = lt/dur
    if e["type"] == "slot":
        base = state["base"]
        for i,(rt,patch) in enumerate(state["patches"]):
            if i not in state["done"] and ft >= rt + POP:
                patch.apply_rest(base); state["done"].add(i)
        frame = base.copy()
        for i,(rt,patch) in enumerate(state["patches"]):
            if rt <= ft < rt + POP:
                patch.apply_pop(frame, (ft-rt)/POP)
        if ft >= e["flood"]:
            a = min(1.0, (ft-e["flood"])/FLOOD)
            frame = frame*(1-a) + ph.color*a
        z = 1.0  # static photo, no ken burns
        dx = dy = 0
    elif e["type"] == "mont":
        frame = ph.color.copy()
        z = 1.0; dx = dy = 0
    else:  # final
        frame = ph.color.copy()
        z = 1.0; dx = dy = 0
        if ft >= e["fade"]:
            a = min(1.0,(ft-e["fade"])/(1.5*DT)); frame = frame*(1-a)
    # cut flash
    if lt < FLASH:
        a = (FLASH-lt)/FLASH*0.75
        frame = frame*(1-a) + 255.0*a
    # ken burns crop -> output
    cw, ch = WW/z, WH/z
    cx, cy = WW/2+dx, WH/2+dy
    x0 = int(round(cx-cw/2)); y0 = int(round(cy-ch/2))
    x0 = max(0, min(WW-int(cw), x0)); y0 = max(0, min(WH-int(ch), y0))
    im = Image.fromarray(np.clip(frame,0,255).astype(np.uint8))
    im = im.crop((x0,y0,x0+int(cw),y0+int(ch))).resize((OW,OH), Image.LANCZOS)
    proc.stdin.write(np.asarray(im, np.uint8).tobytes())
    if f % 150 == 0: print(f"frame {f}/{nframes} ({time.time()-t_start:.0f}s)", flush=True)

proc.stdin.close(); proc.wait()
print("done", proc.returncode, f"{time.time()-t_start:.0f}s", OUT)
