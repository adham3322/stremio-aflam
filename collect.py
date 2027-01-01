"""Step 1: read public listings of the official channels in channels.json into cache/ (titles, ids, lengths only)."""
import json, os, re, sys, time
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import quote
import yt_dlp
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,"cache"); os.makedirs(C,exist_ok=True)
OPT={"quiet":True,"no_warnings":True,"extract_flat":"in_playlist","skip_download":True,"ignoreerrors":False,
     "extractor_args":{"youtube":{"lang":["ar"]},"youtubetab":{"skip":["authcheck"]}},"socket_timeout":30}
def listing(url,n=None,lang="ar"):
    o=dict(OPT); o["extractor_args"]={**OPT["extractor_args"],"youtube":{"lang":[lang]}}
    if n: o["playlistend"]=n
    for a in range(3):
        try:
            with yt_dlp.YoutubeDL(o) as y: d=y.extract_info(url,download=False)
            return [{k:e.get(k) for k in("id","title","duration","view_count","availability","live_status")} for e in (d.get("entries") or []) if e], d.get("title")
        except Exception as x:
            err=str(x)
            if "does not have a" in err or "does not exist" in err: return [],None
            time.sleep(2*(a+1))
    print("FAIL",url,err[:120],flush=True); return None,None
SKIP=re.compile(r"مقاطع|مقطع|مقتطف|شورتس|short|ملخص|برومو|promo|[أا]غ[اـ]?ن[يى]|كواليس|scene|مشاهد|تريلر|trailer|teaser|إعلان|اعلان|clip|best of|[أا]فضل|[أا]جمل|[أا]قوى|[أا]حلى|تتر|موسيق|لقاء|behind|music|song|بث مباشر|live|لايف|ريلز|reels|نكت|ضحك",re.I)
SER=re.compile(r"مسلسل|حلقات|كامل|series|episode|الجزء|الموسم|season",re.I)
FILMQ=["فيلم كامل","الفيلم الكامل","الفيلم العربي","الفيلم النادر","الفيلم الكوميدي","حصريا فيلم","فيلم بطولة","Movie فيلم","مسرحية كاملة"]
def videos(c):
    u=f"https://www.youtube.com/channel/{c['id']}"; got={}
    for r in [listing(u+"/videos",2500)[0]]+[listing(u+"/search?query="+quote(q),300)[0] for q in FILMQ]:
        for e in r or []: got.setdefault(e["id"],e)
    return c["id"],list(got.values())
def lists(c): return c["id"],listing(f"https://www.youtube.com/channel/{c['id']}/playlists")[0]
def one(j): return j,listing(f"https://www.youtube.com/playlist?list={j[1]}",400)[0]
def counts(u):
    """Views, read from the English page: on the Arabic one "829 ألف" comes back as 829."""
    return {e["id"]:e["view_count"] for e in listing(*u,lang="en")[0] or [] if e["view_count"] is not None}
def add_views(out,ch):
    """View counts for everything that build.py may use."""
    import build
    by={c["id"]:c for c in ch}; urls=[]
    for c in ch:
        if c.get("films"):
            u=f"https://www.youtube.com/channel/{c['id']}"; urls+=[(u+"/videos",2500)]+[(u+"/search?query="+quote(q),300) for q in FILMQ]
    pl={s["pl"] for g in build.series(out,by) for s in g}|{p for p,d in out["playlists"].items() if re.search(r"[أا]فلام|movies|مسرحيات|تمثيليات",d["title"],re.I)}
    urls+=[(f"https://www.youtube.com/playlist?list={p}",400) for p in sorted(pl)]; print("reading views from",len(urls),"lists",flush=True); v={}
    with ProcessPoolExecutor(int(os.environ.get("JOBS","8"))) as ex:
        for d in ex.map(counts,urls,chunksize=4):
            for k,n in d.items(): v[k]=max(n,v.get(k,0))
    out["views"]=v; print("views for",len(v),flush=True)
def main():
    ch=json.load(open(os.path.join(HERE,"channels.json"))); out={"videos":{},"playlists":{}}
    with ProcessPoolExecutor(int(os.environ.get("JOBS","8"))) as ex:
        pl=dict(ex.map(lists,ch)); print("channels",len(pl),flush=True)
        vf=ex.map(videos,[c for c in ch if c.get("films")])
        for i,r in vf: out["videos"][i]=r; print("videos",i,len(r),sum((x["duration"] or 0)>=3300 for x in r),flush=True)
        jobs=[]
        for c in ch:
            for e in pl.get(c["id"]) or []:
                t=e["title"] or ""
                if SKIP.search(t) and not re.search("الحلقات الكاملة|حلقات كاملة",t): continue
                if c.get("strict") and "مسلسل" not in t: continue
                if not (c.get("series") or c.get("kids") or (c.get("films") and re.search("[أا]فلام|فيلم",t))): continue
                jobs.append((c["id"],e["id"],t))
        print("playlists to read",len(jobs),flush=True)
        for n,(j,r) in enumerate(ex.map(one,jobs,chunksize=4),1):
            if r: out["playlists"][j[1]]={"channel":j[0],"title":j[2],"items":r}
            if n%200==0: print(n,flush=True)
    add_views(out,ch)
    json.dump(out,open(os.path.join(C,"listing.json"),"w"),ensure_ascii=False); print("DONE",len(out["playlists"]),flush=True)
if __name__=="__main__": main()
