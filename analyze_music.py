import numpy as np, subprocess, sys, json
src = sys.argv[1]
sr = 22050
raw = subprocess.run(["ffmpeg","-v","error","-i",src,"-ac","1","-ar",str(sr),"-f","f32le","-"],capture_output=True).stdout
y = np.frombuffer(raw, np.float32)
hop=512; n=2048
win=np.hanning(n)
frames = np.lib.stride_tricks.sliding_window_view(y, n)[::hop]*win
S = np.abs(np.fft.rfft(frames,axis=1))
S = np.log1p(100*S)
flux = np.maximum(0, np.diff(S,axis=0)).sum(1)
flux = np.concatenate([[0],flux])
fps = sr/hop
# low band (kick)
freqs=np.fft.rfftfreq(n,1/sr)
low = np.maximum(0,np.diff(S[:,freqs<150],axis=0)).sum(1); low=np.concatenate([[0],low])
rms = np.sqrt((frames**2).mean(1))
o = flux - np.convolve(flux, np.ones(int(fps))/int(fps), 'same')
o = np.maximum(o,0)
def tempo(seg):
    ac = np.correlate(seg-seg.mean(), seg-seg.mean(), 'full')[len(seg)-1:]
    lags = np.arange(len(ac))/fps
    m = (lags>0.3)&(lags<1.0)
    bpm = 60/lags[m]
    w = ac[m]*np.exp(-0.5*(np.log2(bpm/120)/1.0)**2)
    i=np.argmax(w); return 60/lags[m][i]
print("dur", len(y)/sr, "global bpm", tempo(o))
for t0 in range(0, int(len(y)/sr)-10, 10):
    a,b=int(t0*fps),int((t0+10)*fps)
    print(t0, "bpm %.1f"%tempo(o[a:b]), "rms %.3f"%rms[a:b].mean(), "lowflux %.1f"%low[a:b].mean())
np.save(sys.argv[2], np.stack([o, low, rms[:len(o)]]))
