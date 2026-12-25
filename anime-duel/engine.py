# محرك الأنمي: طبقات + رياح + طاقة + جسيمات + لقطات صدمة
import cv2,numpy as np,json,sys,subprocess,os,math
cv2.setNumThreads(1)
W,H,FPS=1080,1920,24;SW,SH=1530,2720;rng=np.random.default_rng
TL=json.load(open('timeline.json'));DUR=TL['dur']
cl=lambda v,a=0.,b=1.:max(a,min(b,v));mix=lambda a,b,u:a+(b-a)*u
eo=lambda u:1-(1-cl(u))**3;ei=lambda u:cl(u)**3;io=lambda u:cl(u)**2*(3-2*cl(u))
gy,gx=np.mgrid[0:H//4,0:W//4].astype(np.float32);gx=gx*4+1.5;gy=gy*4+1.5
_c={}
def art(n,im=None):
    if n in _c and im is None:return _c[n]
    if im is None:im=cv2.imread(f'art/{n}.jpg')
    q=cv2.resize(im,(SW//4,SH//4),interpolation=cv2.INTER_AREA);h=cv2.cvtColor(q,cv2.COLOR_BGR2HSV).astype(int)
    k=((h[...,1]>120)&(h[...,2]>95)&((abs(h[...,0]-88)<15)|(h[...,0]>168)|(h[...,0]<5))).astype(np.float32)
    if n in('hcu','pcu','dawn','hcuO','pcuO'):k*=0
    w=cv2.GaussianBlur(k,(0,0),9);w=np.clip(w*2.2,0,1);gl=cv2.GaussianBlur(q.astype(np.float32)*k[...,None],(0,0),16)
    d={'im':im,'key':w,'glow':gl}
    if os.path.exists(f'/tmp/lay/{n}_b.png'):d['bg']=cv2.imread(f'/tmp/lay/{n}_b.png');d['m']=cv2.imread(f'/tmp/lay/{n}_m.png',0)
    _c[n]=d;return d
# ===== رسمات متتابعة: وضعيات مرسومة + رسمات بينية + انتقال خاطف
_k={}
def sk(n):
    if n not in _k:
        im=cv2.imread(f'art/{n}.jpg');x=np.arange(256)/255.;h=np.bincount(cv2.cvtColor(im,6).ravel(),minlength=256)/im[...,0].size;g=1.
        while g>.58 and (h*x**g*255).sum()<(43 if n[0]=='A' or n=='face' else 38):g-=.02
        _k[n]=cv2.LUT(im,np.uint8(np.clip(x**g*255,0,255)))
    return _k[n]
def seq(sh,t):
    from tween import tween
    K=sh['keys'];i=max(j for j,k in enumerate(K) if k[0]<=t+1e-6 or j==0);f=round((t-K[i][0])*24);nx=K[i+1] if i+1<len(K) else None;r=round((nx[0]-t)*24) if nx else 99
    a=K[i][1];mv=0
    if f<3 and i:p=(K[i-1][1],a,(.8,.93,.98)[f]);mv=(1,.4,0)[f]
    elif nx and r<=2:p=(a,nx[1],(.3,.15)[r-1]);mv=(1,.4)[r-1]
    elif nx:
        h=(t-K[i][0])/(nx[0]-K[i][0]);p=(a,nx[1],round(.075*io(h)*30)/30)
    else:p=(a,a,0)
    key=tuple(p)
    if _c.get('sk')!=key:
        im=sk(p[0]) if p[2]==0 else tween(sk(p[0]),sk(p[1]),p[2]);art('SEQ',im);_c['sk']=key
    return mv
def cam(sh,t):
    C=sh['cam'];i=max(j for j,k in enumerate(C) if k[0]<=t+1e-6 or j==0)
    if i+1==len(C):return C[i][1:]
    u=io((t-C[i][0])/(C[i+1][0]-C[i][0]));return [mix(x,y,u) for x,y in zip(C[i][1:],C[i+1][1:])]
# الوجه أثناء الكلام: رمش من رسمة العيون المغلقة
EYES={'hcu':('heroB',(.56,.336,.17,.028)),'pcu':('rivalB',(.43,.3,.2,.055))}
# مناطق الرياح (مركز ونصف قطر بنسبة اللوحة، والقوة)
WIND={'hcu':[(.06,.46,.2,.09,13)],'dawn':[(.93,.27,.16,.05,9),(.9,.75,.2,.25,7)],'face':[(.07,.41,.1,.05,9),(.04,.6,.09,.14,12),(.95,.6,.1,.15,12)],'pcu':[(.08,.8,.22,.16,6)],'rival':[(.1,.6,.2,.3,8)],'charge':[(.22,.1,.18,.09,20),(.75,.35,.2,.15,14)],'lunge':[(.3,.1,.4,.13,18)],'leap':[(.12,.45,.2,.2,16),(.5,.62,.3,.14,8)],'hit':[(.2,.27,.28,.12,18)],'wave':[(.8,.35,.25,.2,14)],'block':[(.12,.1,.16,.07,18),(.1,.35,.18,.2,12)],'land':[(.12,.4,.13,.04,10)],'dodge':[(.3,.47,.2,.06,14),(.85,.42,.2,.12,10)]}
HEAD={'hcu':(.52,.36,.3,.17),'pcu':(.52,.32,.33,.2)};BOB=[None]
def wmap(n):
    k='w'+n
    if k in _c:return _c[k]
    a=np.zeros((SH//4,SW//4),np.float32);y,x=np.mgrid[0:SH//4,0:SW//4]
    for cx,cy,rx,ry,p in WIND.get(n,[]):a=np.maximum(a,p*np.exp(-(((x/(SW/4)-cx)/rx)**2+((y/(SH/4)-cy)/ry)**2)*1.1))
    _c[k]=a.astype(np.float32);return _c[k]
def maps(n,cx,cy,z,ang=0,ox=0,oy=0,t=0,wind=1,en=1,clamp=True):
    """إحداثيات الأخذ من اللوحة مع إزاحة الرياح والطاقة"""
    sc=H/SH*z;vx,vy=W/2/sc,H/2/sc;X,Y=cx*SW,cy*SH
    if clamp:X=cl(X,vx,SW-vx);Y=cl(Y,vy,SH-vy)
    c,s=math.cos(ang),math.sin(ang);dx,dy=gx-W/2-ox,gy-H/2-oy;mx=X+(c*dx+s*dy)/sc;my=Y+(-s*dx+c*dy)/sc
    q=(mx/4,my/4);T=math.floor(t*12)/12
    if n in WIND and wind:
        w=cv2.remap(wmap(n),q[0],q[1],1)*wind;p=mx*.011+my*.006
        mx=mx+w*np.sin(p-T*7)*.6;my=my+w*np.sin(p*1.3-T*8.5+1)
    if n in HEAD and BOB[0]:
        a,b,c_,e=HEAD[n];w=np.exp(-(np.maximum(0,((mx/SW-a)/c_)**2+((my/SH-b)/e)**2-.5)*1.6));v=BOB[0];mx=mx-w*np.float32(v[0]);my=my-w*np.float32(v[1])
    if en:
        k=cv2.remap(art(n)['key'],q[0],q[1],1)*en*4.2
        mx=mx+k*(np.sin(my*.021+T*13)+.6*np.sin(my*.047-T*19+mx*.02));my=my+k*(np.sin(mx*.019-T*11)+.6*np.sin(mx*.043+T*17))
    return mx,my,q
up=lambda m:cv2.resize(m,(W,H),interpolation=cv2.INTER_LINEAR)
def samp(img,m,border=cv2.BORDER_REFLECT):return cv2.remap(img,up(m[0]),up(m[1]),cv2.INTER_LINEAR,borderMode=border)
def base(n,cx,cy,z,t,ang=0,ox=0,oy=0,par=1.045,wind=1,en=1,fg=None,open_=0,flick=.3,shut=0):
    A=art(n)
    if 'bg' in A and par!=1 or fg:
        f=fg or {};mb=maps(n,cx,cy,1+(z-1)*.7 if z>1 else z,ang*.6,ox*.5,oy*.5,t,0,0);out=samp(A['bg'],mb).astype(np.float32)
        if f.get('bgblur'):out=zblur(out,f['bgblur'])
        mf=maps(n,cx,cy,z*par*f.get('z',1),ang+f.get('r',0),ox+f.get('x',0),oy+f.get('y',0),t,wind,en,clamp=not fg)
        im=samp(A['im'],mf,cv2.BORDER_REPLICATE).astype(np.float32);a=samp(A['m'],mf,cv2.BORDER_CONSTANT).astype(np.float32)/255
        if f.get('mblur'):
            k=int(f['mblur'])|1;K=np.zeros((k,k),np.float32);K[k//2]=1/k
            K=cv2.warpAffine(K,cv2.getRotationMatrix2D((k//2,k//2),f.get('mang',0),1),(k,k));K/=K.sum();im=cv2.filter2D(im*a[...,None],-1,K);a=cv2.filter2D(a,-1,K)
            out=out*(1-a[...,None])+im
        else:out=out*(1-a[...,None])+im*a[...,None]
        m=mf
    else:m=maps(n,cx,cy,z,ang,ox,oy,t,wind,en);out=samp(A['im'],m).astype(np.float32)
    if open_:
        B=art(n+'O')['im'];e={'hcu':(.555,.427,.1,.032),'pcu':(.43,.405,.15,.05)}[n];im2=samp(B,m).astype(np.float32)
        w=np.exp(-(np.maximum(0,((m[0]/SW-e[0])/e[2])**2+((m[1]/SH-e[1])/e[3])**2-.55)*3.5)).astype(np.float32);w=up(np.where(w>.02,w,0))[...,None]*open_;out=out*(1-w)+im2*w
    if shut:
        bn,e=EYES[n];im2=samp(art(bn)['im'],m).astype(np.float32);w=np.exp(-(np.maximum(0,((m[0]/SW-e[0])/e[2])**2+((m[1]/SH-e[1])/e[3])**2-.6)*4)).astype(np.float32);w=up(np.where(w>.02,w,0))[...,None]*shut;out=out*(1-w)+im2*w
    if en and flick:
        T=math.floor(t*12);g=up(cv2.remap(A['glow'],m[0]/4,m[1]/4,1,borderMode=cv2.BORDER_CONSTANT));out=out+g*(.45+flick*(rng(T).random()+.5*math.sin(T*2.1)))
    return out
def zblur(im,amt,c=(.5,.45)):
    s=cv2.resize(im,(W//2,H//2));o=s.copy();n=6
    for i in range(1,n):
        z=1+amt*i/n;M=np.float32([[z,0,c[0]*W/2*(1-z)],[0,z,c[1]*H/2*(1-z)]]);o+=cv2.warpAffine(s,M,(W//2,H//2),borderMode=cv2.BORDER_REPLICATE)
    return cv2.resize(o/n,(W,H))
def add(o,l,g=1):o+=l.astype(np.float32)*g
def lines(o,seed,n,r0,col,a,c=(540,850),add_=False,thick=.012):
    r=rng(int(seed*10));l=np.zeros((H,W,1),np.uint8)
    for _ in range(n):
        an=r.random()*math.tau;w=.002+r.random()*thick;q=r0*(1+r.random()*.8);p=[(c[0]+math.cos(an)*q,c[1]+math.sin(an)*q*1.35)]+[(c[0]+math.cos(an+s*w)*2600,c[1]+math.sin(an+s*w)*2600) for s in(-1,1)]
        cv2.fillPoly(l,[np.int32(p)],255,cv2.LINE_AA)
    k=l.astype(np.float32)/255*a
    if add_:o+=k*np.float32(col)
    else:o*=1-k;o+=k*np.float32(col)
def hl(o,seed,n,col,a,ang=0):
    r=rng(int(seed*10));l=np.zeros((H,W),np.uint8)
    for _ in range(n):
        y=r.random()*H;x=r.random()*W*1.4-300;L=300+r.random()*900;cv2.line(l,(int(x),int(y)),(int(x+L*math.cos(ang)),int(y+L*math.sin(ang))),int(90+r.random()*165),int(1+r.random()**3*9),cv2.LINE_AA)
    o+=l[...,None].astype(np.float32)/255*a*np.float32(col)
def sparks(o,age,c,n,seed,col=(150,220,255),sp=1500,g=900):
    if age<0 or age>.8:return
    r=rng(int(seed*10));l=np.zeros((H,W),np.uint8);d=1-age/.8
    for _ in range(n):
        an=r.random()*math.tau;v=sp*(.15+r.random());f=lambda q:(int(c[0]+math.cos(an)*v*(1-math.exp(-3*q))/3*1.6),int(c[1]+math.sin(an)*v*(1-math.exp(-3*q))/3*1.6+g*q*q))
        cv2.line(l,f(max(0,age-.045)),f(age),int(255*d),int(1+r.random()*4),cv2.LINE_AA)
    b=cv2.resize(cv2.GaussianBlur(cv2.resize(l,(W//4,H//4)),(0,0),5),(W,H));o+=(l[...,None]*1.+b[...,None]*1.3)/255*np.float32(col)
def ember(o,t,n,seed,col,up_=140,size=3):
    r=rng(int(seed*10));l=np.zeros((H,W),np.uint8)
    for i in range(n):
        x,y,p,q=r.random(4);X=(x*W+math.sin(t*1.6+i)*36+t*50*(q-.3))%W;Y=(y*H-t*up_*(.4+p))%H;cv2.circle(l,(int(X*8),int(Y*8)),int((1+p*size)*8),int(110+145*abs(math.sin(t*4+i))),-1,cv2.LINE_AA,3)
    b=cv2.resize(cv2.GaussianBlur(cv2.resize(l,(W//4,H//4)),(0,0),4),(W,H));o+=(l[...,None]*1.+b[...,None]*1.2)/255*np.float32(col)
def rubble(o,age,seed,n,c,col=(60,42,34),rim=(120,112,48),sp=900):
    r=rng(seed)
    for i in range(n):
        an=-math.pi*r.random();v=sp*(.3+r.random());x=c[0]+(r.random()-.5)*700+math.cos(an)*v*age;y=c[1]+math.sin(an)*v*age*1.2+1100*age*age;s=8+r.random()**2*46;k=5+int(r.random()*3);w=r.random(k)*.7;h=r.random(k)*.65;a0=r.random()*6+age*6*(r.random()-.5);p=np.float32([(x+math.cos(a0+(j+w[j])*math.tau/k)*s*(.55+h[j]),y+math.sin(a0+(j+w[j])*math.tau/k)*s*(.55+h[j])) for j in range(k)])
        cv2.fillPoly(o,[np.int32(p)],[*map(float,rim)],cv2.LINE_AA);cv2.fillPoly(o,[np.int32((p-p.mean(0))*.9+p.mean(0)+(2,3))],[*map(float,col)],cv2.LINE_AA)
def slash(o,age,p0,p1,p2,w,col,dur=.4):
    if age<0 or age>dur:return
    a=eo(age/.09);f=1-age/dur;q=lambda u:np.float32([(1-u)**2*p0[i]+2*u*(1-u)*p1[i]+u*u*p2[i] for i in(0,1)]);U=np.linspace(0,a,40);P=np.array([q(u) for u in U]);d=np.gradient(P,axis=0);N=np.stack([-d[:,1],d[:,0]],1);N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-6;th=(np.sin(np.clip(U/a,0,1)*np.pi)**.7*w*f)[:,None]
    for k,c_ in((1.5,(12,6,4)),(1.12,col),(.6,(255,255,250))):
        l=np.zeros((H,W,1),np.uint8);cv2.fillPoly(l,[np.int32(np.concatenate([P+N*th*k,(P-N*th*k*.45)[::-1]]))],255,cv2.LINE_AA);m=l.astype(np.float32)/255;o*=1-m;o+=m*np.float32(c_)
        if k==1.12:o+=cv2.resize(cv2.GaussianBlur(cv2.resize(l,(W//8,H//8)),(0,0),9),(W,H))[...,None]/255*np.float32(col)*.9*f
def impact(o,kind):
    """لقطة صدمة: حبر أبيض وأسود"""
    g=cv2.cvtColor(np.clip(o,0,255).astype(np.uint8),cv2.COLOR_BGR2GRAY);g=cv2.GaussianBlur(g,(0,0),1.6);e=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,31,-5);b=((g>np.percentile(g,72))|(e>0)).astype(np.float32)[...,None]
    if kind==0:o[:]=b*255
    elif kind==1:o[:]=(1-b)*np.float32((250,250,250))+b*np.float32((10,0,10))
    elif kind==2:o[:]=b*np.float32((40,20,225))+(1-b)*np.float32((8,2,6))
    else:o[:]=b*np.float32((225,235,60))+(1-b)*np.float32((10,4,2))
def shake(t,a):r=rng(int(t*24)+7);return (r.random()-.5)*2*a,(r.random()-.5)*2*a,(r.random()-.5)*a*.0009
yy,xx=np.mgrid[0:H,0:W].astype(np.float32);VIG=np.clip(1.12-((xx/W-.5)**2*1.5+(yy/H-.47)**2*1.15)*1.5,.35,1)[...,None]
TEAL,RED,WARM=(235,225,70),(70,40,255),(120,190,255)
def vol(i,t):
    e=ENV[i];k=int((t-TL['voice'][i])*24);return e[k] if 0<=k<len(e) else 0
def frame(t):
    sh=[s for s in TL['shots'] if s['at']<=t+1e-6][-1];s=t-sh['at'];d=sh['d'];p=s/d;k=sh['k'];q=0;T12=int(t*12)
    for a,m,l in TL['shake']:
        if 0<=t-a<l:q+=m*(1-(t-a)/l)**2
    ox,oy,an=shake(t,q);z0=1+q/700
    if k in('pcu','hcu'):
        # حركة الرأس مع الكلام ورمش العين
        f8=int(s*12);v_=vol(sh['v'],t);w_=rng(int(s*3)+sh['v']*50).random(2)-.5;w2=rng(int(s*3)+1+sh['v']*50).random(2)-.5;u_=io(s*3%1);BOB[0]=((w_[0]*(1-u_)+w2[0]*u_)*46,-min(v_,1.2)*17+(w_[1]*(1-u_)+w2[1]*u_)*26+4)
        sh_=max([{0:.6,1:1,2:1,3:.5}.get(round((t-b)*24),0) for b in sh.get('blink',[])]+[0])
    else:BOB[0]=None
    if k=='seq':
        mv=seq(sh,t);cx,cy,z=cam(sh,t);en=sh.get('en',1.2);o=base('SEQ',cx,cy,z*z0,t,an+.012*math.sin(t*1.7),ox+7*math.sin(t*2.3),oy+6*math.sin(t*3.1),par=1,wind=0,en=en,flick=.35)
        if mv:o=zblur(o,.07*mv,sh.get('foc',(.5,.45)))
        X=cl(cx,.5/z,1-.5/z);Y=cl(cy,.5/z,1-.5/z);S=lambda x,y:(int(W/2+(x-X)*W*z),int(H/2+(y-Y)*H*z))
        c=S(*sh['ctr']) if 'ctr' in sh else (540,850)
        if sh.get('ln'):lines(o,T12*3,sh['ln'],sh.get('r0',760),(16,8,6),.75,c)
        if sh.get('rush'):lines(o,T12*5,26,640,TEAL if sh['rush']>0 else RED,.32,c,True)
        for h in sh.get('hits',[]):
            a=t-h[0];q_=S(h[1],h[2]);col=[(200,235,255),TEAL,RED][h[3]]
            if 0<=a<.8:
                sparks(o,a,q_,int(110*h[4]),h[0]*10,col,2000*h[4]**.5)
                if a<.3:g=(1-a/.3);r=np.exp(-(((xx-q_[0])**2+(yy-q_[1])**2)/(210*h[4]*(.5+g))**2));add(o,r[...,None]*np.float32(col),g*1.1);lines(o,T12*3+1,int(60*g*h[4]),560,(255,250,240),.5*g,q_,True)
                if a<.6:
                    R_=eo(a/.6)*900*h[4];e=np.sqrt((xx-q_[0])**2+((yy-q_[1])*1.15)**2);add(o,np.exp(-((e-R_)/(10+30*a))**2)[...,None]*np.float32(col),(1-a/.6)*.5)
        for h in sh.get('dust',[]):
            a=t-h[0]
            if 0<=a<.9:
                r=rng(int(h[0]*100));l=np.zeros((H//8,W//8),np.float32)
                for _ in range(26):
                    dx=(r.random()-.5)*2;p0=S(h[1]+dx*.13+h[3]*eo(a/.9)*(.05+.18*r.random()),h[2]-.05*eo(a/.9)*r.random());cv2.circle(l,(p0[0]//8,p0[1]//8),int((8+r.random()*16)*(.4+eo(a/.9))),float(.25+r.random()*.3),-1,cv2.LINE_AA)
                l=cv2.resize(cv2.GaussianBlur(l,(0,0),3.5),(W,H))[...,None]*(1-a/.9);o=o*(1-l*.8)+l*.8*np.float32((150,128,112))
        if sh.get('rub'):rubble(o,.1+s*.5,sh['rub'],14,(540,1500))
        ember(o,t,34,sh['at'],sh.get('em',[190,180,120]),sh.get('eu',150))
        if any(0<=t-x<.04 for x in sh.get('ink',[])):impact(o,0)
    elif k=='face':
        o=base('face',.5,mix(.42,.46,io(p)),mix(1.0,1.1,io(p))*z0,t,an,ox,oy,par=1.03);ember(o,t,40,1,(150,130,60),60)
    elif k=='pcu':
        m=vol(sh['v'],t);z=mix(*sh['z'],p);o=base('pcu',sh.get('x',.5),sh.get('y',.42),z,t,mix(-.012,.012,p),0,0,par=1.03,open_=1 if m>.33 and T12%2==0 or m>.75 else 0,flick=0,shut=sh_);o*=np.float32([1,1,1+.03*math.sin(t*17)+.02*math.sin(t*31)]);ember(o,t,46,3,(40,110,255),160)
    elif k=='hcu':
        m=vol(sh['v'],t);z=mix(*sh['z'],p);o=base('hcu',sh.get('x',.5),sh.get('y',.4),z,t,mix(.01,-.01,p),0,0,par=1.03,open_=1 if m>.33 and T12%2==0 or m>.75 else 0,flick=0,shut=sh_);ember(o,t,36,5,(190,170,90),50)
    elif k=='eyes':
        o=base('eyes',.5,mix(.4,.42,p),mix(1.5,1.12,eo(p*1.4))*z0,t,an,ox,oy,en=1.5,flick=.5);g=cl((s-.25)/.25)*(.6+.4*math.sin(t*26))
        for ex,ey in((.24,.425),(.77,.395)):
            r=np.exp(-(((xx/W-ex)/.13)**2+((yy/H-ey)/.05)**2));add(o,r[...,None]*np.float32((40,190,255)),.55*g)
        if s<.12:o*=.1+s*6
        ember(o,t,60,8,TEAL,260)
    elif k=='rival':
        m=vol(4,t);o=base('rival',.52,.36,mix(1.12,1.3,eo(p)),t,an,ox,oy,en=1.6,flick=.5);lines(o,T12,40,760,(16,4,8),.75);ember(o,t,70,9,RED,220)
    elif k=='dash':
        # يندفعان من الجهتين حتى التصادم
        A=art('face');u=ei((s-.45)/.62);z=mix(1.1,1.4,u);mb=maps('face',.5,.46,z,an,ox,oy,t,0,0);o=samp(A['bg'],mb).astype(np.float32)
        if u>.02:o=zblur(o,.25*u,(.5,.5))
        for sgn,(x0,x1) in((-1,(0,.5)),(1,(.5,1))):
            mf=maps('face',.5,.46,z*mix(1,1.25,u),an-sgn*.16*u,ox-sgn*430*u,oy+sgn*0,t,1+2*u,1);im=samp(A['im'],mf).astype(np.float32);a=samp(A['m'],mf,cv2.BORDER_CONSTANT).astype(np.float32)/255;X=up(mf[0])/SW;a=a*((X>=x0)&(X<x1))
            if u>.03:
                kk=int(8+150*u)|1;K=np.zeros((1,kk),np.float32)
                if sgn<0:K[0,kk//2:]=1
                else:K[0,:kk//2+1]=1
                K/=K.sum();im2=cv2.filter2D(im*a[...,None],-1,K);a2=cv2.filter2D(a,-1,K);a3=np.maximum(a,a2);o=o*(1-a3[...,None])+np.where(a[...,None]>.5,im,im2/np.maximum(a2[...,None],.02))*a3[...,None]
            else:o=o*(1-a[...,None])+im*a[...,None]
        if u>.02:hl(o,T12,46,(235,225,160),.5*u)
    elif k=='charge':
        u=eo(p*1.5);o=base('charge',.5,.5,1.12,t,an,ox,oy,en=1.6,flick=.5,wind=1.5,fg={'z':mix(.42,1.0,u)*(1+.12*p),'y':mix(-120,0,u),'bgblur':.22,'x':math.sin(s*26)*10*(1-u)});lines(o,T12*3,70,mix(420,800,u),(18,8,4),.85,(560,720));lines(o,T12*5,30,700,TEAL,.35,(560,720),True);rubble(o,.12+s*.5,3,12,(540,1500))
    elif k=='lunge':
        u=eo(p*1.9);o=base('lunge',.5,.5,1.1,t,an,ox,oy,en=1.5,flick=.5,wind=1.5,fg={'z':mix(.6,1.02,u)*(1+.1*p),'x':mix(-160,0,u),'y':mix(-260,0,u),'bgblur':.2});lines(o,T12*7,80,mix(400,760,u),(10,4,12),.85,(520,600));lines(o,T12*5,34,650,RED,.45,(520,600),True)
    elif k=='clash':
        o=base('clash',sh.get('x',.5),sh.get('y',.42),mix(*sh['z'],eo(p*2))*z0+math.sin(t*40)*.004,t,an+math.sin(t*31)*.004,ox+math.sin(t*47)*4,oy,en=1.7,flick=.7);z=mix(*sh['z'],eo(p*2));c=(int(W/2+(.5-cl(sh.get('x',.5),.5/z,1-.5/z))*W*z),int(H/2+(.405-cl(sh.get('y',.42),.5/z,1-.5/z))*H*z))
        for i in range(int(s/.21)+1):sparks(o,s-i*.21,c,46 if i else 130,i+sh['at']*10,sp=1900 if i==0 else 1100)
        g=.5+.5*rng(T12).random()+max(0,1-s*4);r=np.exp(-(((xx-c[0])**2+(yy-c[1])**2)/(150+120*g)**2));add(o,r[...,None]*np.float32((190,235,255)),g*.9);lines(o,T12*3,36,820,(10,5,5),.7,c)
    elif k=='dodge':
        o=base('dodge',mix(.56,.46,io(p)),mix(.42,.56,io(p)),mix(1.45,1.12,io(p))*z0,t,an-.03+.05*p,ox,oy,en=1.4,flick=.6);slash(o,s-.08,(-80,900),(520,1000),(1200,560),60,RED,.35);slash(o,s-.95,(120,1660),(620,1500),(1180,820),80,TEAL,.4);sparks(o,s-.95,(760,1300),70,5,(235,235,150));lines(o,T12*3,30,860,(12,6,6),.7,(500,980));ember(o,t,50,12,WARM,200)
    elif k=='wave':
        u=eo(p*1.6);o=base('wave',mix(.62,.46,u),mix(.36,.5,u),mix(1.5,1.08,u)*z0,t,an,ox,oy,en=2.1,flick=.8,wind=1.6);[slash(o,s-a,(1080,200+i*90),(260-i*60,520),(-60,1750),74,RED,.42) for i,a in enumerate((.12,.62,1.0))];lines(o,T12*3,60,700,(8,4,14),.8,(700,620));lines(o,T12*5,24,640,RED,.4,(700,620),True);rubble(o,.1+s*.55,6,18,(500,1650),rim=(70,60,230))
    elif k=='block':
        o=base('block',mix(.6,.5,eo(p)),mix(.3,.46,eo(p)),mix(1.55,1.1,eo(p*1.2))*z0,t,an+.02,ox-26*p+math.sin(t*50)*4,oy,en=2,flick=.8,wind=1.8);c=(760,720);[sparks(o,s-i*.17,c,60,i+77,(170,170,255) if i%2 else (235,235,170),1500) for i in range(int(s/.17)+1)];hl(o,T12,34,(90,70,255),.55*(1-p*.4),2.75);lines(o,T12*3,34,860,(10,5,8),.7,c);rubble(o,.05+s*.5,9,14,(420,1780))
    elif k=='shock':
        o=base('shock',.5,mix(.36,.5,eo(p*1.3)),mix(1.7,1.0,eo(p*1.3))*z0,t,an,ox,oy,en=1.8,flick=.8);g=.6+.4*rng(T12).random();r=np.exp(-((xx/W-.5)/.09)**2)*np.clip(1.15-yy/H*1.9,0,1);add(o,r[...,None]*np.float32((255,250,240)),g*.8);R=eo(s/1.1)*1300;e=np.sqrt(((xx-540))**2+((yy-960)*3.1)**2);add(o,np.exp(-((e-R)/46)**2)[...,None]*np.float32((255,245,225)),(1-p)*1.1);rubble(o,.08+s*.4,15,22,(540,900),sp=1300);ember(o,t,60,16,(230,230,230),420)
    elif k=='calm':
        o=base('eyes',.62,.4,mix(1.9,2.05,p),t,en=.6,flick=.1);o*=.8
    elif k=='leap':
        u=eo(s/.75);st=ei((s-2.35)/.5);o=base('leap',.5,mix(.62,.4,u)+.05*st,mix(1.25,1.06,u),t,an,ox,oy,en=1.7,flick=.6,wind=1.5,fg={'y':mix(1500,0,u)-26*io((s-.75)/1.5)+900*st,'z':(1+.05*io((s-.7)/1.6))*(1+1.5*st),'mblur':90*(1-u)+110*st,'mang':90,'bgblur':.12*st+.1*(1-u),'x':-120*st});lines(o,T12*3,int(40+60*st),mix(900,520,st),(20,10,6),.75,(540,700));ember(o,t,60,18,TEAL,-520 if u<1 else 160);slash(o,s-2.72,(1180,-60),(700,900),(-120,1980),150,TEAL,.35)
    elif k=='impact':
        o=base('hit',.5,.42,1.35,t,en=0,flick=0,par=1);lines(o,T12*3,90,430,(255,255,255),1,(560,760),thick=.02);slash(o,.05,(1180,-60),(700,900),(-120,1980),150,(255,255,255),.35);impact(o,[0,1,2,0,3][min(4,int(s*24/2))])
    elif k=='hit':
        u=eo(p*.95);o=base('hit',.5,.46,1.12,t,an,ox,oy,en=1.6,flick=.6,wind=1.8,fg={'z':mix(1.6,.93,u),'y':mix(120,-40,u),'x':mix(-100,30,u),'r':mix(-.08,.05,u),'bgblur':.25*(1-p),'mblur':50*(1-u),'mang':-45});lines(o,T12*3,int(80*(1-p)+16),700,(12,8,5),.8,(560,760));lines(o,T12*5,26,620,TEAL,.45*(1-p),(560,760),True);rubble(o,.1+s*.35,21,22,(520,1300),(84,68,60),(170,160,120),1100);sparks(o,s,(560,1000),130,40,(235,240,170),2300,300)
    elif k=='land':
        o=base('land',.5,mix(.42,.5,io(p)),mix(1.3,1.08,io(p))*z0,t,an,ox,oy,en=1.2*(1-p*.6),flick=.6*(1-p));g=max(0,1-s*1.3);add(o,np.full((1,1,3),255,np.float32),g*.8);slash(o,s-.02,(1240,-60),(560,420),(-100,1150),120,TEAL,.7);ember(o,t,60,22,TEAL,-70);o*=1-.25*p
    elif k=='dawn':
        o=base('dawn',mix(.36,.5,io(p*1.2)),mix(.4,.47,io(p*1.2)),mix(1.3,1.06,io(p*1.2)),t,par=1.02,flick=0);r=np.exp(-(((xx/W-.12)/.5)**2+((yy/H-.42)/.3)**2));add(o,r[...,None]*np.float32((60,130,220)),.22+.04*math.sin(t*2));ember(o,t,46,25,(90,190,255),40);
        if s<.9:o+=(1-s/.9)*230
    o=o*VIG
    b=cv2.resize(cv2.GaussianBlur(np.maximum(0,cv2.resize(o,(W//6,H//6),interpolation=cv2.INTER_AREA)-150),(0,0),7),(W,H));o+=b*.55
    for a,col in TL['flash']:
        if 0<=t-a<.2:f=(1-(t-a)/.2)**1.6*(.95 if min(col)>150 else .5);o=o*(1-f)+np.float32(col)*f
    if TL['black'][0]<=t<TL['black'][1]:o*=0
    f=cl(max(1-t/.7,(t-DUR+.6)/.6));o*=1-f
    o+=rng(int(t*24)).normal(0,3.2,(H//2,W//2,1)).astype(np.float32).repeat(2,0).repeat(2,1)
    for c in CAPS:
        if c['a']<=t<c['b']:
            l=c['img'];y=c['y'];u=min(cl((t-c['a'])/.12),cl((c['b']-t)/.12));a=l[...,3:].astype(np.float32)/255*u;h=l.shape[0]
            if c.get('pop'):
                z=mix(1.7,1,eo((t-c['a'])/.2));M=cv2.getRotationMatrix2D((W/2,h/2),0,z);l=cv2.warpAffine(l,M,(W,h));a=l[...,3:].astype(np.float32)/255*u
            o[y:y+h]=o[y:y+h]*(1-a)+l[...,:3]*a
    return np.clip(o,0,255).astype(np.uint8)
def env():
    from scipy.io import wavfile
    r=[]
    for i in range(7):
        sr,x=wavfile.read(f'voice/{i:02d}.wav');x=np.abs(x/32768.);n=sr//24;e=np.array([np.sqrt(np.mean(x[j:j+n]**2)) for j in range(0,len(x),n)]);r.append(e/np.percentile(e,95))
    return r
ENV=env()
CAPS=json.load(open('/tmp/lay/caps.json'))
for c in CAPS:c['img']=cv2.imread(c['f'],-1)
if __name__=='__main__':
    out=sys.argv[1]
    if sys.argv[2]=='t':
        for i,t in enumerate(map(float,sys.argv[3].split(','))):cv2.imwrite(f'{out}/{sys.argv[4]}{i:02d}.jpg',cv2.resize(frame(t),(360,640),interpolation=cv2.INTER_AREA))
    else:
        a,b=int(sys.argv[3]),int(sys.argv[4]);f=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-threads','1','-preset','veryfast','-crf','16','-pix_fmt','yuv420p',f'{out}/{sys.argv[2]}.mp4'],stdin=subprocess.PIPE)
        for i in range(a,b):f.stdin.write(frame(i/FPS).tobytes())
        f.stdin.close();f.wait()
