"""Render test frames for jobs and save qc_sheet.jpg (one row per job). Usage: python3 qc.py jobs.json [slug ...]"""
import os,sys,json,cv2,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import engine as e
J=json.load(open(sys.argv[1])); sel=sys.argv[2:]; T=[0.4,2.2,4.0,6.5,9.3,11.8,14.3]; rows=[]
for j in J:
    if sel and j['slug'] not in sel: continue
    fr=e.build(j,None,stills=T); rows.append(np.hstack([cv2.resize(f,(216,384),interpolation=cv2.INTER_AREA) for f in fr])); print(j['slug'],'ok',flush=True)
cv2.imwrite('qc_sheet.jpg',np.vstack(rows),[1,85])
