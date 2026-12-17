import numpy as np
from scipy.signal import butter,sosfilt
from scipy.io.wavfile import write
import subprocess
from pathlib import Path
S=44100
rng=np.random.default_rng(291)
def filt(x,hz,kind='lowpass'):
 return sosfilt(butter(2,hz,fs=S,btype=kind,output='sos'),x)
def note(n): return 440*2**((n-69)/12)
def make(name,bpm,style):
 beat=60/bpm; N=int(32*beat*S); mix=np.zeros((N,2)); music=np.zeros_like(mix)
 def add(dst,x,b,pan=0,vol=1):
  idx=int(b*beat*S); end=min(N,idx+len(x))
  if end<=idx:return
  dst[idx:end,0]+=x[:end-idx]*vol*np.sqrt((1-pan)/2);dst[idx:end,1]+=x[:end-idx]*vol*np.sqrt((1+pan)/2)
 def tim(d):return np.arange(int(S*d))/S
 def env(t,a=.006,r=.05):return np.minimum(t/a,1)*np.minimum((t[-1]-t)/r,1)
 def kick():
  t=tim(.28); ph=2*np.pi*(48*t+100*.024*(1-np.exp(-t/.024)));return np.tanh(1.3*np.sin(ph))*np.exp(-t*15)+.10*filt(rng.normal(size=len(t)),3000,'highpass')*np.exp(-t*140)
 def snare():
  t=tim(.22); n=filt(rng.normal(size=len(t)),1400,'highpass');n=filt(n,10000);return .62*n*np.exp(-t*21)+.35*np.sin(2*np.pi*(175*t+30*.018*(1-np.exp(-t/.018))))*np.exp(-t*37)
 def hat(d=.07):
  t=tim(d);return filt(rng.normal(size=len(t)),7500,'highpass')*np.exp(-t/(d*.27))
 def clap():
  t=tim(.18);n=filt(rng.normal(size=len(t)),1000,'highpass');e=sum(np.exp(-np.maximum(t-a,0)*55)*(t>=a) for a in [0,.012,.025]);return n*e*.37
 def bass(n,d):
  t=tim(d);f=note(n); p=2*np.pi*f*t;return (np.sin(p)*.79+np.sin(p*2)*.12+np.sin(p*3)*.055)*env(t,.007,.045)*(0.85+.15*np.exp(-t*12))
 def synth(n,d,kind=0):
  t=tim(d);f=note(n);p=2*np.pi*f*t
  if kind==0:
   x=np.sin(p+.65*np.exp(-t*18)*np.sin(2*p))+.19*np.sin(2*p)+.07*np.sin(3*p);x*=np.exp(-t*4.5)
  else:
   x=sum(np.sin(p*(1+det)+phase)*w for det,phase,w in [(-.003,.4,.28),(.003,1,.28),(0,0,.34)])+.16*np.sin(2*p)+.06*np.sin(3*p);x=filt(x,2200);x*=.72+.28*np.exp(-t*9)
  return x*env(t,.012,min(.12,d*.4))
 chords=([45,48,52,55],[41,45,48,52],[48,52,55,59],[43,47,50,55]) if style==0 else ([42,45,49,52],[38,42,45,49],[45,49,52,56],[40,44,47,52])
 kicks=[]
 for bar in range(8):
  b=bar*4;c=chords[bar%4];root=c[0]-12
  ks=[0,1,2,3] if style==0 else [0,1.5,2.75] if bar%2==0 else [0,.75,2,3.25]
  for k in ks:add(mix,kick(),b+k,vol=.92);kicks.append(b+k)
  for k in ([1,3] if style==0 else [2]):
   add(mix,snare(),b+k,vol=.62);add(mix,clap(),b+k+.008,pan=.12,vol=.28)
  for k in range(8):add(mix,hat(.12 if k%2 else .05),b+k*.5,pan=(-.32 if k%2 else .32),vol=.13 if k%2 else .055)
  if bar%2:
   for k in [3.5,3.75]:add(mix,hat(.04),b+k,pan=.2,vol=.09)
  for k in ([.5,1.5,2.5,3.5] if style==0 else [0,.75,1.5,2.25,3,3.5]):add(music,bass(root+(12 if style==1 and k==3.5 else 0),beat*(.39 if style==0 else .58)),b+k,vol=.56)
  for j,k in enumerate([.5,1.75,2.5,3.25] if style==0 else [0,1.25,2.5,3.25]):
   for i,n in enumerate(c[1:]):add(music,synth(n+12,beat*(.54 if style==0 else .72),1),b+k,pan=(i-1)*.48,vol=.10 if bar<4 else .12)
  seq=([2,3,1],[1,2,3],[2,1,3],[1,0,2])[bar%4]
  for i,(k,j) in enumerate(zip([.75,2,3.5] if style==0 else [.5,1.75,3],seq)):
   n=c[j]+(24 if j==0 else 12); x=synth(n,beat*.65,0); add(music,x,b+k,pan=.10,vol=.18);add(music,x,b+k+.375,pan=-.55,vol=.045)
  if bar%4==3:
   t=tim(beat*.8);x=filt(rng.normal(size=len(t)),4500,'highpass')*np.linspace(0,1,len(t))**2*env(t,.05,.02);add(mix,x,b+3.1,vol=.12)
 tt=np.arange(N)/S;duck=np.ones(N)
 for k in kicks:
  idx=int(k*beat*S);n=min(N-idx,int(.25*S));t=np.arange(n)/S;duck[idx:idx+n]=np.minimum(duck[idx:idx+n],1-.80*np.exp(-t/.082))
 mix+=music*duck[:,None];mix=np.tanh(mix*1.15);mix*=.94/np.max(np.abs(mix));fade=int(.014*S);mix[:fade]*=np.linspace(0,1,fade)[:,None];mix[-fade:]*=np.linspace(1,0,fade)[:,None]
 if style==1:
  wav='/tmp/zero-gravity.wav';out=str(Path(__file__).resolve().parent/'zero-gravity.mp3');write(wav,S,np.int16(mix*32767));subprocess.run(['ffmpeg','-loglevel','error','-y','-i',wav,'-b:a','192k',out],check=True)
make('skyline_house',128,0)
make('zero_gravity',150,1)
