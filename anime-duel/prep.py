# يفصل الشخصيات عن الخلفية ويجهز طبقات كل لوحة
import cv2,numpy as np,os,sys
from rembg import new_session,remove
os.makedirs('/tmp/lay',exist_ok=True);ses=new_session('birefnet-general-lite')
for n in sys.argv[1:]:
    im=cv2.imread(f'art/{n}.jpg');m=remove(cv2.convertScaleAbs(im,alpha=1.5,beta=12),session=ses,only_mask=True)
    if n in('charge','leap','face','rival','lunge'):
        h=cv2.cvtColor(im,cv2.COLOR_BGR2HSV);k=((h[...,1]>140)&(h[...,2]>110)&((abs(h[...,0].astype(int)-88)<14)|(h[...,0]>170)|(h[...,0]<4))).astype(np.uint8)*255;m=np.maximum(m,cv2.GaussianBlur(k,(0,0),2))
    m=cv2.GaussianBlur(m,(0,0),1.2);cv2.imwrite(f'/tmp/lay/{n}_m.png',m)
    s=cv2.resize(im,None,fx=.25,fy=.25,interpolation=cv2.INTER_AREA);d=cv2.dilate(cv2.resize(m,s.shape[1::-1]),np.ones((13,13)))
    f=cv2.inpaint(s,(d>40).astype(np.uint8),9,cv2.INPAINT_TELEA);f=cv2.resize(f,im.shape[1::-1],interpolation=cv2.INTER_CUBIC)
    a=cv2.GaussianBlur(cv2.dilate(m,np.ones((25,25))),(0,0),9)[...,None]/255.;cv2.imwrite(f'/tmp/lay/{n}_b.png',im*(1-a)+f*a)
