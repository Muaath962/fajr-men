# موسيقى ومؤثرات مولّدة بالكامل + مزج الراوي
import json,sys,numpy as np
from scipy.io import wavfile
from scipy.signal import butter,sosfilt,fftconvolve
SR=48000;TL=json.load(open('timeline.json'));DUR=TL['dur'];N=int(DUR*SR);rng=np.random.default_rng(5)
mus=np.zeros((N,2));sfx=np.zeros((N,2));vo=np.zeros((N,2))
def filt(x,lo=None,hi=None,o=2):
    if lo and hi:s=butter(o,[lo,hi],'band',fs=SR,output='sos')
    elif lo:s=butter(o,lo,'high',fs=SR,output='sos')
    else:s=butter(o,hi,'low',fs=SR,output='sos')
    return sosfilt(s,x)
def put(b,x,t,g=1,pan=0):
    i=int(t*SR)
    if i<0 or i>=N:return
    x=x[:N-i];b[i:i+len(x),0]+=x*g*min(1,1-pan);b[i:i+len(x),1]+=x*g*min(1,1+pan)
T=lambda d:np.arange(int(d*SR))/SR
hz=lambda m:440*2**((m-69)/12)
def drum(f0=62,d=1.1):
    t=T(d);p=2*np.pi*np.cumsum(f0*(1+1.6*np.exp(-t*38)))/SR
    return np.tanh((np.sin(p)*np.exp(-t*4.2)+.35*np.sin(1.62*p)*np.exp(-t*9)+filt(rng.normal(size=len(t)),180,2600)*np.exp(-t*50)*.9)*1.7)
def tick(d=.16):t=T(d);return filt(rng.normal(size=len(t)),900,6000)*np.exp(-t*38)+np.sin(2*np.pi*310*t)*np.exp(-t*34)*.6
def pad(ms,d,cut=1100,a=.5,r=.7):
    t=T(d);x=np.zeros(len(t))
    for m in ms:
        for dt in(-.09,0,.08):f=hz(m+dt);x+=2*((t*f+rng.random())%1)-1
    e=np.minimum(1,t/a)*np.minimum(1,(d-t)/r);return filt(x/len(ms)/3,None,cut)*e
def stab(ms,d=.42,cut=2600):t=T(d);return pad(ms,d,cut,.012,.12)*np.exp(-t*4)
def lead(m,d,g=1):
    t=T(d);vib=.0045*np.sin(2*np.pi*5.4*t)*np.minimum(1,t/.35);p=2*np.pi*np.cumsum(hz(m)*(1+vib-.03*np.exp(-t*28)))/SR
    x=sum(np.sin(p*k)/k**1.25 for k in range(1,9))+filt(rng.normal(size=len(t)),1500,5000)*.12
    return filt(x,None,3600)*np.minimum(1,t/.05)*np.minimum(1,(d-t)/.12)*g*.5
def choir(ms,d):
    t=T(d);x=np.zeros(len(t))
    for m in ms:
        for j in range(4):p=2*np.pi*hz(m+rng.normal()*.06)*t+rng.random()*6+.05*np.sin(2*np.pi*(4.6+j*.3)*t);x+=sum(np.sin(p*k)/k for k in range(1,12))
    y=filt(x,450,850)*1.5+filt(x,950,1300)*.8+filt(x,None,400)*.4
    return y/len(ms)/4*np.minimum(1,t/.35)*np.minimum(1,(d-t)/.5)
def clang(s=1):
    t=T(1.5);x=sum(np.sin(2*np.pi*f*s*t+rng.random()*6)*a*np.exp(-t*k) for f,a,k in[(1890,.8,5),(2743,1,6),(3921,.8,8),(5230,.6,11),(6817,.5,14),(8420,.3,20)])
    return x*.4+filt(rng.normal(size=len(t)),3000,12000)*np.exp(-t*60)
def whoosh(d=.4,lo=500,hi=4200):t=T(d);return filt(rng.normal(size=len(t)),lo,hi)*np.sin(np.pi*t/d)**2.5
def boom():
    t=T(2.8);p=2*np.pi*np.cumsum(38+75*np.exp(-t*11))/SR
    return np.tanh((np.sin(p)*np.exp(-t*2)*1.3+filt(rng.normal(size=len(t)),None,900)*np.exp(-t*3.2)*2.6+filt(rng.normal(size=len(t)),600,5000)*np.exp(-t*16))*1.6)
def bed(a,b,lo,hi,g,rate):
    t=T(b-a);x=filt(rng.normal(size=len(t)),lo,hi)*(.6+.4*np.sin(2*np.pi*rate*t))*np.minimum(1,t/.4)*np.minimum(1,(b-a-t)/.4);put(sfx,x,a,g,-.15);put(sfx,np.roll(x,2400),a,g,.15)
# ----- موسيقى: 120 نبضة، مقام حجاز على ري (D Eb F# G A Bb C)
put(mus,pad([26,38,45],7.2,420,1.5,.4),0,.55)
for m,t,d in[(62,1,1.2),(63,2.2,.5),(66,2.7,1),(63,3.7,.5),(62,4.2,.8)]:put(mus,lead(m+12,d),t,.13,.2)
for t in(0,2,4,4.5,4.75):put(mus,drum(54),t,.5)
put(mus,choir([50,57,62],2.3),5,.4);put(mus,drum(44,2),5,1);put(mus,stab([38,50,57,62],1.6),5,.8)
for a,ch in[(7,[38,45,50,54]),(9,[39,46,51,55]),(11,[38,45,50,57]),(13,[36,43,48,55]),(14.5,[38,45,50,54])]:put(mus,pad(ch,2.2 if a!=14.5 else 1.2,900,.3,.4),a,.5)
for i in range(34):
    t=7+i*.25
    if t<15.4:put(mus,drum(58 if i%8==0 else 74,.7),t,(.6 if i%8==0 else .22 if i%2==0 else .1)*(.6+i/70))
put(mus,choir([50,57,62,66],3),10.35,.42)
# التوتر
put(mus,pad([26,38,39],6.2,380,.6,.2),15.5,.55)
for i in range(24):put(mus,tick(),15.5+i*.25,.10+.007*i,.4*(-1)**i)
for i in range(6):put(mus,drum(50,.6),15.5+i,.4);put(mus,drum(50,.6),15.72+i,.25)
for m,t,d in[(74,16.5,.7),(75,17.2,.4),(74,17.6,.4),(72,18,.9),(70,19.2,.6),(69,19.8,1.4)]:put(mus,lead(m,d),t,.1,-.25)
x=whoosh(1.8,300,7000);put(sfx,x*np.linspace(0,1,len(x))**2,20,.5)
# المعركة 21.5 → 37
CH=[[38,45,50],[38,45,50],[39,46,51],[36,43,48]];MEL=[(62,.5),(63,.25),(66,.75),(67,.5),(69,1),(67,.25),(66,.25),(63,.5),(66,.5),(63,.25),(62,1.25),(69,.5),(70,.25),(72,.75),(74,1),(72,.25),(70,.25),(69,.5),(70,.5),(67,.25),(66,1.25)]
for i in range(int(14.4/.125)):
    t=21.5+i*.125;s=i%16;c=CH[(i//16)%4]
    if s in(0,6,10):put(mus,drum(56),t,.8)
    if s in(3,13,14):put(mus,drum(82,.6),t,.4,.25)
    if s in(4,12):put(mus,tick(.3),t,.5);put(mus,drum(110,.4),t,.3,-.2)
    if s%2==0:put(mus,tick(),t,.13,.4)
    if s in(0,3,6,8,11,14):put(mus,stab([m+12 for m in c]),t,.5)
    if s%2==0:put(mus,stab([c[0]],.2,900),t,.6)
    if s==0:put(mus,choir([m+12 for m in c]+[c[0]+24],2),t,.3)
t=23.5
for m,d in MEL:
    if t<35.4:put(mus,lead(m+12,d*.98),t,.2,.1);put(mus,lead(m,d*.98),t,.12,-.1)
    t+=d
put(mus,choir([38,50,57,62],2.4),35.95,.5);put(mus,stab([26,38,50],2,1500),35.95,1)
# السقوط ثم الفجر
put(mus,pad([38,45,50,53],4.8,800,.6,.3),37,.5)
for i in range(5):put(mus,drum(48,1.2),37+i,.5)
for m,t,d in[(69,38,1),(70,39,.5),(69,39.5,.5),(66,40,1.3)]:put(mus,lead(m,d),t,.12)
put(mus,choir([50,57,62,66],2.2),42.6,.5)
for a,ch,mm in[(44,[38,50,57,62,66],69),(46,[43,50,59,62,67],71),(48,[45,52,57,61,64],73),(50,[43,55,59,62,67],74),(51.6,[38,50,57,62,66,74],78)]:
    d=2.2 if a<51 else 2.6;put(mus,pad(ch,d,1700,.2,.5),a,.6);put(mus,choir(ch[1:],d),a,.34);put(mus,lead(mm+5 if a==46 else mm+5 if a==44 else mm,d*.9),a,.15)
    for k in range(4):
        if a<51:put(mus,drum(56 if k==0 else 74),a+k*.5,.55 if k==0 else .25)
put(mus,drum(42,2.4),51.6,1)
# ----- مؤثرات
bed(0,7,300,1400,.10,.22);bed(7,15.5,200,700,.05,.3);bed(15.5,21.5,250,600,.04,.17);bed(37,44,300,1500,.05,.4);bed(44,54,300,1600,.10,.2)
for t in(5,42.6):put(sfx,boom(),t,.6)
put(sfx,whoosh(.45),9.9,.6);put(sfx,clang(1.35),10.35,.22)
sh=T(.75);put(sfx,(filt(rng.normal(size=len(sh)),2500,9000)*np.sin(np.pi*sh/.75)+.25*np.sin(2*np.pi*np.cumsum(2200+2600*sh)/SR)*sh)*.9,13,.35);put(sfx,clang(1.5),14.5,.2)
for i in range(38):put(sfx,filt(rng.normal(size=4000),None,500)*np.exp(-np.arange(4000)/700),21.5+i*.08+rng.random()*.03,.5,rng.random()-.5)
def roar(d):
    t=T(d);x=np.zeros(len(t))
    for j in range(26):
        f=rng.uniform(115,235)*(1+.18*np.sin(np.pi*t/d)+.02*np.sin(2*np.pi*rng.uniform(4,7)*t+j));p=2*np.pi*np.cumsum(f)/SR;x+=sum(np.sin(p*k+j)/k**.8 for k in range(1,14))*np.clip((t-rng.random()*.3)/.2,0,1)
    return (filt(x,550,1100)+filt(x,2000,3000)*.4+filt(x,None,350)*.3)/26*np.minimum(1,(d-t)/.5)
put(sfx,roar(2.2),10.6,.45);put(sfx,roar(3),21.5,.55);put(sfx,roar(2.5),28.5,.4);put(sfx,roar(1.8),42.8,.6)
put(sfx,filt(rng.normal(size=24000),2500,9000)*.4,24.5,.25)
for t,g in((25,1.1),(26.9,.7),(27.6,.35),(28.4,.45),(28.6,.7),(29.9,.6)):put(sfx,boom(),t,g)
for t in(27.1,28,29.6,30.3):put(sfx,clang(1.1),t,.13,.4)
for i,h in enumerate(TL['clash']):
    put(sfx,whoosh(.26),31+h-.2,.7)
    if i<5:put(sfx,clang(.9+.12*(i%3)),31+h,.5,(-1)**i*.15)
put(sfx,whoosh(.3,900,9000),35.75,1.2);put(sfx,boom(),35.9,.9);put(sfx,clang(.7),35.9,.5)
put(sfx,whoosh(.9,150,1500),41.7,.8)
# ----- الراوي
env=np.zeros(N)
for i,a in enumerate(TL['voice']):
    sr,x=wavfile.read(f'voice/{i:02d}.wav');x=x/32768;x=filt(x,75);x=x/np.sqrt(np.mean(x[np.abs(x)>.02]**2))*.17
    x=np.tanh(x*1.5)/1.5;put(vo,x,a,1);k=int(a*SR);env[max(0,k-4000):k+len(x)+5000]=1
    if k+len(x)>N:print('overflow',i)
env=np.convolve(env[::48],np.ones(120)/120,'same').repeat(48)[:N]
ir=lambda d,g:np.concatenate([[0]*int(.02*SR),rng.normal(size=int(d*SR))*np.exp(-T(d)*5.5/d)*g])
def rev(b,d,w):
    o=b.copy()
    for c in(0,1):h=filt(ir(d,1),200,5500);h/=np.sqrt(np.sum(h**2));o[:,c]+=fftconvolve(b[:,c],h)[:N]*w
    return o
mus=rev(mus,2.4,.3);sfx=rev(sfx,1.8,.22);vo=rev(vo,1.2,.09)
rms=lambda b:np.sqrt(np.mean(b**2));print('rms',rms(mus),rms(sfx))
mix=mus*(.085/rms(mus))*(1-.55*env)[:,None]+sfx*(.06/rms(sfx))*(1-.45*env)[:,None]+vo
f=np.minimum(1,(DUR-np.arange(N)/SR)/1.2);mix=np.tanh(mix*f[:,None]*1.15)
wavfile.write(sys.argv[1],SR,(mix/np.abs(mix).max()*.95*32767).astype(np.int16))
