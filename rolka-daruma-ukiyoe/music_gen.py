import numpy as np, wave
from scipy.signal import lfilter
SR=44100; T=55.2; N=int(SR*T)
out=np.zeros(N); rng=np.random.default_rng(8)
def hz(n): return 440*2**((n-69)/12)
def add(at,sig,g):
    s=int(at*SR); e=min(N,s+len(sig))
    if 0<=s<N: out[s:e]+=g*sig[:e-s]
def koto(f,d=2.2,bright=0.5):
    # Karplus-Strong przez lfilter
    P=int(SR/f); n=int(d*SR)
    x=np.zeros(n); x[:P]=rng.uniform(-1,1,P)
    x[:P]=lfilter([bright,1-bright],[1],x[:P])
    a=np.zeros(P+2); a[0]=1; a[P]=-0.498; a[P+1]=-0.498
    y=lfilter([1],a,x)
    return y*np.minimum(1,np.arange(n)/200)
def flute(f,d):
    t=np.arange(int(d*SR))/SR
    vib=1+0.006*np.sin(2*np.pi*5*t)*np.minimum(1,t/0.8)
    ph=2*np.cumsum(np.pi*f*vib)/SR
    tone=np.sin(ph)+0.25*np.sin(2*ph)+0.08*np.sin(3*ph)
    breath=lfilter([1],[1,-0.97],rng.standard_normal(len(t)))*0.02
    env=np.minimum(1,t/0.5)*np.minimum(1,(d-t)/0.7)
    return (tone+breath)*env
def taiko(d=1.2):
    t=np.arange(int(d*SR))/SR
    return (np.sin(2*np.pi*(62+40*np.exp(-t*20))*t)*np.exp(-t*4)+0.3*lfilter([1],[1,-0.9],rng.standard_normal(len(t)))*np.exp(-t*30)*0.1)
# hirajoshi na D: D E F A Bb
sc=[62,64,65,69,70]
def note(i): o,k=divmod(i,5); return sc[k]+12*o
BPM=76; b=60/BPM
# koto: frazy po 8 ósemek, wzór melodyczny
patterns=[[0,2,3,4,3,2,1,0],[2,3,4,5,4,3,2,1],[-1,0,2,3,2,0,-1,-2],[0,3,2,4,3,1,2,0]]
t=0.6; k=0
while t<T-3:
    pat=patterns[k%4]
    for j,i in enumerate(pat):
        if rng.random()<0.15 and j%2: continue
        add(t+j*b/2, koto(hz(note(i)), 2.0, 0.6), 0.16)
    # basowe koto (pusta kwinta)
    add(t, koto(hz(50),3.0,0.3),0.14); add(t+2*b, koto(hz(57),3.0,0.3),0.10)
    t+=4*b; k+=1
# shakuhachi: długie dźwięki co ~2 frazy
mel=[(3.0,9,3.5),(9.6,8,3.5),(15.5,10,4.0),(22.0,7,4.0),(27.5,8,4.0),(33.6,9,3.5),(39.6,8,4.0),(45.6,10,4.5)]
for st,i,d in mel: add(st, flute(hz(note(i)),d), 0.10)
# taiko na akcentach: przewrócenie, przysłowie, lekcje, finał
for st in [7.7,12.3,18.8,26.6,28.4,36.4,43.1,51.9,53.4]: add(st,taiko(),0.55)
# dzwonek wiatrowy na otwarcie i koniec
for st in [0.0,18.8,52.4]:
    for j,i in enumerate([10,12,14]): add(st+j*0.12, koto(hz(note(i)),3,0.9),0.08)
out=lfilter([0.5],[1,-0.5],out)
tt=np.arange(N)/SR; out*=np.minimum(1,np.minimum(tt/0.8,(T-tt)/2.5))
out/=np.abs(out).max(); out*=0.8
# lekki pogłos (kilka opóźnień)
rev=np.zeros_like(out)
for dl,g in [(0.031,0.35),(0.047,0.3),(0.083,0.22),(0.113,0.16),(0.171,0.1)]:
    s=int(dl*SR); rev[s:]+=g*out[:-s]
L=out+rev; R=out+np.roll(rev,500)
st=np.stack([L,R],1); st/=np.abs(st).max(); st*=0.85
with wave.open("music.wav","w") as w:
    w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((st*32767).astype(np.int16).tobytes())
