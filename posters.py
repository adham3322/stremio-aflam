"""Typographic posters: the Stremio phone app shows no titles, so the name has to be in the picture."""
import hashlib, math, os, re
from PIL import Image, ImageDraw, ImageFont, features
HERE=os.path.dirname(os.path.abspath(__file__)); W,H=360,540; PAD=26
assert features.check("raqm"), "Pillow needs Raqm and FriBiDi to join Arabic letters"
def font(n,s,_c={}):
    k=(n,s)
    if k not in _c: _c[k]=ImageFont.truetype(os.path.join(HERE,"fonts",n),s)
    return _c[k]
BIG,SMALL="Lalezar-Regular.ttf","Tajawal-Bold.ttf"
# field, shape, name, small text: two-ink sets, like cheaply printed cinema bills
INKS=[("#a81c2c","#8d1522","#ffe9b8","#ffffff"),("#0f4c5c","#0b3c49","#ffd166","#ffffff"),("#1f2a5a","#172046","#ff9f6b","#ffffff"),("#2f5d3a","#254b2e","#fbe3a1","#ffffff"),
      ("#f2b632","#e5a51b","#5a1020","#3a0a14"),("#6a2c5e","#57224d","#ffd1c2","#ffffff"),("#dfe7ea","#cbd7dc","#a81c2c","#1b2a3a"),("#b5502a","#9a4120","#fff1d6","#ffffff")]
KIDS=[("#1c9fd6","#1589bb","#ffffff","#06324a"),("#ffcf33","#f7bd0a","#c2185b","#4a2a00"),("#35b36b","#289a59","#fffbe0","#08331a"),("#f0654a","#db4f34","#ffffff","#4a1206"),("#7b5cd6","#694abf","#ffe66d","#ffffff")]
def star(d,cx,cy,r,fill,turn=0):
    """Eight-pointed star: two squares, one turned."""
    for k in(0,45):
        d.polygon([(cx+r*math.cos(math.radians(a+k+turn)),cy+r*math.sin(math.radians(a+k+turn))) for a in range(0,360,90)],fill=fill)
def width(f,t): return f.getlength(t,direction="rtl",language="ar")
def wrap(f,t,w):
    out=[]; line=""
    for x in t.split():
        n=(line+" "+x).strip()
        if line and width(f,n)>w: out.append(line); line=x
        else: line=n
    return out+[line] if line else out
def fit(t,w,h,sizes):
    for s in sizes:
        f=font(BIG,s); L=wrap(f,t,w)
        if all(width(f,x)<=w for x in L) and len(L)*s*1.08<=h: return f,s,L
    return f,s,L
def draw(name,kind,cast,channel,kids=False):
    h=int(hashlib.sha1(name.encode()).hexdigest(),16); bg,sh,nm,tx=(KIDS if kids else INKS)[h%len(KIDS if kids else INKS)]
    im=Image.new("RGB",(W*2,H*2),bg); d=ImageDraw.Draw(im); v=(h>>16)%3
    if v==0: star(d,W*2,H*2*.2,430,sh,11)
    elif v==1: star(d,0,H*2*.84,470,sh,7)
    else:
        for i in range(3): star(d,W*2*(.1+.4*i),H*2*.04,150,sh); star(d,W*2*(.1+.4*i),H*2*.98,150,sh)
    im=im.resize((W,H),Image.LANCZOS); d=ImageDraw.Draw(im)
    def line(y,t,f,c): d.text((W-PAD,y),t,font=f,fill=c,anchor="ra",direction="rtl",language="ar")
    f=font(SMALL,24); line(PAD+2,kind,f,tx)
    people=[x.strip() for x in re.split(r"\s*[،,–]\s*|\s+-\s+|\s+و(?=\s)|\s+و(?=[اأإآبتثجحخدذرزسشصضطظعغفقكلمنهوي]\w{2,}\s)",cast or "") if 4<len(x.strip())<28][:3]
    bottom=H-PAD; f=font(SMALL,20); bottom-=24; line(bottom,channel,f,tx); cf=font(SMALL,24); rows=[]
    for p in people:
        if width(cf,p)<=W-2*PAD: rows.append(p)
    bottom-=14
    for p in reversed(rows): bottom-=31; line(bottom,p,cf,tx)
    top=PAD+44; f,s,L=fit(name,W-2*PAD,bottom-top-22,[108,98,88,80,72,64,57,51,46,41,36,32]); y=top
    for x in L: line(y,x,f,nm); y+=int(s*1.08)
    return im
def make(folder,mid,name,kind,cast,channel,kids=False):
    """-> file name; drawn only when the text is new."""
    os.makedirs(folder,exist_ok=True); n=f"{mid}-{hashlib.sha1('|'.join(['1',name,kind,cast or '',channel]).encode()).hexdigest()[:8]}.png"; p=os.path.join(folder,n)
    if not os.path.exists(p): draw(name,kind,cast,channel,kids).quantize(64,dither=Image.Dither.NONE).save(p,optimize=True)
    return n
