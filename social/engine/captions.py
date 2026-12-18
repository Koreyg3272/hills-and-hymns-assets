import json
U='https://hillsandhymnsco.etsy.com/listing/'
Q={'fear-not':'"Fear thou not; for I am with thee: be not dismayed; for I am thy God." Isaiah 41:10 (KJV)',
'walk-by-faith':'"For we walk by faith, not by sight." 2 Corinthians 5:7 (KJV)',
'the-way':'"Jesus saith unto him, I am the way, the truth, and the life: no man cometh unto the Father, but by me." John 14:6 (KJV)',
'it-is-finished':'"When Jesus therefore had received the vinegar, he said, It is finished: and he bowed his head, and gave up the ghost." John 19:30 (KJV)'}
NM={'fear-not':'Fear Not','walk-by-faith':'Walk By Faith','the-way':'The Way, The Truth, The Life','it-is-finished':'It Is Finished'}
O={'fear-not-awake':"If it's late and your mind won't stop running, here is something steadier than tonight.",
'walk-trail':"Most of us want to see the whole trail before we start walking. Usually we get the next few steps.",
'way-thomas':"Thomas asked the honest question: how can we know the way?",
'finished-three-words':"Three words, and the work was done.",
'fear-not-isaiah':"Fear is good at talking. Isaiah wrote down an answer.",
'walk-markers':"Anyone who hikes knows the feeling. The last trail marker was a while back and the next one isn't in sight yet. You keep walking.",
'way-lost':"Plenty of people who know the way now were lost first.",
'fear-not-phone-call':"Some calls are hard to make. Take a minute with this one first.",
'way-direction':"Jesus didn't hand out a map. He said he was the way.",
'finished-earn-it':"You can stop trying to earn it. It was finished before you started.",
'walk-next-step':"You don't need the next ten years figured out today. Take the next step, then the one after it.",
'fear-not-2027':"A new year is coming, and the promise hasn't changed."}
TG={'fear-not':'#fearnot #isaiah4110 #christianapparel #bibleverse #faith','walk-by-faith':'#walkbyfaith #christianapparel #hikingfaith #bibleverse #faith','the-way':'#john146 #jesus #christianapparel #bibleverse #faith','it-is-finished':'#itisfinished #john1930 #christianapparel #bibleverse #jesus'}
T={'LONG SLEEVE':'Long Sleeve','T-SHIRT':'T-Shirt','HOODIE':'Hoodie','SWEATSHIRT':'Sweatshirt'}
KW={'LONG SLEEVE':'Christian long sleeve shirt','T-SHIRT':'Christian t-shirt','HOODIE':'Christian hoodie','SWEATSHIRT':'Christian sweatshirt'}
R='https://cdn.jsdelivr.net/gh/Koreyg3272/hills-and-hymns-assets@a50a1922c3c236ef2366bbb6537c5ce5d7e9de4c/'  # pinned: the host refuses any version of the repo over 50 MB
P=[]
for i,j in enumerate(json.load(open('hh_jobs.json'))):
    d=j['design']; n=f"{NM[d]} {T[j['ptype']]}"; s=j['slug']
    P.append(dict(n=i+1,slug=s,title=j['hook'].replace('\n',' '),board='217158081971791341' if j['ptype']=='T-SHIRT' else '217158081971791342',product=n,listing=U+j['pid'],video=R+f'videos/{s}.mp4',pin=R+f'pins/{s}.jpg',
      facebook=f"{O[s.replace('-v2','')]}\n\n{Q[d]}\n\n{n}, made to order: {U+j['pid']}",
      short=f"{O[s.replace('-v2','')]}\n\n{Q[d]}\n\n{n}. Link in bio.\n\n{TG[d]}",
      youtube_title=(j['hook'].replace('\n',' ')+' | '+j['ref']+' #Shorts')[:100],
      pin_title=f"{n}, {j['ref']} Bible Verse {KW[j['ptype']].split(' ',1)[1].title()}"[:100],
      pin_desc=f"{NM[d]} {KW[j['ptype']]} with {j['ref']} (KJV). Detailed vintage outdoor artwork{'' if j.get('made') else ' on soft garment-dyed Comfort Colors'}, made to order. A Christian gift for anyone who loves Scripture and the outdoors.",
      alt=f"Back of a {NM[d]} {KW[j['ptype']].replace('Christian ','')} with detailed vintage artwork and the reference {j['ref']}"))
json.dump(P,open('plan.json','w'),indent=1,ensure_ascii=False); print(len(P), max(len(p['pin_title']) for p in P), max(len(p['pin_desc']) for p in P), max(len(p['youtube_title']) for p in P)); print(P[0]['facebook']); print('--'); print(P[3]['short']); print('--'); print(P[7]['pin_title'],'|',P[7]['pin_desc'])
