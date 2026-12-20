"""Vertical ad-video engine. 1080x1920, 30 fps. One JSON job in, one MP4 out."""
import cv2, numpy as np, subprocess, json, sys, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H,FPS=1080,1920,30
BASE=os.path.dirname(os.path.abspath(__file__))
F=os.environ.get('HH_FONTS',os.path.join(BASE,'fonts'))+'/'; R=os.environ.get('HH_REPO',os.path.abspath(os.path.join(BASE,'..','..')))+'/'
PHOTOS=os.environ.get('HH_PHOTOS',os.path.join(BASE,'photos')); OUT=os.environ.get('HH_OUT',os.path.join(BASE,'out'))
CREAM=(239,228,203); TAN=(201,174,124); INK=(43,40,36)
def font(n,s): return ImageFont.truetype(F+n+'.ttf',s)
def ease(x): x=np.clip(x,0,1); return x*x*(3-2*x)
def eout(x): x=np.clip(x,0,1); return 1-(1-x)**3
def seg(t,a,b): return float(np.clip((t-a)/(b-a),0,1))
def wrap(d,txt,f,mw):
    out=[]
    for para in txt.split('\n'):
        cur=''
        for w in para.split():
            n=(cur+' '+w).strip()
            if d.textlength(n,font=f)<=mw or not cur: cur=n
            else: out.append(cur); cur=w
        out.append(cur)
    return out
def text(lines,shadow=.0,color=CREAM):
    """lines=[(string,font,letterspacing,color,gap_before)] centred -> premultiplied BGR uint8, alpha uint8"""
    tmp=ImageDraw.Draw(Image.new('L',(4,4))); hs=0; m=[]
    for s,f,ls,c,g in lines:
        w=sum(tmp.textlength(ch,font=f)+ls for ch in s)-ls if ls else tmp.textlength(s,font=f)
        a,dn=f.getmetrics(); hs+=g; m.append((w,hs,a+dn)); hs+=a+dn
    pad=60; im=Image.new('RGBA',(W,int(hs)+2*pad),(0,0,0,0)); d=ImageDraw.Draw(im)
    for (s,f,ls,c,g),(w,y,h) in zip(lines,m):
        x=(W-w)/2
        if ls:
            for ch in s: d.text((x,y+pad),ch,font=f,fill=(*c,255)); x+=tmp.textlength(ch,font=f)+ls
        else: d.text((x,y+pad),s,font=f,fill=(*c,255))
    a=np.asarray(im.split()[3]).astype(np.float32)/255; rgb=np.asarray(im.convert('RGB')).astype(np.float32)
    col=rgb*a[...,None]
    if shadow:
        sh=cv2.GaussianBlur(a,(0,0),16)*shadow; sh=np.clip(sh*1.6,0,shadow); na=a+sh*(1-a)
    else: na=a
    return (col[...,::-1].astype(np.uint8),na.astype(np.float32))
def put(fr,ov,y,f=1.0,dy=0):
    if f<=0: return
    c,a=ov; y0=int(round(y+dy)); h=c.shape[0]; s0=max(0,-y0); y1=max(0,y0); e=min(H,y0+h)
    if e<=y1: return
    roi=fr[y1:e].astype(np.float32); aa=(a[s0:s0+e-y1]*f)[...,None]
    fr[y1:e]=np.clip(roi*(1-aa)+c[s0:s0+e-y1].astype(np.float32)*f,0,255).astype(np.uint8)
def grain(h,w,amp,seed=3):
    g=np.random.default_rng(seed).normal(0,1,(h//2,w//2)).astype(np.float32); g=cv2.resize(g,(w,h),interpolation=cv2.INTER_LINEAR); return g*amp
def base(h,w,c0,c1,cx=.5,cy=.42,amp=2.4,seed=3):
    yy,xx=np.mgrid[0:h,0:w].astype(np.float32); r=np.sqrt(((xx/w-cx)/.75)**2+((yy/h-cy)/.62)**2); r=np.clip(r,0,1)[...,None]**1.4
    a=np.array(c0[::-1],np.float32)*(1-r)+np.array(c1[::-1],np.float32)*r
    return a+grain(h,w,amp,seed)[...,None]
def art_plate(path,c0,c1,width,top,S,hide=None,dark=True):
    """artwork composited on a brand ground at S x frame size"""
    h,w=int(H*S),int(W*S); bg=base(h,w,c0,c1)
    im=Image.open(path).convert('RGBA'); bb=im.getbbox()
    if hide: x0,y0,x1,y1=hide; im.paste((0,0,0,0),(x0,y0,x1,y1))
    im=im.crop(bb); tw=int(width*S); th=int(im.height*tw/im.width); im=im.resize((tw,th),Image.LANCZOS)
    A=np.asarray(im).astype(np.float32); x=(w-tw)//2; y=int(top*S); a=A[...,3:]/255; col=A[...,:3][...,::-1]
    if dark:  # soft light around the artwork
        m=np.zeros((h,w),np.float32); m[y:y+th,x:x+tw]=a[...,0]*col.mean(2)/255
        q=cv2.resize(m,(w//8,h//8),interpolation=cv2.INTER_AREA); q=cv2.GaussianBlur(q,(0,0),22*S); q=cv2.resize(q,(w,h)); bg+=q[...,None]*np.array([62,92,110],np.float32)*1.15
    roi=bg[y:y+th,x:x+tw]; roi[:]=roi*(1-a)+col*a
    return np.clip(bg,0,255).astype(np.uint8),(th/S)
def cam(plates,s,fx,fy,tx=W/2,ty=None):
    """camera: frame point (fx,fy) of the 1x layout lands at (tx,ty) with zoom s"""
    ty=fy if ty is None else ty
    S=min([k for k in plates if k>=s-1e-3] or [max(plates)]); z=s/S
    M=np.float32([[z,0,tx-fx*s],[0,z,ty-fy*s]])
    return cv2.warpAffine(plates[S],M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
class Motes:
    def __init__(s,n,up=False,col=(225,238,245),seed=5):
        r=np.random.default_rng(seed); s.x=r.uniform(0,W,n); s.y=r.uniform(0,H,n); s.v=r.uniform(26,80,n)*(-.45 if up else 1); s.p=r.uniform(0,6.3,n); s.r=r.choice([3,4,5,7],n,p=[.4,.3,.2,.1]); s.a=r.uniform(.18,.6,n); s.col=np.array(col,np.float32)
        s.sp={}
        for q in (3,4,5,7):
            k=q*3; g=np.mgrid[-k:k+1,-k:k+1].astype(np.float32); s.sp[q]=np.exp(-(g[0]**2+g[1]**2)/(2*(q*.62)**2))[...,None]
    def draw(s,fr,t,f):
        if f<=0: return
        for i in range(len(s.x)):
            k=s.r[i]*3; x=int((s.x[i]+26*np.sin(t*.7+s.p[i])+t*9)%(W+80))-40; y=int((s.y[i]+s.v[i]*t)%(H+80))-40
            x0,x1,y0,y1=max(0,x-k),min(W,x+k+1),max(0,y-k),min(H,y+k+1)
            if x1<=x0 or y1<=y0: continue
            sp=s.sp[s.r[i]][y0-y+k:y1-y+k,x0-x+k:x1-x+k]; roi=fr[y0:y1,x0:x1].astype(np.float32); fr[y0:y1,x0:x1]=np.clip(roi+sp*s.col*s.a[i]*f*.8,0,255).astype(np.uint8)
def product_plate(pid,c0,c1,S,width=1010,cy=905,plain=False):
    h,w=int(H*S),int(W*S); bg=base(h,w,c0,c1,cy=.46,amp=1.6)
    im=cv2.imread(os.path.join(PHOTOS,f'{pid}.jpg')); tw=int(width*S); im=cv2.resize(im,(tw,tw),interpolation=cv2.INTER_CUBIC if tw>im.shape[0] else cv2.INTER_AREA)
    if plain:  # light garment on a white studio ground: no cut-out, the photo's own white becomes the ground
        col=np.median(np.concatenate([im[:12].reshape(-1,3),im[-12:].reshape(-1,3),im[:,:12].reshape(-1,3),im[:,-12:].reshape(-1,3)]),0)
        out=np.empty((h,w,3),np.uint8); out[:]=col.astype(np.uint8); x=(w-tw)//2; y=int(cy*S-tw/2); out[y:y+tw,x:x+tw]=im; return out
    b=cv2.GaussianBlur(im,(0,0),1.2); im=cv2.addWeighted(im,1.45,b,-.45,0)
    g=cv2.GaussianBlur(im,(0,0),1.6*S); med=np.median(im[int(tw*.55):int(tw*.7),int(tw*.4):int(tw*.6)].reshape(-1,3),0).min(); th_=(228 if med<190 else 255-(255-med)*.55); mask=(g.min(2)<th_).astype(np.uint8)*255; mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((7,7),np.uint8)); mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((9,9),np.uint8))
    nl,lb,st,_c=cv2.connectedComponentsWithStats((mask==0).astype(np.uint8),connectivity=4); sil=np.full_like(mask,255); mn=g.min(2)
    for q_ in range(1,nl):
        bx,by,bw,bh,ar=st[q_]; edge=bx==0 or by==0 or bx+bw==tw or by+bh==tw
        if edge or (ar>120*S*S and by+bh/2>tw*.45 and mn[lb==q_].mean()>245): sil[lb==q_]=0
    nl,lb,st,_c=cv2.connectedComponentsWithStats((sil>0).astype(np.uint8)); sil=((lb==1+int(np.argmax(st[1:,4])))*255).astype(np.uint8)
    sm=(cv2.GaussianBlur(sil,(0,0),3.2*S)>140).astype(np.uint8)*255; e_=int(round((4 if med<190 else 5)*S))|1; al=cv2.GaussianBlur(cv2.erode(sm,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(e_,e_))),(0,0),1.1).astype(np.float32)/255
    if med<190:
        wh=cv2.dilate(cv2.GaussianBlur(im,(0,0),.8).min(2),np.ones((5,5),np.uint8)).astype(np.float32); k_=np.clip((214-wh)/30,0,1); k_[:,int(tw*.335):int(tw*.665)]=1; al=np.minimum(al,cv2.GaussianBlur(k_,(0,0),.9))
    x=(w-tw)//2; y=int(cy*S-tw/2); sh=np.zeros((h,w),np.float32); oy=int(34*S); sh[y+oy:y+oy+tw,x:x+tw]=al
    q=cv2.resize(sh,(w//8,h//8),interpolation=cv2.INTER_AREA); q=cv2.GaussianBlur(q,(0,0),5.5*S); sh=cv2.resize(q,(w,h)); bg*=1-.42*sh[...,None]
    roi=bg[y:y+tw,x:x+tw]; roi[:]=roi*(1-al[...,None])+im.astype(np.float32)*al[...,None]
    return np.clip(bg,0,255).astype(np.uint8)
def end_plate():
    bg=base(H,W,(70,66,60),(40,38,35),cy=.40,amp=1.8); bg=np.clip(bg,0,255).astype(np.uint8)
    # mountain line motif from the shop banner
    def ridge(pts,y,col,th):
        p=np.array([(int(x*W),int(y-v*H)) for x,v in pts],np.int32); cv2.polylines(bg,[p],False,col,th,cv2.LINE_AA)
    ridge([(0,.0),(.16,.052),(.25,.03),(.42,.095),(.54,.047),(.68,.082),(.80,.04),(1.0,.09)],1500,(86,92,98),4)
    ridge([(0,.03),(.2,.0),(.36,.044),(.52,.008),(.74,.05),(.88,.015),(1,.036)],1545,(66,71,76),3)
    lg=Image.open(R+'front/chest-sunrise-cross-print-dark-3.5in.png').convert('RGBA'); lg=lg.crop(lg.getbbox()); tw=330; lg=lg.resize((tw,int(lg.height*tw/lg.width)),Image.LANCZOS); A=np.asarray(lg).astype(np.float32); a=A[...,3:]/255; x=(W-tw)//2; y=560
    roi=bg[y:y+lg.height,x:x+tw].astype(np.float32); bg[y:y+lg.height,x:x+tw]=np.clip(roi*(1-a)+A[...,:3][...,::-1]*a,0,255).astype(np.uint8)
    return bg
DES={
 'fear-not':dict(art=R+'back-prints/fear-not-BACK-v2-dark.png',c0=(44,42,40),c1=(12,12,13),w=800,top=215,close=(1.95,540,640),hide=(0,3640,3600,4800),motes='snow',dark=True),
 'walk-by-faith':dict(art=R+'back-prints/walk-by-faith-BACK-v2-dark.png',c0=(52,56,42),c1=(22,24,18),w=800,top=215,close=(1.75,540,600),hide=(0,3500,3600,4800),motes='snow',dark=True),
 'the-way':dict(art=R+'back-prints/the-way-BACK-v2-dark.png',c0=(78,54,42),c1=(34,24,19),w=700,top=205,close=(1.75,500,610),hide=(1890,1900,3600,4100),motes='dust',dark=True),
 'it-is-finished':dict(art=R+'back-prints/it-is-finished-BACK-v2-charcoal.png',c0=(240,231,211),c1=(206,192,165),w=820,top=250,close=(1.65,540,925),hide=(0,0,3600,1740),motes='dust',dark=False),
 'be-the-light':dict(art=R+'back-prints/be-the-light-BACK-dark.png',c0=(50,50,52),c1=(18,18,20),w=900,top=470,close=(1.45,540,990),hide=(0,2100,3600,4800),motes='dust',dark=True),
 'it-is-well':dict(art=R+'back-prints/it-is-well-BACK-dark.png',c0=(34,58,48),c1=(12,24,20),w=820,top=330,close=(1.45,540,920),hide=(0,2210,3600,4800),motes='snow',dark=True),
 'go-ye':dict(art=R+'back-prints/01-go-ye-BACK-charcoal-for-khaki.png',c0=(222,212,184),c1=(178,166,132),w=640,top=230,close=(1.7,540,600),hide=(0,3000,3600,4800),motes='dust',dark=False),
 'not-ashamed':dict(art=R+'back-prints/not-ashamed-of-the-gospel-BACK-dark.png',c0=(38,36,34),c1=(12,12,13),w=900,top=380,close=(1.6,540,600),hide=(0,1100,3600,4800),motes='dust',dark=True),
 'joy-to-the-world':dict(art=R+'back-prints/joy-to-the-world-BACK-dark.png',c0=(56,56,58),c1=(22,22,24),w=860,top=300,close=(1.35,540,930),hide=(0,2200,3600,4800),motes='snow',dark=True)}
def build(job,out,stills=None):
    D=DES[job['design']]; dark=D['dark']; T=15.0; main=CREAM if dark else INK
    P={}; 
    Q={}
    for S in (1.0,1.45,2.0): P[S],ah=art_plate(D['art'],D['c0'],D['c1'],D['w'],D['top'],S,dark=dark); Q[S],_=art_plate(D['art'],D['c0'],D['c1'],D['w'],D['top'],S,hide=D['hide'],dark=dark)
    pb=job.get('ground') or (((104,112,98),(52,57,49)) if job.get('light') else ((232,222,200),(196,182,154))); PP={S:product_plate(job['pid'],pb[0],pb[1],S,plain=job.get('plain',False)) for S in (1.0,1.5)}
    E=end_plate(); mot=Motes(64 if D['motes']=='snow' else 38,up=D['motes']=='dust',col=(225,238,245) if dark else (120,150,175),seed=job.get('seed',5))
    td=ImageDraw.Draw(Image.new('L',(4,4)))
    hs=118; 
    while hs>70 and max(td.textlength(x,font=font('corm-700',hs)) for x in job['hook'].split('\n'))>860: hs-=2
    hf=font('corm-700',hs); hk=text([(l,hf,0,main,0 if i==0 else -26) for i,l in enumerate(job['hook'].split('\n'))],shadow=.55 if dark else 0)
    vf=font('corm-600',58); rf=font('cinzel-600',30)
    vl=wrap(td,job['verse'],vf,860); vs=text([(l,vf,0,main,0 if i==0 else -14) for i,l in enumerate(vl)]+[(job['cite'],rf,3,TAN if dark else (134,104,58),14)])
    cf=font('cinzel-700',66); sf=font('cinzel-600',31); lt=job.get('light'); pl=text([(job['pname'],cf if td.textlength(job['pname'],font=cf)<880 else font('cinzel-700',48),2,CREAM if lt else INK,0),(job['ptype'],sf,3,TAN if lt else (134,104,58),2)])
    e1=text([('HILLS & HYMNS',font('cinzel-700',80),4,CREAM,0),('Scripture and hymns, made to wear',font('corm-600i',52),0,CREAM,10)]); e2=text([(job.get('made','Made to order on Comfort Colors'),font('corm-600',46),0,(222,210,184),0),('HillsAndHymnsCo on Etsy',font('cinzel-600',36),1,TAN,16)])
    z0,cx,cy=D['close']; vy=D['top']+ah+46; n=int(T*FPS); idx=range(n) if stills is None else [int(s*FPS) for s in stills]; frames=[]
    if stills is None:
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',(job['audio'] if os.path.isabs(job['audio']) else os.path.join(BASE,job['audio'])),'-c:v','libx264','-preset',os.environ.get('PRESET','veryfast'),'-crf',os.environ.get('CRF','22'),'-pix_fmt','yuv420p','-profile:v','high','-c:a','aac','-b:a','160k','-ar','44100','-movflags','+faststart','-t',str(T),out],stdin=subprocess.PIPE)
    A,B,C=3.0,8.5,12.6
    for i in idx:
        t=i/FPS
        if t<B+.35:
            k=ease(seg(t,A-.15,A+1.75)); s=(z0-.10*t/A if t<A else z0-.10-.02*(t-A))*(1-k)+(1.0+.012*(t-A))*k
            fx=cx*(1-k)+540*k; fy=cy*(1-k)+960*k; rv=ease(seg(t,A+.45,A+1.7)); fr=cam(Q,s,fx,fy,540,960) if rv<1 else cam(P,s,fx,fy,540,960)
            if 0<rv<1: fr=cv2.addWeighted(fr,1-rv,cam(P,s,fx,fy,540,960),rv,0)
            br=(.40 if dark else .0)*(1-k)
            if dark: fr=cv2.convertScaleAbs(fr,alpha=.44+.56*k,beta=0)
            else: fr=cv2.addWeighted(fr,.24+.76*k,np.full_like(fr,tuple(int(v) for v in D['c0'][::-1])),.76-.76*k,0)
            mot.draw(fr,t,.75 if dark else .25)
            put(fr,hk,960-hk[0].shape[0]/2-40,1-ease(seg(t,A-.35,A+.15)),dy=-18*ease(seg(t,A-.35,A+.15)))
            v=ease(seg(t,A+1.5,A+2.2)); put(fr,vs,vy-60,v,dy=22*(1-v))
        if t>=B:
            u=t-B; s=1.0+.035*u if u<2.15 else 1.40+.03*(u-2.15); g=cam(PP,s,540,905 if u<2.15 else job.get('detail',700),540,930)
            if u<2.15: l=ease(seg(u,.15,.6)); put(g,pl,255-60,l,dy=-14*(1-l))
            if t<B+.35: w=ease(seg(t,B,B+.35)); fr=cv2.addWeighted(fr,1-w,g,w,0)
            else: fr=g
        if t>=C:
            e=E.copy(); w=ease(seg(t,C+.10,C+.6)); put(e,e1,860-60,w,dy=16*(1-w)); w2=ease(seg(t,C+.35,C+.9)); put(e,e2,1120-60,w2,dy=16*(1-w2))
            q=ease(seg(t,C,C+.3)); fr=e if q>=1 else cv2.addWeighted(fr,1-q,e,q,0)
        if stills is None: ff.stdin.write(fr.tobytes())
        else: frames.append(fr)
    if stills is None: ff.stdin.close(); ff.wait(); return out
    return frames
if __name__=='__main__':
    J=json.load(open(sys.argv[1])); sel=sys.argv[2:] 
    for j in J:
        if sel and j['slug'] not in sel: continue
        os.makedirs(OUT,exist_ok=True); o=os.path.join(OUT,f"{j['slug']}.mp4"); build(j,o); print(j['slug'],os.path.getsize(o)//1024,'KB',flush=True)
