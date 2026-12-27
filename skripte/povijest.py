#!/usr/bin/env python3
"""Povijest cijena: dodaje nove dane u stanje i iz njega piše datoteke za aplikaciju.
Upotreba:
  python3 povijest.py docs/data mapa_s_arhivama            dnevno (GitHub Actions): zadnje objavljeno stanje + dani koji nedostaju
  python3 povijest.py docs/data --iz mapa_dani [baza.json.gz]   početno punjenje iz datoteka koje je napravio dan.py
Stanje: za svaki barkod i lanac [zadnji viđen dan, dan, cijena, redovna, dan, cijena, redovna, ...], zapis samo kad se cijena promijeni.
Cijene su u centima, dani se broje od 15. 5. 2025. Cijena 0 znači da proizvoda tada nije bilo."""
import sys, os, re, json, gzip, glob, math, shutil, subprocess, datetime, statistics as stat
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from obrada import LANCI, RX, KAT_I, V, asc, kolicina
import dan as dnevno

NULTI = datetime.date(2025,5,15); OVDJE = os.path.dirname(os.path.abspath(__file__))
BAZA = os.path.join(OVDJE,"..","povijest","baza.json.gz")
ZIVO = "https://markofrankovic-afk.github.io/cijene-pgz/data/povijest/stanje.json.gz"
KOMADA = 64; PAUZA = 45
broj = lambda d: (datetime.date.fromisoformat(d)-NULTI).days
datum = lambda i: (NULTI+datetime.timedelta(i)).isoformat()
J = lambda x: json.dumps(x,ensure_ascii=False,separators=(",",":"))

def dodaj(s, k, d, c, r):
    """upiši cijenu za dan d u niz s[k]; isti dan smije doći dvaput"""
    n = s.get(k)
    if n is None: s[k] = [d,d,c,r]; return
    while len(n) > 4 and n[-3] >= d: del n[-3:]
    if n[-3] >= d: s[k] = [d,d,c,r]; return
    if d-n[0] > PAUZA: n += [n[0]+1,0,0]
    if (n[-2],n[-1]) != (c,r): n += [d,c,r]
    n[0] = d

def ucitaj_dan(st, o):
    d = broj(o["d"]); st["dani"] = sorted(set(st["dani"])|{d})
    for e,ch in o["p"].items():
        if len(ch) < 3 and e not in st["p"]: continue
        if len(ch) >= 3:       # očite greške u cjeniku ne ulaze u povijest
            m = stat.median([x[0] for x in ch.values()]); ch = {c:x for c,x in ch.items() if m/3.5 <= x[0] <= m*2.6}
        s = st["p"].setdefault(e,{})
        for c,(x,r) in ch.items(): dodaj(s, str(c), d, x, r if r > x else 0)
    for v,ch in o["v"].items():
        s = st["v"].setdefault(v,{})
        for c,l in ch.items():
            sr = st["sr"].get(v)
            l = [x for x in l if not sr or sr/2.6 <= x <= sr*3]
            if l: dodaj(s, str(c), d, l[0], 0)

def sredine(dani):
    """tipična najniža cijena vrste kroz cijelo razdoblje, za prepoznavanje krivo upisanih cijena"""
    s = defaultdict(list)
    for o in dani:
        for v,ch in o["v"].items(): s[v].append(stat.median([stat.median(l) for l in ch.values()]))
    return {v: round(stat.median(l),1) for v,l in s.items()}

def na_dan(n, d):
    """(cijena, redovna) na dan d ili None"""
    if d > n[0]+7 or d < n[1]: return None
    r = None
    for i in range(1,len(n),3):
        if n[i] > d: break
        r = (n[i+1], n[i+2] or n[i+1])
    return r if r and r[0] else None

petak = lambda d: d-(d-1)%7
def redovna(n, d):
    """najviša od pet cijena petkom do dana d (akcije lanci ne označe uvijek); None ako ga tada nije bilo.
    Uvijek petkom, jer je starija povijest zapisana samo petkom pa bi inače vikend-akcije kvarile usporedbu."""
    if na_dan(n,d) is None: return None
    return max(max(na_dan(n,d-7*k) or (0,0)) for k in range(5))

def akcija(n):
    """za artikl koji je sada na akciji: [najniža cijena u 30 dana prije te cijene (0 ako ne znamo), dan otkad vrijedi]"""
    if not n[-1]: return None
    i = len(n)-3
    while i > 1 and n[i-2] == n[i+1]: i -= 3
    od = n[i]; niz = []
    for j in range(1,i,3):
        kraj = n[j+3]-1
        if kraj >= od-30 and n[j+1]: niz.append(n[j+1])
    return [min(niz) if niz else 0, od]

POSEBNO = [re.compile(p) for p in (r"\bbio\b|eko\b|organic", r"lakt|\bbl\b|b/l|lactose", r"glut", r"vegan|biljn|zoben|sojin|badem|kokos|riz\w* nap", r"light|0 ?%|zero|bez sec|b\.sec|manje mast", r"protein|high pro", r"kozj|ovcj", r"integr|raz\b|razen|heljd|pir\b", r"bezalk|0,0", r"bezkof|bez kof|decaf", r"mljev", r"\bzrn", r"instant", r"dimljen", r"slan", r"posn|0,\d ?%", r"okus|vocn|jagod|cokol|vanil|limun", r"trajn|uht", r"svjez", r"djec|baby|beb|junior|kids", r"\bcola|kola\b", r"3 ?u ?1|3in1|2u1", r"naranc", r"gorko|tonic")]
def zamjene(P):
    """za svaki barkod do 12 jeftinijih proizvoda iste vrste i slične količine (popis se u aplikaciji uspoređuje po cijeni u području)"""
    skup = defaultdict(list); inf = {}
    ve, ma = Counter(), Counter()      # riječi koje se u sredini naziva pretežno pišu velikim slovom su marke
    for x in P.values():
        for w in x[0].split(" ")[1:]:
            if re.fullmatch(r"[^\W\d_]{3,}[.,]?",w): (ve if w[0].isupper() else ma)[asc(w)[:5].strip(".,")] += 1
    marke = {w for w,k in ve.items() if k > ma[w]}
    for e,(naz,k,q,u,cij) in P.items():
        if not q or not u or k in (KAT_I["djeca"],KAT_I["ljubimci"]): continue
        an = asc(naz); vr = None
        for v,ri,re_,rm in RX:
            if KAT_I[v[2]] == k and v[5] == u and ri.search(an) and not re_.search(an) and not (rm and not rm.search(an)): vr = v[0]; break
        rij = [w for w in naz.split(" ")]
        kl = [asc(w)[:5] for i,w in enumerate(rij) if re.fullmatch(r"[^\W\d_]{3,}[.,]?",w) and (i==0 or w.islower())]
        kl = [x for i,x in enumerate(kl) if i or x not in marke]
        if not kl or asc(rij[0])[:5] in marke: continue
        pos = tuple(bool(p.search(an)) for p in POSEBNO)
        inf[e] = (vr, kl[0], frozenset(x.strip(".,") for x in kl), pos, q, cij/q); skup[(k,u,vr or kl[0])].append(e)
    z = {}
    for (k,u,gl),l in skup.items():
        l.sort(key=lambda e: inf[e][5])
        for e in l:
            vr,_,kl,pos,q,c = inf[e]; o = []
            for f in l:
                _,_,kl2,pos2,q2,c2 = inf[f]
                if c2 > c*.92 or len(o) == 12: break
                if pos2 != pos or not .45 <= q2/q <= 2.2 or c2 < c/4: continue
                if not vr:
                    zaj = kl & kl2
                    if len(zaj) < min(2,len(kl)) or len(zaj)/len(kl|kl2) < .6: continue
                o.append(f)
            if o: z[e] = o
    return z

def zapisi(st, dst):
    P = {}
    for f in sorted(glob.glob(f"{dst}/*/proizvodi.json")):
        for e,naz,k,q,u,cij,_ in json.load(open(f,encoding="utf-8")):
            if e in P: continue
            c = [y for x in cij.values() for y in (x if isinstance(x,list) else [x]) if y]
            if c: P[e] = (naz,k,q,u,stat.median(c))
    zam = zamjene(P); mapa = f"{dst}/povijest"; shutil.rmtree(mapa,ignore_errors=True); os.makedirs(mapa)
    kom = [{} for _ in range(KOMADA)]; ak = {}; zad = st["dani"][-1]
    for e in P:
        s = st["p"].get(e)
        if not s: continue
        kom[int(e)%KOMADA][e] = {"h":s, **({"z":zam[e]} if e in zam else {})}
        a = {c:x for c,n in s.items() if n[0] >= zad-7 and (x := akcija(n))}
        if a: ak[e] = a
    for i,k in enumerate(kom):
        with open(f"{mapa}/{i}.json","w") as h: h.write(J(k))
    with open(f"{mapa}/akcije.json","w") as h: h.write(J(ak))
    with open(f"{mapa}/vrste.json","w") as h: h.write(J(st["v"]))
    # --- kretanje: isti proizvodi u istom lancu, redovne cijene, svaki proizvod jednako vrijedi
    sada = []; kraj = petak(zad); petkom = [d for d in st["dani"] if petak(d)==d and d <= kraj]
    for e,p in P.items():
        for c,n in (st["p"].get(e) or {}).items():
            x = redovna(n,kraj)
            if x and n[0] >= zad-7: sada.append((e,p[1],int(c),n,x))
    def promjena(d):
        sve = []; kat = defaultdict(list); lan = defaultdict(list); po = defaultdict(list)
        for e,k,c,n,x in sada:
            y = redovna(n,d)
            if not y or not 1/2.5 < x/y < 2.5: continue
            l = math.log(x/y); sve.append(l); kat[k].append(l); lan[c].append(l); po[e].append((l,c,y,x))
        return sve,kat,lan,po
    pct = lambda l: round((math.exp(sum(l)/len(l))-1)*100,1)
    niz = []
    for d in petkom:
        s = promjena(d)[0]
        if len(s) >= 1500 and d >= 43: niz.append([d, round(100/math.exp(sum(s)/len(s)),2)])
    raz = {}
    for r in (30,91,182,365):
        d = min(petkom, key=lambda x: abs(x-(kraj-r)))
        if abs(d-(kraj-r)) > 10: continue
        sve,kat,lan,po = promjena(d)
        if len(sve) < 1000: continue
        # popis poskupljenja: promjena u barem 3 lanca i u većini njih
        t = []
        for e,l in po.items():
            if len(l) < 3: continue
            m = stat.median([x[0] for x in l])
            if abs(m) >= .03 and sum((x[0]>0)==(m>0) and abs(x[0])>.02 for x in l) >= .6*len(l):
                t.append([e, round((math.exp(m)-1)*100), round(stat.median([x[2] for x in l])), round(stat.median([x[3] for x in l])), len(l)])
        t.sort(key=lambda x: x[1])
        raz[r] = dict(od=d, sve=pct(sve), n=len(sve), gore=sum(x>.005 for x in sve), dolje=sum(x<-.005 for x in sve),
            kat={k:[pct(l),len(l)] for k,l in kat.items() if len(l)>=40}, lanci={c:[pct(l),len(l)] for c,l in lan.items() if len(l)>=150}, skuplje=t[::-1][:60], jeftinije=t[:60])
    with open(f"{mapa}/pregled.json","w") as h: h.write(J(dict(od=NULTI.isoformat(), zadnji=kraj, prvi=st["dani"][0], niz=niz, razdoblja=raz)))
    print("povijest:", datum(zad), "dana", len(st["dani"]), "proizvoda", sum(len(k) for k in kom), "zamjena", len(zam), "akcija", len(ak), {r:x["sve"] for r,x in raz.items()}, flush=True)

def spremi(st, put):
    os.makedirs(os.path.dirname(put),exist_ok=True)
    with gzip.open(put,"wt",encoding="utf-8",compresslevel=9) as h: h.write(J(st))

def main():
    dst = sys.argv[1]
    if sys.argv[2] == "--iz":
        dat = sorted(glob.glob(sys.argv[3]+"/*.json.gz")); ucitaj = lambda f: json.load(gzip.open(f,"rt"))
        st = dict(dani=[], p={}, v={}, sr=sredine(ucitaj(f) for f in dat[::4]))   # dan po dan, zbog memorije
        for f in dat: ucitaj_dan(st, ucitaj(f))
        if len(sys.argv) > 4: spremi(st, sys.argv[4])
    else:
        arh = sys.argv[2]; st = json.load(gzip.open(BAZA,"rt")); t = f"{arh}/stanje.json.gz"
        if subprocess.run(["curl","-fsSL","--retry","3","-o",t,ZIVO]).returncode == 0:
            try:
                z = json.load(gzip.open(t,"rt"))
                if z["dani"][-1] >= st["dani"][-1] and len(z["p"]) >= .9*len(st["p"]): st = z
            except Exception as e: print("objavljeno stanje nije čitljivo, krećem od baze:", e)
        danas = broj(max([os.path.basename(f)[:10] for f in glob.glob(f"{arh}/20*.zip")] or [datetime.date.today().isoformat()]))
        zad = st["dani"][-1]
        # zadnji dan se ponavlja jer neki lanci objavljuju kasnije; stariji propušteni dani idu tjedno
        for d in [x for x in range(zad,danas+1) if x >= danas-9 or (danas-x)%7 == 0]:
            p = f"{arh}/{datum(d)}.zip"; nov = not os.path.exists(p)
            if nov and subprocess.run(["curl","-fsSL","--retry","3","-o",p,f"https://api.cijene.dev/v0/archive/{datum(d)}.zip"]).returncode: continue
            try: o = dnevno.izdvoji(p); o["d"] = datum(d); o = json.loads(J(o)); ucitaj_dan(st,o); print("dodan", datum(d), len(o["p"]), flush=True)
            except Exception as e: print("preskačem", datum(d), e)
            if nov: os.remove(p)
    zapisi(st, dst); spremi(st, f"{dst}/povijest/stanje.json.gz")
if __name__ == "__main__": main()
