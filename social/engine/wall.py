import engine as e, cv2, numpy as np
from PIL import Image, ImageDraw
W,H=1290,2796
V={'fear-not':('Fear thou not;\nfor I am with thee','ISAIAH 41:10'),'walk-by-faith':('For we walk by faith,\nnot by sight','2 CORINTHIANS 5:7'),'the-way':('I am the way,\nthe truth, and the life','JOHN 14:6'),'it-is-finished':('He said,\nIt is finished','JOHN 19:30')}
def text(lines):
    tmp=ImageDraw.Draw(Image.new('L',(4,4))); hs=40; im=Image.new('RGBA',(W,900),(0,0,0,0)); d=ImageDraw.Draw(im)
    for s,f,ls,c,g in lines:
        hs+=g; w=sum(tmp.textlength(ch,font=f)+ls for ch in s)-ls; x=(W-w)/2
        for ch in s: d.text((x,hs),ch,font=f,fill=(*c,255)); x+=tmp.textlength(ch,font=f)+ls
        a,b=f.getmetrics(); hs+=a+b
    return im.crop((0,0,W,int(hs+40)))
def wall(k,out):
    D=e.DES[k]; dark=D['dark']; main=e.CREAM if dark else e.INK; acc=e.TAN if dark else (134,104,58)
    bg=e.base(H,W,D['c0'],D['c1'],cy=.56,amp=2.2)
    im=Image.open(D['art']).convert('RGBA'); bb=im.getbbox(); im.paste((0,0,0,0),D['hide']); bb=im.getbbox(); im=im.crop(bb)
    bw,bh=(1010,1230) if k!='it-is-finished' else (1010,900); s=min(bw/im.width,bh/im.height); im=im.resize((int(im.width*s),int(im.height*s)),Image.LANCZOS)
    A=np.asarray(im).astype(np.float32); a=A[...,3:]/255; col=A[...,:3][...,::-1]; x=(W-im.width)//2; y=int(1500-im.height/2)
    if dark:
        m=np.zeros((H,W),np.float32); m[y:y+im.height,x:x+im.width]=a[...,0]*col.mean(2)/255; q=cv2.GaussianBlur(cv2.resize(m,(W//8,H//8),interpolation=cv2.INTER_AREA),(0,0),26); bg+=cv2.resize(q,(W,H))[...,None]*np.array([62,92,110],np.float32)*1.1
    r=bg[y:y+im.height,x:x+im.width]; r[:]=r*(1-a)+col*a
    v,ref=V[k]; L=[(l,e.font('corm-700',92),0,main,0 if i==0 else -20) for i,l in enumerate(v.split('\n'))]+[(ref,e.font('cinzel-600',38),5,acc,26)]
    t=text(L); T=np.asarray(t).astype(np.float32); ta=T[...,3:]/255; ty=int(y+im.height+40); r=bg[ty:ty+t.height]; r[:]=r*(1-ta)+T[...,:3][...,::-1]*ta
    w=text([('HILLS & HYMNS',e.font('cinzel-600',26),6,main,0)]); T=np.asarray(w).astype(np.float32); ta=T[...,3:]/255*.5; r=bg[2500:2500+w.height]; r[:]=r*(1-ta)+T[...,:3][...,::-1]*ta
    o=np.clip(bg,0,255).astype(np.uint8); cv2.imwrite(out+'.jpg',o,[1,93])
    c=o[108:2688]; cv2.imwrite(out+'-pin.jpg',cv2.resize(c,(1080,2160),interpolation=cv2.INTER_AREA),[1,92]); return o
import os; os.makedirs('out/wall',exist_ok=True)
S=[wall(k,f'out/wall/{k}-lock-screen') for k in V]
cv2.imwrite('still_wall.jpg',np.hstack([cv2.resize(s,(387,839),interpolation=cv2.INTER_AREA) for s in S]),[1,88])
