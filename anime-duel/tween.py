# رسمات بينية: تدفق بصري RIFE بين كل رسمتين، والتشويه على الدقة الكاملة
import sys,cv2,numpy as np,torch,torch.nn.functional as F
sys.path.insert(0,'/tmp/rf')
from rifenet.IFNet_HDv3 import IFNet
torch.set_num_threads(1);torch.set_grad_enabled(False)
N=IFNet('cpu').eval();sd=torch.load('/tmp/rf/rifenet/flownet.pkl',map_location='cpu');N.load_state_dict({k.replace('module.',''):v for k,v in sd.items()},strict=False)
W,H=1088,1920
def flow(a,b,t,w=640,h=1152,s=(16,8,4,2)):
    f=lambda i:torch.from_numpy(cv2.resize(i,(w,h),interpolation=cv2.INTER_AREA)[...,::-1].copy()).permute(2,0,1)[None].float()/255
    # تفتيح مؤقت حتى يلقط التدفق التفاصيل الداكنة
    x=torch.cat((f(a),f(b)),1)**.6
    fl,m,_=N(x,t,list(s));return fl[3][0].permute(1,2,0).numpy(),m[0,0].numpy()
def tween(a,b,t,**k):
    H,W=a.shape[:2];fl,m=flow(a,b,t,**k);sx,sy=W/fl.shape[1],H/fl.shape[0];fl=cv2.resize(fl,(W,H));m=cv2.resize(m,(W,H))[...,None]
    y,x=np.mgrid[0:H,0:W].astype(np.float32);r=lambda i,f:cv2.remap(i,x+f[...,0]*sx,y+f[...,1]*sy,1,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    return np.clip(r(a,fl[...,:2])*m+r(b,fl[...,2:])*(1-m),0,255).astype(np.uint8)
