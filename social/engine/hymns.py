"""Original solo-piano arrangements of public-domain hymn tunes, synthesised from scratch
(no samples, no soundfonts, so nothing to license)."""
import numpy as np, subprocess, sys
SR=44100
N={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
def hz(s):
    n=N[s[0]]; i=1
    while s[i] in '#b': n+=1 if s[i]=='#' else -1; i+=1
    return 440*2**((n+12*(int(s[i:])+1)-69)/12)
def piano(f,ring,vel):
    n=int(SR*ring); t=np.arange(n)/SR; out=np.zeros(n); B=0.00030*(f/261.6)**1.1
    for k in range(1,14):
        fk=k*f*np.sqrt(1+B*k*k)
        if fk>7500: break
        a=(1/k**1.45)*np.exp(-0.22*k*(1.25-vel)); T=2.6*(261.6/f)**0.5/(1+0.45*(k-1))
        e=0.75*np.exp(-t/(T*0.45))+0.25*np.exp(-t/(T*1.8))
        out+=a*e*(np.sin(2*np.pi*fk*t+k*.7)+.4*np.sin(2*np.pi*fk*1.0008*t+k*1.9))
    at=int(.009*SR); out[:at]*=np.sin(np.linspace(0,np.pi/2,at))**2
    r=int(.25*SR); out[-r:]*=np.linspace(1,0,r)**2
    return out*vel
def pad(f,dur,vel):
    n=int(SR*(dur+1.2)); t=np.arange(n)/SR; o=np.zeros(n)
    for d in (-.9982,1.0,1.0021):
        for k,a in ((1,1),(2,.32),(3,.12)): o+=a*np.sin(2*np.pi*f*abs(d)*k*t+k+d*9)
    e=np.minimum(t/1.1,1)*np.minimum((dur+1.2-t)/1.2,1); return o*np.clip(e,0,1)**1.3*vel
def render(tune,out,total):
    bpm,mel,ch=tune['bpm'],tune['mel'],tune['ch']; b=60/bpm
    L=np.zeros(int(SR*(total+4))); R=L.copy()
    def put(s,at,pan):
        i=int(at*SR); m=min(len(s),len(L)-i)
        if m>0: L[i:i+m]+=s[:m]*np.cos(pan*np.pi/2); R[i:i+m]+=s[:m]*np.sin(pan*np.pi/2)
    rng=np.random.default_rng(7); t=.12
    for note,d in mel:
        if note!='-':
            f=hz(note); hum=rng.normal(0,.008)
            put(piano(f,min(4.5,d*b+2.4),.80+rng.normal(0,.03)),max(0,t+hum),.56)
            if d>=2: put(piano(f/2,min(4,d*b+1.8),.22),t+.015,.5)
        t+=d*b
    t=.12
    for notes,d in ch:
        if notes:
            step=tune.get('arp',1)*b; k=0; tt=t
            while tt<t+d*b-.02:
                put(piano(hz(notes[k%len(notes)]),3.0,.36+rng.normal(0,.02)),tt+rng.normal(0,.006),.40); tt+=step; k+=1
            for q in notes[1:]: put(pad(hz(q),d*b,.016),t,.5)
        t+=d*b
    # hall reverb
    n=int(SR*3.0); tt=np.arange(n)/SR; wet=[]
    for ch_,sd in ((L,1),(R,2)):
        ir=np.random.default_rng(sd).normal(0,1,n)*np.exp(-tt/.62); ir=np.convolve(ir,np.ones(9)/9,'same'); ir[:int(.018*SR)]=0; ir/=np.sqrt((ir**2).sum())
        m=1<<int(np.ceil(np.log2(len(ch_)+n))); wet.append(np.fft.irfft(np.fft.rfft(ch_,m)*np.fft.rfft(ir,m),m)[:len(ch_)])
    S=np.stack([L+.34*wet[0],R+.34*wet[1]],1)[:int(SR*total)]
    fo=int(1.3*SR); S[-fo:]*=np.linspace(1,0,fo)[:,None]**1.6
    S=S/np.abs(S).max()*.85
    raw=(S*32767).astype('<i2').tobytes()
    subprocess.run(['ffmpeg','-y','-loglevel','error','-f','s16le','-ar',str(SR),'-ac','2','-i','-','-af','highpass=f=45,lowpass=f=9000,loudnorm=I=-16:TP=-1.5:LRA=9',out],input=raw,check=True)
T={}
# "New Britain" (Amazing Grace), 1829
T['amazing-grace']=dict(bpm=86,arp=1,mel=[('D4',1),('G4',2),('B4',.5),('G4',.5),('B4',2),('A4',1),('G4',2),('E4',1),('D4',2),('D4',1),('G4',2),('B4',.5),('G4',.5),('B4',2),('A4',1),('D5',3),('B4',4)],
 ch=[(None,1),(['G2','D3','B3'],3),(['G2','D3','B3'],3),(['C3','G3','E4'],3),(['G2','D3','B3'],3),(['G2','D3','B3'],3),(['E2','B2','G3'],3),(['D3','A3','F#4'],3),(['G2','D3','G3','B3'],4)])
# "Old Hundredth" (Doxology), 1551
T['old-hundredth']=dict(bpm=78,arp=1,mel=[('G4',2),('G4',1),('F#4',1),('E4',1),('D4',1),('G4',1),('A4',1),('B4',2),('B4',2),('B4',1),('A4',1),('G4',1),('C5',1),('B4',1),('A4',2),('G4',3)],
 ch=[(['G2','D3','B3'],2),(['G2','D3'],1),(['D3','A3'],1),(['C3','G3'],1),(['B2','G3'],1),(['E3','B3'],1),(['D3','F#3'],1),(['G2','D3','B3'],2),(['G2','D3','B3'],2),(['E3','B3'],1),(['D3','A3'],1),(['E3','B3'],1),(['A2','E3'],1),(['G2','D3'],1),(['D3','A3','F#4'],2),(['G2','D3','B3'],3)])
# "Eventide" (Abide With Me), 1861
T['abide-with-me']=dict(bpm=74,arp=1,mel=[('G4',2),('G4',1),('F4',1),('Eb4',2),('Bb4',2),('C5',1),('Bb4',1),('Bb4',1),('Ab4',1),('G4',4),('-',3)],
 ch=[(['Eb2','Bb2','G3'],2),(['Bb2','F3','D4'],2),(['C3','G3','Eb4'],2),(['G2','Eb3','Bb3'],2),(['Ab2','Eb3','C4'],1),(['Eb3','Bb3'],1),(['G2','Eb3'],1),(['Bb2','F3','D4'],1),(['Eb2','Bb2','G3','Bb3'],4),(['Eb2','Bb2','Eb4'],3)])
if __name__=='__main__':
    for k,v in T.items():
        render(v,f'audio/{k}.wav',15.0); print(k, sum(d for _,d in v['mel'])*60/v['bpm'], sum(d for _,d in v['ch'])*60/v['bpm'])
