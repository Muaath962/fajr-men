# يفصل الشخصيات عن الخلفية ويجهز طبقات كل لوحة
import cv2,numpy as np,os,sys
from rembg import new_session,remove
os.makedirs('/tmp/lay',exist_ok=True);ses=new_session('birefnet-general-lite') if '-moon' not in sys.argv else None
for n in [a for a in sys.argv[1:] if a[0]!='-' and '-moon' not in sys.argv]:
    im=cv2.imread(f'art/{n}.jpg');m=remove(cv2.convertScaleAbs(im,alpha=1.5,beta=12),session=ses,only_mask=True)
    if n in('charge','leap','face','rival','lunge'):
        h=cv2.cvtColor(im,cv2.COLOR_BGR2HSV);k=((h[...,1]>140)&(h[...,2]>110)&((abs(h[...,0].astype(int)-88)<14)|(h[...,0]>170)|(h[...,0]<4))).astype(np.uint8)*255;m=np.maximum(m,cv2.GaussianBlur(k,(0,0),2))
    m=cv2.GaussianBlur(m,(0,0),1.2);cv2.imwrite(f'/tmp/lay/{n}_m.png',m)
    s=cv2.resize(im,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA);d=cv2.dilate(cv2.resize(m,s.shape[1::-1]),np.ones((13,13)))
    f=cv2.inpaint(s,(d>40).astype(np.uint8),9,cv2.INPAINT_TELEA);f=cv2.resize(f,im.shape[1::-1],interpolation=cv2.INTER_CUBIC)
    a=cv2.GaussianBlur(cv2.dilate(m,np.ones((25,25))),(0,0),9)[...,None]/255.;cv2.imwrite(f'/tmp/lay/{n}_b.png',im*(1-a)+f*a)
# لوحة القفزة: سماء نظيفة وقمر كامل خلف الإمام
if 'leap' in sys.argv:
    a=cv2.imread('art/leap.jpg').astype(np.float32);g=cv2.imread('art/face.jpg');m=cv2.imread('/tmp/lay/leap_m.png',0);SH,SW=a.shape[:2]
    y,x=np.mgrid[0:SH,0:SW].astype(np.float32);cx,cy,R=657,545,458;gx,gy,gR=765,477,256
    v=(y/SH)[...,None];sky=np.float32((44,20,8))*(1-v)+np.float32((78,38,14))*v
    f=cv2.resize(cv2.GaussianBlur(cv2.dilate(cv2.resize(m,(SW//8,SH//8)),np.ones((13,13))),(0,0),9),(SW,SH))[...,None]/255.;f=np.clip(f*1.5,0,1);b=a*(1-f)+sky*f
    d=np.sqrt((x-cx)**2+(y-cy)**2);u=np.clip((R*1.22-d)/(R*.14),0,1)[...,None];halo=np.exp(-np.maximum(0,d-R)/80)[...,None]*np.float32((120,78,34));b=b*(1-u)+(sky+halo)*u
    s=R/gR;w=cv2.warpAffine(g,np.float32([[s,0,cx-s*gx],[0,s,cy-s*gy]]),(SW,SH),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE);k=np.clip((R-2-d)/3,0,1)[...,None]
    cv2.imwrite('/tmp/lay/leap_b.png',np.clip(b*(1-k)+w*k,0,255).astype(np.uint8))
