"""Step 2: turn cache/listing.json into the static Stremio addon in docs/."""
import hashlib, json, os, re, shutil, sys, time, unicodedata, datetime, statistics as st, urllib.request, urllib.error
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote
import posters
VERSION="1.1.0"; TOP="الأكثر مشاهدة"; BASE="https://adham3322.github.io/stremio-aflam/"
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,"cache"); D=os.path.join(HERE,"docs")
AR="\u0600-\u06ff"
DIG=str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","01234567890123456789")
SEP=re.compile(r"\s*[|׀│/¦]+\s*|\s+[-–—_]+\s+|\s*[-–—]{2,}\s*")
def clean(t):
    t=(t or "").translate(DIG).replace("׃",":").replace("˖",".").replace("״",'"')
    t="".join(" " if unicodedata.category(ch) in("So","Cs","Cf","Sk","Cn","Co") else ch for ch in t)
    t=re.sub(r"[\u064b-\u0652\u0640\ufe0f\u20e3]","",t)
    return re.sub(r"\s+"," ",t).strip()
def norm(t):
    t=clean(t).lower()
    for a,b in(("[أإآٱ]","ا"),("ى","ي"),("ة","ه"),("ؤ","و"),("ئ","ي")): t=re.sub(a,b,t)
    t=re.sub(r"\bال","",t); return re.sub(rf"[^{AR}a-z0-9]","",t)
def arabic(t): return len(re.findall(rf"[{AR}]",t))>=2
NOISE=re.compile(r"لأول مرة( على اليوتيوب| علي اليوتيوب)?|لاول مرة( على اليوتيوب| علي اليوتيوب)?|علي اليوتيوب|على اليوتيوب|حصري(ا|اً)?( على| علي)? ?(النهار|سي بي سي|CBC|ON|dmc)?|(ال)?نادر(?= |$)|بدون فواصل( إعلانية)?|بدون حذف( مشاهد)?|ب?جود[ةه] ?(عالي[ةه]|محس[نّ]+[ةه]|خيالي[ةه]|ممتاز[ةه])?( ومرتفع[ةه])?|[أا]على جود[ةه]|عالي[ةه]|\b(full ?hd|fhd|uhd|hdtv|hd|4k|2k|1080p?|720p?)\b|كامل[ةه]?|الكامل[ةه]?|الحلقات|حلقات|\b(series|movie|film|official|eps?|episodes?|full)\b|[\"“”«»\[\]{}()!؟?*#.,،:~•]+|\b20[012]\d\b",re.I)
def scrub(t): return re.sub(r"\s+"," ",NOISE.sub(" ",t)).strip(" -–—_|")

NAMES=json.load(open(os.path.join(HERE,"names.json"))); REN={norm(k):v for k,v in NAMES["rename"].items()}; DROP={norm(k) for k in NAMES["skip"]}
def final(n): return None if not n or norm(n) in DROP else REN.get(norm(n),n)
# ---------- films and plays ----------
BAD=re.compile(r"ملخص|قفشات|ساع[ةه] من|سهر[ةه] |مشاهد|مشهد|مسلسل|الحلق[ةه]|حلق[ةه]|صالون|لقاء|تجميع|برنامج|كواليس|هالة شو|أفيش|افيش|ليلتي|اغاني|أغاني|حفل|حفلة|ساع[ةه] كامل|من فيلم|الفصل|اقوى|أقوى|أقوي|اقوي|مقلب|حوار|ذكريات|وثائقي|تسجيلي|فوازير|سهرات|مجمع|ج ?[12]$|كل ما تريد|قصة فيلم|ريأكشن|رياكشن|أفضل|افضل|trailer|promo",re.I)
PLAY=re.compile(r"مسرحي[ةه]|play",re.I); TV=re.compile(r"تمثيلي[ةه]|الفيلم التل[يى]?[فڤ]زيون[يى]|أفلام التل[يى]?فزيون|السهر[ةه] التل",re.I)
FILM=re.compile(r"فيلم|الفيلم|movie|أفلام|افلام",re.I)
CLICK=re.compile(r"شاهد قبل|قلب الدنيا|الممنوع ال|\+ ?18|18 ?\+|للكبار|[أا]جر[أا] |[أا]خطر فيلم|ممنوع من العرض|الحذف|هتموت|مش هتصدق|فضيحة|ساخن",re.I)
def quoted(t,cast):
    """Maspero style: kind "NAME" .. cast - cast"""
    m=re.search(r'"\s*([^"]{2,60}?)\s*"(.*)$',t)
    if m and arabic(m.group(1)) and not re.search(r"^(HD|جود|كامل|تامر حسني)",m.group(1)):
        rest=re.sub(r"^[\s.|׀:\-–—]+","",m.group(2)); return scrub(m.group(1)),cast or " ، ".join(x.strip(" .,،") for x in SEP.split(rest) if x and x.strip(" .,،"))
    m=re.match(r"^(.*?\S)\s*\.\.+\s*([^.]+\s[-–]\s.+)$",t)
    if m: return m.group(1),cast or " ، ".join(x.strip() for x in SEP.split(m.group(2)) if x and x.strip())
    return None
def tidycast(c):
    c=c.replace("#","").replace("_"," ").replace('"'," ")
    c=re.split(r"\b(?:FULL|HD|FHD|UHD|4K|2K|جود[ةه]|الفيلم|شاشة|حصري\w*|بجود[ةه]|بدون|نسخ[ةه]|الحلق[ةه]|كامل[ةه]? (?:HD|ب))\b|[(|׀]",c)[0]
    c=re.sub(r"\s+"," ",c).strip(" -–|'.،:"); return c if len(c)>4 else ""
def onlyar(n):
    """Keep the Arabic half of a bilingual name."""
    if arabic(n) and re.search("[A-Za-z]{3}",n):
        a=[x for x in re.split(r"\s*[-–:]\s*",n) if arabic(x) and not re.search("[A-Za-z]{3}",x)]
        if a: return " - ".join(a)
    return n
def film_name(raw):
    t=clean(raw); cast=""
    m=re.search(r"بطول[ةه]\s*(?:النجم[ةه]?|النجوم|كل من|الفنان[ةه]?|ال)?\s*:?\s*(.+)$",t)
    if m: cast=m.group(1); t=t[:m.start()]
    q=quoted(t,cast)
    if q:
        t,cast=q
        if re.search(r'"',clean(raw)): return (t,tidycast(cast)) if len(norm(t))>=2 else (None,None)
    parts=[p for p in SEP.split(t) if p and p.strip()]
    def strip(p):
        p=re.sub(r"^.*?(?=\b(ال)?(فيلم|مسرحي[ةه]|تمثيلي[ةه])\b)","",p) if re.search(r"\b(ال)?(فيلم|مسرحي[ةه]|تمثيلي[ةه])\b",p) else p
        p=re.sub(r"^(حصري\w*\s*)?(و?ال)?(فيلم|مسرحي[ةه]|تمثيلي[ةه]|سهر[ةه]|أفلام|افلام)\b\s*","",p)
        p=re.sub(r"^(ال)?(عربي|كوميدي[ةه]?|رومانسي|نادر|تل[يى]?[فڤ]زيوني[ةه]?|درامي|اكشن والاثارة|أكشن|الاكشن|الأكشن|التليفزيون|التلفزيون|التاريخي|الديني|الاستعراضي|المصري|الاجتماعي|الغنائي|الحربي|البوليسي)(?=\s|:|$)\s*:?\s*","",p)
        return scrub(p)
    names=[(strip(p),p) for p in parts]; names=[(a,b) for a,b in names if arabic(a)]
    if not names: return None,None
    i=next((k for k,(a,b) in enumerate(names) if re.search(r"فيلم|مسرحي|تمثيلي",b) and len(norm(a))>=2),0)
    name=names[i][0]
    if not cast:
        rest=[b for k,(a,b) in enumerate(names) if k!=i and not re.search(r"فيلم|جود|حصري|كامل|شاهد|دراما|رحلة|من |HD",b)]
        cast=" ، ".join(x.strip(" ,،") for x in rest)
    return onlyar(name),tidycast(cast)
def films(L,ch):
    cand={}
    for c,v in L["videos"].items():
        for x in v: cand.setdefault(x["id"],(x,c,False))
    for p,d in L["playlists"].items():
        if "حصريه" in d["title"]: continue
        if re.search(r"[أا]فلام|movies|مسرحيات|تمثيليات",d["title"],re.I) and ch[d["channel"]]["name"] not in("الصبّاح","العدل جروب","كلاكيت","آرت ميكرز","أروما") and not ch[d["channel"]].get("kids"):
            for x in d["items"]: cand[x["id"]]=(x,d["channel"],bool(re.search(r"[أا]فلام|movies",d["title"],re.I)))
    out={}
    for x,c,listed in cand.values():
        t=clean(x["title"]); m=(x["duration"] or 0)/60; melody=ch[c]["name"]=="ميلودي أفلام"
        play,tv=bool(PLAY.search(t)),bool(TV.search(t)); film=bool(FILM.search(t)) or melody or listed
        if not(play or tv or film) or not arabic(t) or BAD.search(t) or CLICK.search(t) or m<(55 if tv else 66) or m>270: continue
        name,cast=film_name(x["title"]); name=final(name)
        if not name or len(norm(name))<2 or len(name)>60: continue
        kind="مسرحيات" if play else "تمثيليات تلفزيونية" if tv else "أفلام"
        out.setdefault((kind,norm(name)),[]).append({"id":x["id"],"name":name,"cast":cast,"min":round(m),"views":L.get("views",{}).get(x["id"],0),"channel":c,"kind":kind,"raw":x["title"]})
    res=[]
    for v in out.values():
        v.sort(key=lambda f:-f["views"]); keep=[]
        for f in v:
            if all(abs(f["min"]-k["min"])>15 for k in keep): keep.append(f)   # same name, clearly different film
        res+= [[f] for f in keep[:2]]
    return res

# ---------- series ----------
U={"الاولي":1,"اولي":1,"الثانيه":2,"الثالثه":3,"الرابعه":4,"الخامسه":5,"السادسه":6,"السابعه":7,"الثامنه":8,"التاسعه":9,"العاشره":10,"الحاديه":1,"الحادي":1}
T={"عشر":10,"عشره":10,"العشرون":20,"العشرين":20,"والعشرون":20,"والعشرين":20,"الثلاثون":30,"الثلاثين":30,"والثلاثون":30,"والثلاثين":30,"الاربعون":40,"والاربعون":40,"الاربعين":40,"والاربعين":40}
def epnum(t):
    t=clean(t); w=re.sub("[أإآ]","ا",t).replace("ى","ي").replace("ة","ه")
    for r in(r"(?:الحلقه|حلقه)\s*(?:رقم|ال)?\s*[:#\-–(|]*\s*(\d{1,3})",r"\b(?:episode|eps|ep|e)\s*[.:#\-]?\s*(\d{1,3})\b",r"\b(\d{1,3})\s*من\s*\d{1,3}\b",r"\bح\s*(\d{1,3})\b"):
        m=re.search(r,w,re.I)
        if m: return int(m.group(1))
    w=re.sub(r"\bو\s+(?=ال)","و",w)
    m=re.search(r"الحلقه\s+(\S+)(?:\s+(\S+))?",w)
    if m:
        a,b=m.group(1).strip("-|:()"),(m.group(2) or "").strip("-|:()")
        if a in U: return U[a]+(T.get(b,0))
        if a in T: return T[a]
        if a.startswith("الاخير"): return 9999
    if re.search(r"الحلقه ا*لاخير|last episode|final episode",w,re.I): return 9999
    return None
NOSER=re.compile(r"برنامج|unlisted|^مسلسلات|بودكاست|podcast|مانشيت|صالون|توك شو|talk|لقاءات|ضيوف|سباق|فكر ثواني|مطبخ|طبخ|أخبار|نشرة|مجمع|تجميع|ملخ|[أا]فلام|movies|مسرحيات|تمثيليات|فوازير|recap|summary|كورونا|دين وحياة|أدعية|ابتهالات|قرآن|القرآن|ماتشات|مباريات|خطوات|الشيف|فوتوسيشن|حكاية أغنية|هالة شو|السفيرة|معكم|كلام|بلا تصنيف|سيدتي|طارق شو|يا هلا|إم بي سي|عرب وود",re.I)
def orient(items):
    """-> [(season, episode, item)], numbered?"""
    nums=[epnum(x["title"]) for x in items]; ok=[n for n in nums if n is not None]
    if len(ok)>=max(4,.6*len(items)):
        if len(set(ok))>=.75*len(ok):
            top=max([n for n in ok if n!=9999] or [0]); by={}
            for x,n in zip(items,nums):
                if n is None: continue
                n=top+1 if n==9999 else n
                if n not in by or (x["duration"] or 0)>1.15*(by[n]["duration"] or 0): by[n]=x
            if top+1 in by and by.get(top) and by[top]["id"]==by[top+1]["id"]: by.pop(top+1)
            return [(1,n,x) for n,x in sorted(by.items())],True
        # several seasons in one playlist: a new one starts when the count goes back to 1
        seq=[(n,x) for n,x in zip(nums,items) if n is not None]
        ups=sum(b[0]>a[0] for a,b in zip(seq,seq[1:])); 
        if ups<len(seq)/2: seq.reverse()
        out=[]; sn=1; last=0; used=set()
        for n,x in seq:
            n=last+1 if n==9999 else n
            if n<=2 and last>=5 and n<last: sn+=1; used=set()
            last=n
            if n in used: continue
            used.add(n); out.append((sn,n,x))
        per=Counter(e[0] for e in out)
        if 2<=sn<=6 and len(out)>=.85*len(seq) and min(per.values())>=10 and len(out)>=40: return sorted(out,key=lambda e:e[:2]),True
    return [(1,i,x) for i,x in enumerate(items,1)],False
def ser_name(t):
    t=clean(t); cast=""
    m=re.search(r"بطول[ةه]\s*:?\s*(.+)$",t)
    if m: cast=m.group(1); t=t[:m.start()]
    q=quoted(t,cast)
    if q and '"' not in clean(t): t,cast=q
    parts=[p for p in SEP.split(t) if p and p.strip()]
    def strip(p): return scrub(re.sub(r"(ال)?مسلسل( ال[أا]طفال| الكرتون| كرتون)?|كرتون|رمضان\s*20\d\d|رمضان\s*(?=$)(?<=\d )","",p))
    names=[(strip(p),p) for p in parts]; names=[n for n in names if n[0]]
    ar=[n for n in names if arabic(n[0])]
    if not names: return None,None
    pick=ar or names
    i=next((k for k,(a,b) in enumerate(pick) if re.search("مسلسل",b) and len(norm(a))>=2),0); name=pick[i][0]
    extra=[a for k,(a,b) in enumerate(pick) if k!=i]
    for a in extra[:]:
        if re.search(r"^(الجزء|الموسم|ج ?\d|S ?\d|season)",a,re.I): name+=" - "+a; extra.remove(a)
    if not cast: cast=" ، ".join(a for a in extra if len(a)>4 and not re.search(r"النهار|سي بي سي|قناة|رمضان|الأصلية",a))
    return re.sub(r"\b(?:ج|الموسم|S) ?(\d{1,2})\b",r"الجزء \1",onlyar(name)).strip(" -–:|"),tidycast(cast)
def series(L,ch):
    out={}
    for p,d in L["playlists"].items():
        c=ch[d["channel"]]; kids=bool(c.get("kids"))
        if not(c.get("series") or kids) or NOSER.search(d["title"]): continue
        it=[x for x in d["items"] if x["duration"] and x["availability"] in(None,"public","unlisted")]
        seen=set(); it=[x for x in it if not(x["id"] in seen or seen.add(x["id"]))]
        if len(it)<4: continue
        med=st.median(x["duration"] for x in it); it=[x for x in it if x["duration"]>=.4*med and not re.search(r"شارة|تتر |اغني[ةه]|أغني[ةه]|قريبا|[إا]علان|برومو|كواليس",clean(x["title"]))]
        if len(it)<4: continue
        med=st.median(x["duration"] for x in it)/60
        eps,numbered=orient(it); joined=" ".join(x["title"] for x in it[:6])
        if kids:
            if med<5 or med>45 or not numbered and c["name"] not in("بلوي","كارتون مدينة الإنتاج"): continue
            if c["name"]=="أهلاً سمسم" and not re.search("الموسم|حلقات",d["title"]): continue
        else:
            if med<15 or med>75 or len(eps)<5: continue
            drama=re.search(r"مسلسل|series|دراما",d["title"]+" "+joined,re.I) or (c["name"].startswith("ماسبيرو") and re.search(r"\d+ من \d+",joined.translate(DIG)))
            if not drama: continue
            if not numbered and (not re.search("مسلسل|series",d["title"],re.I) or not c["name"].startswith("ماسبيرو")): continue
        if numbered and not kids and eps[-1][0]==1 and len(eps)<.6*min(eps[-1][1],60): continue
        name,cast=ser_name(d["title"]); name=final(name)
        if not name or len(norm(name))<2 or len(name)>70: continue
        y=Counter(int(a) for a in re.findall(r"رمضان\s*(20[012]\d)",(d["title"]+" "+joined).translate(DIG)))
        rec={"pl":p,"name":name,"cast":cast,"eps":eps,"numbered":numbered,"channel":d["channel"],"kids":kids,"min":round(med),"ramadan":y.most_common(1)[0][0] if y else None,"views":st.median([L.get("views",{}).get(x["id"],0) for _,_,x in eps]),"raw":d["title"]}
        out.setdefault((kids,norm(name)),[]).append(rec)
    res=[]
    for v in out.values():
        v.sort(key=lambda r:(-r["numbered"],-len(r["eps"]),-r["views"])); best=v[0]
        best["ramadan"]=best["ramadan"] or next((r["ramadan"] for r in v if r["ramadan"]),None); res.append([best]+v[1:])
    return res

# ---------- checks ----------
def oembed(v):
    """(ok, owner): the video is public and may be played inside other apps."""
    u="https://www.youtube.com/oembed?format=json&url="+quote("https://www.youtube.com/watch?v="+v,safe="")
    for a in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=20) as r: return True,json.load(r).get("author_url")
        except urllib.error.HTTPError as e:
            if e.code in(400,401,403,404): return False,None
        except Exception: pass
        time.sleep(1+2*a)
    return None,None
def hq(v):
    try: urllib.request.urlopen(urllib.request.Request(f"https://i.ytimg.com/vi/{v}/hq720.jpg",method="HEAD"),timeout=15); return True
    except Exception: return False
# ---------- output ----------
def sid(kind,key): return f"aflam_{kind}_"+hashlib.sha1(key.encode()).hexdigest()[:10]
def write(path,obj):
    f=os.path.join(D,path); os.makedirs(os.path.dirname(f),exist_ok=True)
    with open(f,"w",encoding="utf-8") as h: json.dump(obj,h,ensure_ascii=False,separators=(",",":"))
def img(v,big): return f"https://i.ytimg.com/vi/{v}/{'hq720' if big else 'mqdefault'}.jpg"
def stream(v,src,mins):
    # The YouTube app comes first: it has the quality menu and YouTube's own "Super resolution".
    return {"streams":[{"name":"YouTube","description":f"افتح في تطبيق يوتيوب\n{src}\n{mins} دقيقة","externalUrl":"https://www.youtube.com/watch?v="+v},
                       {"name":"Stremio","description":"شغّل هنا داخل ستريميو","ytId":v}]}
def eps(n): return f"{n} حلقات" if 3<=n<=10 else f"{n} حلقة"
def views(n):
    """4213000 -> 4.2 مليون"""
    if n>=1e6: return f"{n/1e6:.1f}".rstrip("0").rstrip(".")+" مليون"
    if n>=1e3: return f"{n/1e3:.0f} ألف"
    return str(int(n))
def letter(n): c=norm(n)[:1]; return c if re.match(rf"[{AR}]",c or "") else "#"
PAGE=100
def catalog(t,cid,items,genres):
    def pages(base,rows):
        for i in range(0,max(len(rows),1),PAGE):
            part={"metas":[{k:m[k] for k in("id","type","name","poster","posterShape","description","genres")} for m in rows[i:i+PAGE]]}
            extra="&".join(x for x in(base,f"skip={i}" if i else "") if x); write(f"catalog/{t}/{cid}"+(f"/{extra}.json" if extra else ".json"),part)
        end=(len(rows)+PAGE-1)//PAGE*PAGE or PAGE; write(f"catalog/{t}/{cid}/"+"&".join(x for x in(base,f"skip={end}") if x)+".json",{"metas":[]})
    pages("",items)
    for g in genres: pages("genre="+g,items if g==TOP else [m for m in items if g in m["_g"]])
def site():
    """The two pages and the small addon whose only job is to open the updater page."""
    for x in("configure","updater"): shutil.rmtree(os.path.join(D,x),ignore_errors=True); shutil.copytree(os.path.join(HERE,"site-src",x),os.path.join(D,x))
    for x in("logo.png","index.html"): shutil.copy(os.path.join(HERE,"site-src",x),D)
    write("updater/manifest.json",{"id":"io.github.adham3322.updater","version":"1.0.0","name":"Addon Updater","description":"Press the gear or Configure button to check all your addons and update them.",
        "logo":BASE+"updater/logo.png","types":["other"],"resources":[],"catalogs":[],"behaviorHints":{"configurable":True}})
    open(os.path.join(D,".nojekyll"),"w").close()
def main():
    L=json.load(open(os.path.join(C,"listing.json"))); ch={c["id"]:c for c in json.load(open(os.path.join(HERE,"channels.json")))}
    if len(L.get("views",{}))<10000: sys.exit("The view counts did not load, so nothing was changed.")
    F=[f[0] for f in films(L,ch)]; S=[s[0] for s in series(L,ch)]
    kidnames={norm(s["name"]) for s in S if s["kids"]}; S=[s for s in S if s["kids"] or norm(s["name"]) not in kidnames]
    best={}
    for s in sorted(S,key=lambda s:-len(s["eps"])): best.setdefault(norm(s["name"]),s)
    S=list(best.values())
    need={f["id"] for f in F}
    for s in S: e=s["eps"]; need|={e[0][2]["id"],e[len(e)//2][2]["id"],e[-1][2]["id"]}
    need=sorted(need); print("checking",len(need),flush=True)
    with ThreadPoolExecutor(12) as ex: ok=dict(zip(need,ex.map(oembed,need)))
    unsure=sum(v[0] is None for v in ok.values()); print("blocked",sum(v[0] is False for v in ok.values()),"unsure",unsure,flush=True)
    own=defaultdict(Counter)
    for f in F: own[f["channel"]][ok[f["id"]][1]]+=1
    for s in S: own[s["channel"]][ok[s["eps"][0][2]["id"]][1]]+=1
    known=set(filter(None,(next((a for a,_ in c.most_common() if a),None) for c in own.values()))); print("owners",len(known),flush=True)
    good=lambda v: ok[v][0] is not False and (ok[v][1] is None or ok[v][1] in known)
    drop=[f["name"] for f in F if not good(f["id"])]; F=[f for f in F if good(f["id"])]; print("films dropped",len(drop),drop[:20],flush=True)
    keep=[]
    for s in S:
        e=s["eps"]; t=[e[0][2]["id"],e[len(e)//2][2]["id"],e[-1][2]["id"]]
        if sum(good(v) for v in t)>=2: 
            s["eps"]=[x for x in e if x[2]["id"] not in t or good(x[2]["id"])]; keep.append(s)
    print("series dropped",len(S)-len(keep),[s["name"] for s in S if s not in keep][:20],flush=True); S=keep
    prev=os.path.join(D,"stats.json")
    if os.path.exists(prev) and "--force" not in sys.argv:
        o=json.load(open(prev))
        if len(F)<.7*o["films"] or len(S)<.7*(o["series"]+o["kids"]): sys.exit("Far fewer titles than last time, so nothing was changed.")
    with ThreadPoolExecutor(16) as ex: big=dict(zip([f["id"] for f in F]+[s["eps"][0][2]["id"] for s in S],ex.map(hq,[f["id"] for f in F]+[s["eps"][0][2]["id"] for s in S])))
    for x in("catalog","meta","stream","configure"): shutil.rmtree(os.path.join(D,x),ignore_errors=True)
    os.makedirs(D,exist_ok=True); M={"films":[],"plays":[]}; PD=os.path.join(D,"posters"); used=set(); seen=set(); index=[]
    for f in sorted(F,key=lambda f:-f["views"]):
        key=f["kind"]+norm(f["name"]); i=sid("f",key)
        if i in seen: i=sid("f",key+"2")
        if i in seen: continue
        seen.add(i); src=ch[f["channel"]]["name"]; plays=f["kind"]!="أفلام"
        label="مسرحية" if f["kind"]=="مسرحيات" else "تمثيلية تلفزيونية" if plays else "فيلم"; art=posters.make(PD,i,f["name"],label,f["cast"],src); used.add(art)
        m={"id":i,"type":"movie","name":f["name"],"poster":BASE+"posters/"+art,"posterShape":"poster","background":img(f["id"],big[f["id"]]),
           "description":(f"بطولة: {f['cast']}\n" if f["cast"] else "")+f"{views(f['views'])} مشاهدة\nالمصدر: قناة {src} الرسمية على يوتيوب","runtime":f"{f['min']} min","genres":[f["kind"] if plays else src]}
        m["_g"]=[f["kind"],src] if plays else [src,letter(f["name"])]
        M["plays" if plays else "films"].append(m); write(f"stream/movie/{i}.json",stream(f["id"],src,f["min"])); index.append([i,"m",f["name"],f["cast"],f["views"]])
    R={"series":[],"ramadan":[],"kids":[]}
    for s in sorted(S,key=lambda s:-s["views"]):
        i=sid("k" if s["kids"] else "s",norm(s["name"])); src=ch[s["channel"]]["name"]; first=s["eps"][0][2]["id"]; vids=[]
        for sn,n,x in s["eps"]:
            v=f"{i}_{sn}_{n}"; vids.append({"id":v,"title":f"الحلقة {n}","season":sn,"episode":n,"thumbnail":img(x["id"],False)}); write(f"stream/series/{v}.json",stream(x["id"],src,round((x["duration"] or 0)/60)))
        art=posters.make(PD,i,s["name"],("أطفال، " if s["kids"] else "مسلسل، ")+eps(len(vids)),s["cast"],src,s["kids"]); used.add(art)
        m={"id":i,"type":"series","name":s["name"],"poster":BASE+"posters/"+art,"posterShape":"poster","background":img(first,big[first]),
           "description":(f"بطولة: {s['cast']}\n" if s["cast"] else "")+f"{eps(len(vids))}، نحو {views(s['views'])} مشاهدة للحلقة\nالمصدر: قناة {src} الرسمية على يوتيوب","runtime":f"{s['min']} min","genres":[src]+([f"رمضان {s['ramadan']}"] if s["ramadan"] else []),"videos":vids}
        m["_g"]=[src,letter(s["name"]),str(s["ramadan"] or "")]
        R["kids" if s["kids"] else "series"].append(m)
        if s["ramadan"] and not s["kids"]: R["ramadan"].append(m)
        index.append([i,"s",s["name"],s["cast"],int(s["views"])])
    for m in M["films"]+M["plays"]+R["series"]+R["kids"]: write(f"meta/{m['type']}/{m['id']}.json",{"meta":{k:v for k,v in m.items() if k!="_g"}})
    for x in os.listdir(PD):
        if x not in used: os.remove(os.path.join(PD,x))
    def opts(items,k,mn=2): return [g for g,n in Counter(m["_g"][k] for m in items if m["_g"][k]).most_common() if n>=mn]
    let=lambda items: sorted(opts(items,1,1))
    cats=[("movie","aflam-films","أفلام عربية",M["films"],opts(M["films"],0)+let(M["films"])),("series","aflam-series","مسلسلات عربية",R["series"],opts(R["series"],0)+let(R["series"])),
          ("series","aflam-ramadan","مسلسلات رمضان",R["ramadan"],sorted(opts(R["ramadan"],2,1),reverse=True)),("series","aflam-kids","أطفال",R["kids"],opts(R["kids"],0)),
          ("movie","aflam-plays","مسرحيات وتمثيليات",M["plays"],opts(M["plays"],0))]
    cats=[(t,c,n,it,[TOP]+g) for t,c,n,it,g in cats]
    for t,c,n,it,g in cats: catalog(t,c,it,g); print(n,len(it),len(g),flush=True)
    man={"id":"io.github.adham3322.aflam","version":VERSION,"name":"أفلام ومسلسلات عربية","description":"أفلام ومسلسلات ومسرحيات كاملة من القنوات الرسمية للمنتجين والمحطات على يوتيوب. اضغط على زر الإعدادات للبحث في القائمة.",
         "logo":BASE+"logo.png","types":["movie","series"],"idPrefixes":["aflam_"],"resources":["catalog","meta","stream"],"behaviorHints":{"configurable":True},
         "catalogs":[{"type":t,"id":c,"name":n,"extra":[{"name":"genre","options":g},{"name":"skip"}]} for t,c,n,it,g in cats]}
    write("manifest.json",man); size=len(json.dumps(man,ensure_ascii=False).encode()); print("manifest bytes",size); assert size<8192
    write("index.json",index); write("stats.json",{"films":len(M["films"]),"plays":len(M["plays"]),"series":len(R["series"]),"kids":len(R["kids"]),"episodes":sum(len(s["eps"]) for s in S),"updated":datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    site();
    print(open(prev).read())
if __name__=="__main__": main()
