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
def roar(d):
    t=T(d);x=np.zeros(len(t))
    for j in range(26):
        f=rng.uniform(115,235)*(1+.18*np.sin(np.pi*t/d)+.02*np.sin(2*np.pi*rng.uniform(4,7)*t+j));p=2*np.pi*np.cumsum(f)/SR;x+=sum(np.sin(p*k+j)/k**.8 for k in range(1,14))*np.clip((t-rng.random()*.3)/.2,0,1)
    return (filt(x,550,1100)+filt(x,2000,3000)*.4+filt(x,None,350)*.3)/26*np.minimum(1,(d-t)/.5)

# ===== الحوار: توتر هادئ
put(mus,pad([26,33,38],10.2,360,1.5,.8),0,.6);put(mus,pad([26,34,39],10,420,.8,.3),9.8,.6)
for m,t,d in[(74,.6,1.1),(75,1.7,.4),(74,2.1,1.2),(69,6.2,.5),(70,9.6,.6),(69,14.1,.5)]:put(mus,lead(m,d),t,.1,.25)
for t in(0,3.2,6.4,10,14.4):put(mus,drum(46,1.6),t,.75)
for i in range(16):put(mus,drum(52,.5),10+i*.45,.12+i*.018)
put(mus,choir([50,51,57],1.7),16.6,.3);put(sfx,boom(),17.15,.5);x=whoosh(1.2,400,9000);put(sfx,x,17.1,.35)
x=whoosh(1.15,300,9000);put(sfx,x*np.linspace(0,1,len(x))**2,20,1.3)
for i in range(9):put(mus,drum(60+i*3,.3),20.02+i*.12,.25+i*.05)
# ===== القتال 150 نبضة
B=.1;CH=[[38,45,50],[39,46,51],[36,43,48],[38,45,50]]
def bass(m,d):t=T(d);f=hz(m);return np.tanh((2*((t*f)%1)-1+np.sin(2*np.pi*f*t)*1.4)*2.4)*np.minimum(1,(d-t)/.03)*np.exp(-t*3)
def gtr(ms,d):
    t=T(d);x=sum(np.sign(np.sin(2*np.pi*hz(m+k)*t+m))+(2*((t*hz(m+k))%1)-1) for m in ms for k in(-.05,.05));return filt(filt(np.tanh(x*.9),110),None,3400)*np.minimum(1,t/.004)*np.minimum(1,(d-t)/.03)*np.exp(-t*2.2)
def snare(d=.28):t=T(d);return filt(rng.normal(size=len(t)),900,9000)*np.exp(-t*17)*1.2+np.sin(2*np.pi*190*t)*np.exp(-t*24)
def fight(a,b,mel=1):
    for i in range(int(round((b-a)/B))):
        t=a+i*B;s=i%16;c=CH[(i//16)%4]
        if s in(0,3,8,10):put(mus,drum(54,.6),t,.95)
        if s in(4,12):put(mus,snare(),t,.55)
        if s==15 or(i//16%4==3 and s>11):put(mus,snare(.14),t,.3);put(mus,drum(90,.3),t,.35)
        if s%2==0:put(mus,tick(.08),t,.12,.4)
        if s in(0,2,3,6,8,10,11,14):put(mus,gtr([c[0],c[1]],.17),t,.16,-.35);put(mus,gtr([c[0],c[1]+.03],.17),t,.16,.35)
        put(mus,bass(c[0]-(0 if s%4 else 0),.1),t,.24)
        if s in(0,6,12):put(mus,stab([m+12 for m in c]+[c[0]+24],.4,3200),t,.6)
        if s==0:put(mus,choir([m+12 for m in c]+[c[0]+24],1.6),t,.3)
fight(21.12,31.2)
MEL=[(74,.4),(75,.2),(78,.4),(79,.2),(81,.8),(79,.2),(78,.2),(75,.4),(78,.4),(74,.8),(81,.4),(82,.2),(84,.4),(86,1),(84,.2),(82,.2),(81,.4),(82,.4),(79,.4),(81,.8),(78,.2),(79,.2),(81,.4),(82,.4)]
t=21.92
for m,d in MEL:
    if t<31:put(mus,lead(m,d*.98),t,.22,.12);put(mus,lead(m-12,d*.98),t,.14,-.12)
    t+=d
put(mus,choir([38,50,57,62],2),31.2,.5);put(mus,drum(40,2.4),31.2,1)
# ===== الضربة الأخيرة
put(mus,pad([50,57],1,900,.3,.1),33.1,.3);t=T(2.9);put(mus,filt(sum(2*((t*hz(m)*(1+.0*t))%1)-1 for m in(38,45,50)),None,1500)*(t/2.9)**2,34,.12)
put(mus,choir([50,57,62,66],2.9),34,.42)
for i in range(24):put(mus,drum(56+i,.3),34.5+2.4*(1-(1-i/24)**1.5),.2+i*.025)
for m,t0,d in[(74,34,.6),(78,34.6,.6),(81,35.2,.6),(86,35.8,1.1)]:put(mus,lead(m,d),t0,.2)
put(mus,choir([38,50,57,62,66],2.6),37.38,.55);put(mus,stab([26,38,50,57],2.4,1600),37.38,1);put(mus,drum(38,2.6),37.38,1.1)
# ===== الفجر
for a,ch,mm in[(39.8,[38,45,50,57],None),(42.4,[38,50,57,62,66],81),(43.8,[43,50,59,62,67],83),(45.2,[38,50,57,62,66,74],86)]:
    d=2.8 if a>45 else 2.7 if a<40 else 1.6;put(mus,pad(ch,d,1500,.3,.6),a,.6);put(mus,choir(ch[1:],d),a,.3)
    if mm:put(mus,lead(mm-5,d*.9),a,.14)
put(mus,drum(42,2.4),45.2,1);put(mus,drum(56),42.4,.6);put(mus,drum(56),43.8,.6)
# ===== المؤثرات
bed(0,20,250,1100,.07,.21);bed(39.6,42.4,250,900,.05,.3);bed(42.2,48,300,1600,.12,.2)
for t0 in(3.2,10,18.3):put(sfx,whoosh(.35,200,1800),t0-.15,.3)
def zap(d=1.):t=T(d);return filt(rng.normal(size=len(t)),700,6500)*(rng.random(len(t)//480+1).repeat(480)[:len(t)]>.55)*np.exp(-t*2.2)
def slashs(t,g=1):put(sfx,whoosh(.24,900,9500),t-.1,1.1*g);put(sfx,clang(1.25),t+.03,.16*g)
put(sfx,zap(1.2),17.2,.4);put(sfx,zap(1.5),18.4,.35)
def scuff(t,g=.5):put(sfx,filt(rng.normal(size=int(.35*SR)),150,1500)*np.exp(-T(.35)*11),t,g)
def hit(t,p=.8,g=1):put(sfx,clang(p),t,.75*g);put(sfx,boom(),t,.85*g);put(sfx,whoosh(.2,900,9000),t-.13,.7*g)
# خطوات وضربات مطابقة لإطارات المبارزة
for t0 in(20.25,20.67,20.8,20.92,21.58,21.62,22.35,22.75,23.2,25.21,25.6,25.75):scuff(t0,.55)
hit(21.125,.8);put(sfx,zap(.5),21.15,.4);hit(21.833,.95,.85);slashs(22.333,1.1);slashs(22.708,1.2);put(sfx,clang(1.4),22.72,.25);put(sfx,whoosh(.3,300,5000),23.1,.7);hit(23.417,.72,1.1)
for i in range(3):put(sfx,clang(1.35+.1*i),23.53+i*.09,.13,(-1)**i*.4)
put(sfx,roar(1.1),23.8,.6)
for i in range(4):put(mus,drum(70,.25),23.8+i*.15,.4);scuff(23.8+i*.15,.5)
slashs(24.417,1.4);put(sfx,boom(),24.417,.8);put(sfx,zap(.6),24.42,.4)
slashs(25.208,.9);put(sfx,whoosh(.35,400,6000),25.6,.8);slashs(25.958,1.4);put(sfx,boom(),25.958,.5);put(sfx,boom(),26.417,.35);scuff(26.42,1);scuff(26.6,.7)
put(sfx,zap(.7),27,.45);x=whoosh(.6,300,7000);put(sfx,x*np.linspace(.2,1,len(x)),27.2,1.2);slashs(27.75,1.3);put(sfx,boom(),27.75,.8);put(sfx,zap(.7),27.75,.6)
put(sfx,boom(),28.417,1.1);put(sfx,zap(1.5),28.42,.9);put(sfx,clang(.9),28.43,.5);scuff(28.75,.9)
for i in range(7):put(sfx,clang(1.5+.07*(i%3)),28.65+i*.15,.1,(-1)**i*.4)
put(sfx,roar(.7),29.45,.45);put(sfx,boom(),29.833,1.2);put(sfx,zap(.7),29.84,.6)
hit(30.3,.72,.8)
for i in range(4):put(sfx,clang(1.3+.1*i),30.51+i*.18,.13,(-1)**i*.4)
put(sfx,boom(),31.2,1.5);put(sfx,boom(),31.45,.9);put(sfx,zap(1.7),31.2,.7)
put(sfx,whoosh(.9,200,5000),33.8,1);put(sfx,whoosh(.35,400,5000),34.7,.7);put(sfx,zap(1.3),34.85,.4);put(sfx,zap(.35),35.95,.4);put(sfx,whoosh(.45,500,9500),36.2,1.5)
put(sfx,clang(1.6),36.792,.7);put(sfx,boom(),36.792,.6);put(sfx,clang(.6),36.96,.5);put(sfx,boom(),37.38,1.7);put(sfx,boom(),37.6,.9);put(sfx,clang(1.7),37.45,.5);put(sfx,clang(2.1),37.62,.4)
for i in range(22):put(sfx,tick(.1),37.7+rng.random()*1.6,.25,rng.random()*1.6-.8)
put(sfx,whoosh(.7,200,3000),38.4,.8);put(sfx,boom(),39.708,.55);scuff(39.71,1);put(sfx,clang(1.9),39.8,.14);put(sfx,clang(2.2),39.98,.07);put(sfx,whoosh(.6,200,1800),41.35,.3)
mus[int(33*SR):int(33.12*SR)]*=.05;sfx[int(33*SR):int(33.12*SR)]*=.05
q=np.ones(N);q[int(36.96*SR):int(37.38*SR)]=.12;mus*=q[:,None]
# ----- الراوي
env=np.zeros(N)
for i,a in enumerate(TL['voice']):
    sr,x=wavfile.read(f'voice/{i:02d}.wav');x=x/32768;x=filt(x,75);x=x/np.sqrt(np.mean(x[np.abs(x)>.02]**2))*.17
    x=np.tanh(x*1.5)/1.5;put(vo,x,a,1.05);k=int(a*SR);env[max(0,k-4000):k+len(x)+5000]=1
    if k+len(x)>N:print('overflow',i)
env=np.convolve(env[::48],np.ones(120)/120,'same').repeat(48)[:N]
ir=lambda d,g:np.concatenate([[0]*int(.02*SR),rng.normal(size=int(d*SR))*np.exp(-T(d)*5.5/d)*g])
def rev(b,d,w):
    o=b.copy()
    for c in(0,1):h=filt(ir(d,1),200,5500);h/=np.sqrt(np.sum(h**2));o[:,c]+=fftconvolve(b[:,c],h)[:N]*w
    return o
mus=rev(mus,2.4,.3);sfx=rev(sfx,1.8,.22);vo=rev(vo,1.4,.13)
rms=lambda b:np.sqrt(np.mean(b**2));print('rms',rms(mus),rms(sfx))
mix=mus*(.1/rms(mus))*(1-.6*env)[:,None]+sfx*(.07/rms(sfx))*(1-.45*env)[:,None]+vo
f=np.minimum(1,(DUR-np.arange(N)/SR)/1.2);mix=np.tanh(mix*f[:,None]*1.15)
wavfile.write(sys.argv[1],SR,(mix/np.abs(mix).max()*.95*32767).astype(np.int16))
