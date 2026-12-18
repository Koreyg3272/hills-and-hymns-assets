import engine as e, cv2, numpy as np, json, sys
from PIL import Image, ImageDraw
def pin(j,out):
    lt=j.get('light'); g=((104,112,98),(52,57,49)) if lt else ((232,222,200),(196,182,154)); main=e.CREAM if lt else e.INK; acc=e.TAN if lt else (134,104,58)
    p=e.product_plate(j['pid'],g[0],g[1],1.0,width=1000,cy=985); td=ImageDraw.Draw(Image.new('L',(4,4)))
    L=j['hook'].split('\n'); hs=104 if len(L)<3 else 86
    while max(td.textlength(x,font=e.font('corm-700',hs)) for x in L)>900: hs-=2
    f=e.font('corm-700',hs); ov=e.text([(l,f,0,main,0 if i==0 else -24) for i,l in enumerate(L)]); h=ov[0].shape[0]-120
    e.put(p,ov,int(330-h/2)-60)
    b=e.text([(j['ref'].upper()+'  ·  KJV',e.font('cinzel-600',34),3,acc,0),('HILLS & HYMNS',e.font('cinzel-700',44),4,main,6)]); e.put(p,b,1548-60)
    c=p[150:1770]; cv2.imwrite(out,cv2.resize(c,(1000,1500),interpolation=cv2.INTER_AREA),[1,92])
if __name__=='__main__':
    J=json.load(open('hh_jobs.json'))
    for j in J: pin(j,f"out/pins/{j['slug']}.jpg")
    cv2.imwrite('still_pins.jpg',np.vstack([np.hstack([cv2.resize(cv2.imread(f"out/pins/{j['slug']}.jpg"),(300,450),interpolation=cv2.INTER_AREA) for j in J[k:k+6]]) for k in (0,6)]),[1,88])
