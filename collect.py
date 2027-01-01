"""Step 1: read the official channels in channels.json through the YouTube Data API into cache/listing.json.

Needs an API key in the environment variable YOUTUBE_API_KEY. Uses about 6,300 of the 10,000 free units a day, so run it once a day at most.
"""
import glob, json, os, re, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from build import NOSER, FILMLIST
HERE=os.path.dirname(os.path.abspath(__file__)); C=os.path.join(HERE,"cache")
API=os.environ.get("YOUTUBE_API_BASE","https://www.googleapis.com/youtube/v3/")   # changed only by the tests
LIMIT=9000   # stop before the free 10,000 units a day run out
UPLOADS=50   # pages of 50 newest uploads to read per film channel
SEARCHES=["فيلم كامل","الفيلم العربي","الفيلم الكوميدي","الفيلم النادر","فيلم بطولة","حصريا فيلم","مسرحية كاملة","تمثيلية"]
SKIP=re.compile(r"مقاطع|مقطع|مقتطف|شورتس|short|ملخص|برومو|promo|[أا]غ[اـ]?ن[يى]|كواليس|scene|مشاهد|تريلر|trailer|teaser|إعلان|اعلان|clip|best of|[أا]فضل|[أا]جمل|[أا]قوى|[أا]حلى|تتر|موسيق|لقاء|behind|music|song|بث مباشر|live|لايف|ريلز|reels|نكت|ضحك",re.I)
used=0; lock=threading.Lock(); dead=None
class NoSearch(Exception): pass
def stop(msg):
    """End the run, and make the other threads end too instead of sending more requests."""
    global dead
    dead=dead or msg; sys.exit(dead)
def call(what,**q):
    """One API request. None means that the channel or playlist is gone or private."""
    global used
    if dead: sys.exit(dead)
    with lock:
        used+=what!="search"
        if used>LIMIT: stop(f"Stopped at {LIMIT} requests to stay inside the free allowance. Nothing was changed.")
    r=urllib.request.Request(API+what+"?"+urlencode(q),headers={"X-goog-api-key":os.environ["YOUTUBE_API_KEY"].strip(),"User-Agent":"stremio-aflam"})
    for a in range(5):
        try:
            with urllib.request.urlopen(r,timeout=40) as h: return json.load(h)
        except urllib.error.HTTPError as e:
            try: err=json.loads(e.read())["error"]; why=err["errors"][0].get("reason",""); msg=err.get("message","")
            except Exception: why=msg=""
            if e.code==404 or why in("playlistNotFound","channelNotFound","playlistItemsNotAccessible","channelClosed","channelSuspended"): return None
            if what=="search" and why in("quotaExceeded","dailyLimitExceeded","rateLimitExceeded"): raise NoSearch
            if why in("quotaExceeded","dailyLimitExceeded"): stop("The free daily allowance is used up. Nothing was changed.")
            if e.code in(400,401,403) and why not in("rateLimitExceeded","userRateLimitExceeded"): stop(f"YouTube refused the request ({e.code} {why}): {msg[:200]}")
        except (OSError,ValueError): pass
        time.sleep(2**a)
    stop(f"YouTube did not answer a {what} request. Nothing was changed.")
def pages(what,most,**q):
    out=[]; q["maxResults"]=50
    for _ in range(most):
        d=call(what,**q)
        if not d: break
        out+=d.get("items",[]); t=d.get("nextPageToken")
        if not t: break
        q["pageToken"]=t
    return out
def secs(s):
    m=re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?",s or ""); a=[int(x or 0) for x in m.groups()] if m else [0]*4
    return a[0]*86400+a[1]*3600+a[2]*60+a[3]
def playlist(p,most): return [x["contentDetails"]["videoId"] for x in pages("playlistItems",most,part="contentDetails",playlistId=p)]
def search(c):
    got=[]
    for q in SEARCHES: got+=[x["id"]["videoId"] for x in (call("search",part="id",channelId=c,q=q,type="video",videoDuration="long",maxResults=50) or {}).get("items",[]) if x["id"].get("videoId")]
    return got
def video(ids):
    """Everything that build.py needs to know about up to 50 videos."""
    out={}
    for x in (call("videos",part="snippet,contentDetails,statistics,status",id=",".join(ids),maxResults=50) or {}).get("items",[]):
        r=x["contentDetails"].get("regionRestriction") or {}; s=x.get("status",{})
        egypt="EG" not in r.get("blocked",[]) and ("allowed" not in r or "EG" in r["allowed"])
        out[x["id"]]={"id":x["id"],"title":x["snippet"]["title"],"duration":secs(x["contentDetails"].get("duration")),"views":int(x.get("statistics",{}).get("viewCount",0)),
            "channel":x["snippet"]["channelId"],"ok":bool(s.get("embeddable") and s.get("privacyStatus")=="public" and egypt),"wide":"maxres" in x["snippet"].get("thumbnails",{})}
    return out
def wanted(c,t,n):
    if c.get("strict") and "مسلسل" not in t: return False
    if SKIP.search(t) and not re.search("الحلقات الكاملة|حلقات كاملة",t): return False
    return bool(FILMLIST.search(t)) and not c.get("kids") or bool(c.get("series") or c.get("kids")) and n>=4 and not NOSER.search(t)
def main():
    if not os.environ.get("YOUTUBE_API_KEY","").strip(): sys.exit("There is no YOUTUBE_API_KEY. The README says how to add one.")
    os.makedirs(C,exist_ok=True); ch=json.load(open(os.path.join(HERE,"channels.json"))); ids={}; lists={}
    with ThreadPoolExecutor(8) as ex:
        home={}
        for d in [call("channels",part="contentDetails",id=",".join(c["id"] for c in ch[i:i+50]),maxResults=50) for i in range(0,len(ch),50)]:
            for x in (d or {}).get("items",[]): home[x["id"]]=x["contentDetails"]["relatedPlaylists"]["uploads"]
        print("channels",len(home),"of",len(ch),flush=True)
        for c,r in zip(ch,ex.map(lambda c: pages("playlists",60,part="snippet,contentDetails",channelId=c["id"]),ch)):
            for x in r:
                if wanted(c,x["snippet"]["title"],x["contentDetails"]["itemCount"]): lists[x["id"]]={"channel":c["id"],"title":x["snippet"]["title"]}
        print("playlists to read",len(lists),flush=True)
        for p,r in zip(lists,ex.map(lambda p: playlist(p,8),lists)): lists[p]["ids"]=r
        film=[c["id"] for c in ch if c.get("films") and c["id"] in home]
        for c,r in zip(film,ex.map(lambda c: playlist(home[c],UPLOADS),film)): ids[c]=r
        try:
            for c in film: ids[c]+=search(c)
        except NoSearch: print("the daily search allowance is used up; going on without it",flush=True)
        # films already in the addon are looked up again, so an older one is not lost when a search leaves it out
        known=[s["ytId"] for f in glob.glob(os.path.join(HERE,"docs/stream/movie/*.json")) for s in json.load(open(f))["streams"] if "ytId" in s]
        every=sorted({v for r in ids.values() for v in r}|{v for d in lists.values() for v in d["ids"]}|set(known)); info={}
        print("videos to look up",len(every),flush=True)
        for d in ex.map(video,[every[i:i+50] for i in range(0,len(every),50)]): info.update(d)
    for v in known:
        if v in info and info[v]["channel"] in ids: ids[info[v]["channel"]].append(v)
    pick=lambda r: [info[v] for v in dict.fromkeys(r) if v in info]
    out={"videos":{c:pick(r) for c,r in ids.items()},"playlists":{p:{"channel":d["channel"],"title":d["title"],"items":pick(d["ids"])} for p,d in lists.items()},"count":len(info)}
    json.dump(out,open(os.path.join(C,"listing.json"),"w"),ensure_ascii=False); print("DONE",len(info),"videos,",used,"units used",flush=True)
if __name__=="__main__": main()
