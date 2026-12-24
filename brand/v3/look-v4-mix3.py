import aud,numpy as np,glob,subprocess
from numpy.fft import rfft,irfft,rfftfreq
C='/home/claude/cc0/';sr=48000;B=2.669;n=int(12.4*B*sr);fo=np.zeros(n+sr*4);L=lambda p:aud.load(glob.glob(C+p)[0]).astype(float)
def lp(x,f,o=3):
    X=rfft(x,len(x)+4800);w=rfftfreq(len(x)+4800,1/sr);return irfft(X/np.sqrt(1+(w/f)**(2*o)))[:len(x)]
def put(p,t,g,a=0,b=None,f=3000,fade=.06):
    x=L(p)[int(a*sr):int(b*sr) if b else None];x=lp(x,f);x/=np.abs(x).max();k=min(int(fade*sr),len(x));x[-k:]*=np.linspace(1,0,k);x[:240]*=np.linspace(0,1,240);i=int(t*sr);fo[i:i+len(x)]+=g*x
R='BB_Retail*/';P='Micro Pack - Paper Cutter/'
import json
for i in range(8):put(R+'Good Thunk 2.wav',B+.3+i*.16,.2+.03*(i%2),f=900+60*i)
for t in json.load(open('jtk.json')):put(R+'Good Thunk 3.wav',t,.34,f=1100)
p=4*B;put(R+'Good Thunk 2.wav',p+.34,.3,f=1200);put(R+'Good Thunk 2.wav',p+1.5,.4,f=1500)
b=5*B;put(R+'Beefy Thud 2.wav',b+.25,.45);put(R+'Flipping Pages 4.wav',b+.24,.45,.2,.9)
b=6*B;put('100*/paper_01.ogg',b-.05,.5,.05,f=3800);put(P+'Paper Scraps.wav',b,.45,2.05,2.6,f=3200,fade=.15)
b=9*B;put(R+'Good Thunk 3.wav',b+.64,.75,f=1800)
b=10*B;put(R+'Good Thunk 1.wav',b+.015,.85,f=1800);put(R+'Beefy Thud 1.wav',b,.6)
put(R+'Good Thunk 2.wav',11*B+.86,.3,f=1200)
fo=fo[:n]
def loop(p):
    x=L(p);k=int(4*B*sr);x=np.pad(x,(0,max(0,k-len(x))))[:k];x[-240:]*=np.linspace(1,0,240);return np.tile(x,4)[:n]/np.abs(x).max()
m=loop('BB_2HTC*/Loops/*Chill Piano*');d=loop('BB_2HTC*/Loops/*Distant Loop*');ramp=np.clip((np.arange(n)/sr-2*B)/.05,0,1);m=lp(m*.62+d*.3*ramp,7000)
m[-int(1.6*sr):]*=np.linspace(1,0,int(1.6*sr))**1.3
e=np.convolve(np.abs(fo),np.ones(2400)/2400,'same');m*=1/(1+2.5*np.minimum(e,.4))
x=np.tanh((m+fo*.62)*1.05)
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar','48000','-ac','1','-i','-','-af','loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000','-ac','2','mix.wav'],input=x.astype(np.float32).tobytes())
def hi(f):
    a=aud.load(f);S=np.abs(rfft(a))**2;w=rfftfreq(len(a),1/sr);return S[w>4000].sum()/S.sum()
print('energy above 4 kHz old/new',hi('old.wav'),hi('mix.wav'));print([round(20*np.log10(np.sqrt((m[int(i*B*sr):int((i+1)*B*sr)]**2).mean()))) for i in range(12)])
