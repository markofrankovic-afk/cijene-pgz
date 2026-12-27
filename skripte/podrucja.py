"""Smješta trgovine u županije i područja. Izvor naselja: GeoNames (CC BY 4.0), naselja.csv."""
import csv, os, re, math, unicodedata
from collections import defaultdict, Counter
def asc(s): return "".join(c for c in unicodedata.normalize("NFD",(s or "").lower().replace("đ","d")) if not unicodedata.combining(c))
def kljuc(s): return re.sub(r"\s+"," ",re.sub(r"[^a-z0-9 ]"," ",asc(s))).strip()
# slug, naziv, broj županije u popisu, područja: naziv = mjesta čija sredina određuje područje
ZUP = [
("pgz","Primorsko-goranska",12,[("Rijeka i okolica","Rijeka|Opatija|Lovran|Mošćenička Draga|Klana|Kraljevica"),("Gorski kotar","Delnice|Fužine|Vrbovsko|Čabar|Ravna Gora|Lokve|Skrad|Gerovo|Brod Moravice"),("Crikvenica i Vinodol","Crikvenica|Novi Vinodolski|Bribir|Tribalj"),("Otok Krk","Krk|Malinska|Omišalj|Baška|Vrbnik|Šilo"),("Cres i Lošinj","Cres|Mali Lošinj|Martinšćica|Nerezine"),("Otok Rab","Rab|Lopar")]),
("zagreb","Grad Zagreb",21,[("Zagreb","Zagreb|Lučko"),("Sesvete i okolica","Sesvete|Kašina")]),
("zagrebacka","Zagrebačka",20,[("Velika Gorica","Velika Gorica"),("Samobor i Sveta Nedelja","Samobor|Sveta Nedelja"),("Zaprešić","Zaprešić"),("Dugo Selo i Vrbovec","Dugo Selo|Vrbovec"),("Sveti Ivan Zelina","Sveti Ivan Zelina"),("Ivanić-Grad","Ivanić-Grad"),("Jastrebarsko","Jastrebarsko")]),
("istarska","Istarska",4,[("Pula i Medulin","Pula|Medulin|Vodnjan"),("Rovinj","Rovinj"),("Poreč","Poreč|Vrsar"),("Umag i Novigrad","Umag|Novigrad|Buje"),("Labin","Labin|Raša"),("Pazin","Pazin|Žminj"),("Buzet","Buzet")]),
("licko-senjska","Ličko-senjska",8,[("Gospić","Gospić"),("Otočac","Otočac"),("Senj","Senj"),("Novalja","Novalja"),("Korenica i Plitvice","Korenica")]),
("karlovacka","Karlovačka",5,[("Karlovac i Duga Resa","Karlovac|Duga Resa|Ozalj"),("Ogulin","Ogulin|Josipdol"),("Slunj","Slunj|Vojnić")]),
("sisacko-moslavacka","Sisačko-moslavačka",14,[("Sisak","Sisak"),("Petrinja, Glina, Topusko","Petrinja|Glina|Topusko"),("Kutina i Popovača","Kutina|Popovača"),("Novska","Novska"),("Hrvatska Kostajnica","Hrvatska Kostajnica|Dvor")]),
("krapinsko-zagorska","Krapinsko-zagorska",7,[("Krapina","Krapina|Pregrada|Đurmanec"),("Zabok i Oroslavje","Zabok|Oroslavje|Klanjec"),("Zlatar i Marija Bistrica","Zlatar|Marija Bistrica")]),
("varazdinska","Varaždinska",16,[("Varaždin","Varaždin"),("Ivanec i Lepoglava","Ivanec|Lepoglava"),("Ludbreg","Ludbreg"),("Novi Marof","Novi Marof|Varaždinske Toplice")]),
("medimurska","Međimurska",9,[("Čakovec","Čakovec"),("Prelog","Prelog|Donja Dubrava"),("Mursko Središće","Mursko Središće|Štrigova")]),
("koprivnicko-krizevacka","Koprivničko-križevačka",6,[("Koprivnica","Koprivnica"),("Križevci","Križevci"),("Đurđevac","Đurđevac|Virje")]),
("bjelovarsko-bilogorska","Bjelovarsko-bilogorska",1,[("Bjelovar","Bjelovar"),("Daruvar i Grubišno Polje","Daruvar|Grubišno Polje"),("Garešnica","Garešnica"),("Čazma","Čazma")]),
("viroviticko-podravska","Virovitičko-podravska",17,[("Virovitica","Virovitica|Pitomača"),("Slatina","Slatina"),("Orahovica","Orahovica")]),
("pozesko-slavonska","Požeško-slavonska",11,[("Požega","Požega|Pleternica"),("Pakrac i Lipik","Pakrac|Lipik")]),
("brodsko-posavska","Brodsko-posavska",2,[("Slavonski Brod","Slavonski Brod"),("Nova Gradiška","Nova Gradiška|Okučani")]),
("osjecko-baranjska","Osječko-baranjska",10,[("Osijek","Osijek"),("Đakovo","Đakovo"),("Našice","Našice"),("Valpovo i Belišće","Valpovo|Belišće"),("Donji Miholjac","Donji Miholjac"),("Beli Manastir i Baranja","Beli Manastir|Darda|Kneževi Vinogradi")]),
("vukovarsko-srijemska","Vukovarsko-srijemska",18,[("Vukovar","Vukovar"),("Vinkovci","Vinkovci"),("Županja","Županja"),("Ilok","Ilok")]),
("zadarska","Zadarska",19,[("Zadar i okolica","Zadar|Nin|Zemunik Donji|Posedarje"),("Biograd na Moru","Biograd na Moru|Pakoštane"),("Benkovac i Obrovac","Benkovac|Obrovac"),("Gračac","Gračac"),("Otok Pag","Pag|Povljana")]),
("sibensko-kninska","Šibensko-kninska",13,[("Šibenik","Šibenik|Primošten"),("Vodice i Tisno","Vodice|Tisno|Murter"),("Knin","Knin"),("Drniš","Drniš")]),
("splitsko-dalmatinska","Splitsko-dalmatinska",15,[("Split i okolica","Split|Solin|Kaštel Stari|Klis"),("Trogir","Trogir|Marina"),("Omiš","Omiš|Dugi Rat"),("Makarska rivijera","Makarska|Gradac|Baška Voda|Vrgorac"),("Sinj","Sinj|Trilj"),("Imotski","Imotski"),("Otok Brač","Supetar|Bol|Pučišća|Selca|Milna"),("Otok Hvar","Hvar|Stari Grad|Jelsa|Sućuraj"),("Otok Vis","Vis|Komiža")]),
("dubrovacko-neretvanska","Dubrovačko-neretvanska",3,[("Dubrovnik i okolica","Dubrovnik|Cavtat|Slano"),("Metković, Ploče, Opuzen","Metković|Ploče|Opuzen"),("Otok Korčula","Korčula|Blato|Vela Luka"),("Pelješac","Orebić|Ston|Trpanj"),("Mljet i Lastovo","Lastovo|Babino Polje")]),
]
IDX = {z[2]:i for i,z in enumerate(ZUP)}
NAS = defaultdict(list); POST = defaultdict(Counter)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"naselja.csv"),encoding="utf-8") as h:
    for n,p,z,a,b in csv.reader(h,delimiter=";"):
        t = (IDX[int(z)],p,float(a),float(b))
        # dvojezični nazivi u Istri: "Pula/Pola", "Rovinj-Rovigno"
        for k in {kljuc(n)} | ({kljuc(x) for x in re.split(r"[/(]| - |-",n)} - {""} if int(z)==4 else set()): NAS[k].append(t)
        POST[p][IDX[int(z)]] += 1
def udalj(a,b): return math.hypot(a[0]-b[0],(a[1]-b[1])*.71)
# gradovi i veća naselja (GeoNames, više od 500 stanovnika) kad poštanski popis naselje nema ili je ime dvosmisleno
VECA = defaultdict(list)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"veca.csv"),encoding="utf-8") as h:
    for n,z,a,b in csv.reader(h,delimiter=";"):
        t = (IDX[int(z)],"",float(a),float(b)); VECA[kljuc(n)].append(t)
        if not any(x[0]==t[0] for x in NAS.get(kljuc(n),[])): NAS[kljuc(n)].append(t)
# poštanski popis ponegdje griješi u županiji (npr. Zaprešić); isto mjesto na istoj lokaciji uzima županiju iz GeoNamesa
for k,l in VECA.items():
    for t in l:
        ist = [x for x in NAS[k] if x[1] and x[0]!=t[0] and abs(x[2]-t[2])<.06 and abs(x[3]-t[3])<.06]
        for x in ist:
            NAS[k].remove(x); NAS[k].append((t[0],x[1],x[2],x[3])); POST[x[1]][x[0]] -= 1; POST[x[1]][t[0]] += 1
SRED = []; NEMA = []
for i,z in enumerate(ZUP):
    l = []
    for j,(_,ms) in enumerate(z[3]):
        for m in ms.split("|"):
            t = [x for x in NAS[kljuc(m)] if x[0]==i]
            if t: l.append((j,(t[0][2],t[0][3])))
            else: NEMA.append((z[1],m))
    SRED.append(l)
def podrucje(zi, tocka): return min(SRED[zi], key=lambda s: udalj(s[1],tocka))[0]
ALIAS = {"sesvetski kraljevec":"sesvete","grizane":"grizane belgrad","svfilip i jakov":"sveti filip i jakov","nova ves":"nova ves petrijanecka","trnovec bartolovecki":"trnovec","dicmo sicane":"sicane","dicmo krusvar":"krusvar","dicmo osoje":"osoje","dicmo prisoje":"prisoje","strozanac":"podstrana","gvozd":"vrginmost","donji martijanec":"martijanec"}
def imena(city):
    k = kljuc(city); k = ALIAS.get(k,k); v = [k]
    v += [re.sub(r"\b(kod|pri|na|u) .*","",k).strip(), re.sub(r"\b\d+\b","",k).strip()]
    if "-" in (city or ""): v += [kljuc(x) for x in city.split("-")]
    if "," in (city or ""): v += [kljuc(x) for x in city.split(",")]
    v += [kljuc(re.sub(r"\(.*?\)","",city or ""))]
    for a,b in (("sv ","sveti "),("sv ","sveta "),("d ","donji "),("g ","gornji "),("vel ","velika "),("slav ","slavonski ")):
        if k.startswith(a): v.append(b+k[len(a):])
    r = []
    for x in v:
        if x and x not in r: r.append(x)
    return r
def smjesti(city, zc, veze):
    """(županija, područje) ili None. veze: mjesto -> Counter županija iz lanaca koji objavljuju poštanski broj"""
    zc = (zc or "").strip(); zc = zc if re.fullmatch(r"\d{5}",zc) else ""
    for k in imena(city):
        t = NAS.get(k)
        if not t: continue
        if zc:
            u = [x for x in t if x[1]==zc] or [x for x in t if x[0] in POST.get(zc,{})] or [x for x in t if x[1][:2]==zc[:2]]
            if not u and zc not in POST and len({x[0] for x in t})==1: u = t
            if u: return u[0][0], podrucje(u[0][0],(u[0][2],u[0][3]))
            continue
        zz = {x[0] for x in t}
        if len(zz)>1:
            v = veze.get(k)
            zz = {v.most_common(1)[0][0]} & zz if v else VELIKA.get(k) or {x[0] for x in VECA.get(k,[])}
        if len(zz)==1:
            z = next(iter(zz)); u = [x for x in t if x[0]==z]
            # više istoimenih naselja u istoj županiji: samo ako su u istom području
            pp = {podrucje(z,(x[2],x[3])) for x in u}
            if len(pp)==1: return z, pp.pop()
            g = VELMJ.get((k,z)); return (z, podrucje(z,g)) if g else (z, Counter(podrucje(z,(x[2],x[3])) for x in u).most_common(1)[0][0])
    if zc and zc in POST:
        z = POST[zc].most_common(1)[0][0]
        t = [x for l in NAS.values() for x in l if x[1]==zc and x[0]==z]
        return z, podrucje(z,(sum(x[2] for x in t)/len(t),sum(x[3] for x in t)/len(t)))
    return None
# istoimena mjesta: grad ili sjedište iz popisa područja ima prednost pred zaseocima
VELIKA = defaultdict(set); VELMJ = {}
for i,z in enumerate(ZUP):
    for j,(_,ms) in enumerate(z[3]):
        for m in ms.split("|"):
            t = [x for x in NAS[kljuc(m)] if x[0]==i]
            if t: VELIKA[kljuc(m)].add(i); VELMJ[(kljuc(m),i)] = (t[0][2],t[0][3])
def polozaj(city, zup):
    """približan položaj trgovine: središte naselja (širina, dužina) ili 0, 0"""
    for k in imena(city):
        if (k,zup) in VELMJ: return tuple(round(x,3) for x in VELMJ[(k,zup)])
        t = [x for x in NAS.get(k,[]) if x[0]==zup]
        if t: return round(t[0][2],3), round(t[0][3],3)
    return 0, 0
def mjesta(zup):
    """sva naselja županije s položajem, za izbor polazišta: [[naziv, širina, dužina], ...]"""
    v = {}
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"naselja.csv"),encoding="utf-8") as h:
        for r in h:
            n,_,z,la,lo = r.rstrip("\n").split(";")
            if int(z)==ZUP[zup][2]: v.setdefault(n,[n,round(float(la),3),round(float(lo),3)])
    return sorted(v.values())
