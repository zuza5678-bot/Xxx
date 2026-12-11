import numpy as np, wave
from scipy.signal import lfilter
SR=44100; T=67.0; N=int(SR*T)
out=np.zeros(N); rng=np.random.default_rng(21)
SP=1.12
def S(x): return x/SP
def hz(n): return 440*2**((n-69)/12)
def add(at,sig,g):
    s=int(at*SR); e=min(N,s+len(sig))
    if 0<=s<N: out[s:e]+=g*sig[:e-s]
def koto(f,d=2.4,bright=0.5):
    P=int(SR/f); n=int(d*SR)
    x=np.zeros(n); x[:P]=rng.uniform(-1,1,P); x[:P]=lfilter([bright,1-bright],[1],x[:P])
    a=np.zeros(P+2); a[0]=1; a[P]=-0.498; a[P+1]=-0.498
    return lfilter([1],a,x)*np.minimum(1,np.arange(n)/200)
def flute(f,d):
    t=np.arange(int(d*SR))/SR
    vib=1+0.007*np.sin(2*np.pi*4.6*t)*np.minimum(1,t/1.0)
    ph=2*np.cumsum(np.pi*f*vib)/SR
    tone=np.sin(ph)+0.22*np.sin(2*ph)+0.06*np.sin(3*ph)
    breath=lfilter([1],[1,-0.96],rng.standard_normal(len(t)))*0.03
    env=np.minimum(1,t/0.7)*np.minimum(1,(d-t)/1.0)
    return (tone+breath)*env
def bowl(f=196,d=7.0):
    t=np.arange(int(d*SR))/SR
    s=sum(g*np.sin(2*np.pi*f*r*t+p)*np.exp(-t*dc)*(1+0.3*np.sin(2*np.pi*(2.2+k)*t)) for k,(r,g,dc,p) in enumerate([(1,1,0.5,0),(2.71,0.5,0.8,1),(5.1,0.25,1.4,2),(8.3,0.1,2.2,3)]))
    return s*np.minimum(1,t/0.01)
def drip():
    t=np.arange(int(0.18*SR))/SR
    return np.sin(2*np.pi*(700+900*np.exp(-t*40))*t)*np.exp(-t*30)
def taiko(d=1.4):
    t=np.arange(int(d*SR))/SR
    return np.sin(2*np.pi*(58+38*np.exp(-t*18))*t)*np.exp(-t*3.5)
sc=[62,64,65,69,70]  # hirajoshi D
def note(i): o,k=divmod(i,5); return sc[k]+12*o
b=60/60
pat=[[0,2,None,3,None,2,1,None],[2,None,4,3,None,1,None,0],[-1,None,0,2,None,0,-2,None],[0,3,None,2,4,None,1,None]]
t=0.8; k=0
while t<T-4:
    for j,i in enumerate(pat[k%4]):
        if i is None or rng.random()<0.12: continue
        add(t+j*b/2, koto(hz(note(i)),2.6,0.55), 0.13)
    add(t, koto(hz(50),3.5,0.3),0.12)
    t+=4*b; k+=1
for st,i,d in [(2.5,9,5.0),(10.5,8,4.5),(19.0,10,5.0),(26.0,7,4.0),(32.5,8,5.0),(40.0,9,4.5),(47.5,8,5.0),(54.5,10,5.5),(60.5,7,5.0)]:
    add(st,flute(hz(note(i)),d),0.09)
for st in [0.0,S(33.8),S(42.8),S(55.2),S(66.2)]: add(st,bowl(),0.22)
for x in np.arange(9.1,15.6,0.55): add(S(x)+rng.uniform(-.05,.05),drip(),0.12)
for st in [S(18.3),S(52.7)]: add(st,taiko(),0.5)
out=lfilter([0.55],[1,-0.45],out)
tt=np.arange(N)/SR; out*=np.minimum(1,np.minimum(tt/0.6,(T-tt)/3.0))
out/=np.abs(out).max(); out*=0.8
rev=np.zeros_like(out)
for dl,g in [(0.037,0.35),(0.059,0.3),(0.091,0.24),(0.131,0.18),(0.197,0.12),(0.29,0.08)]:
    s=int(dl*SR); rev[s:]+=g*out[:-s]
L=out+rev; R=out+np.roll(rev,700)
st=np.stack([L,R],1); st/=np.abs(st).max(); st*=0.85
with wave.open("music.wav","w") as w:
    w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((st*32767).astype(np.int16).tobytes())
