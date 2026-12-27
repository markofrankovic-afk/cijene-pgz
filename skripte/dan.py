#!/usr/bin/env python3
"""Iz jedne dnevne arhive izdvaja najčešću cijenu svakog proizvoda po lancu u cijeloj Hrvatskoj.
Upotreba: python3 dan.py arhiva.zip GGGG-MM-DD izlaz.json.gz"""
import sys, os, re, json, gzip, zipfile, tempfile, shutil
from collections import defaultdict
import duckdb
from obrada import LANCI, CI, RX, asc, kol_vrste

def izdvoji(put):
    """{"p": {ean: {lanac: [cijena, redovna]}}, "v": {vrsta: {lanac: cijena po jedinici}}, "l": [lanci]} (cijene u centima)"""
    tmp = tempfile.mkdtemp(); con = duckdb.connect(); con.execute("set preserve_insertion_order=false")
    P = defaultdict(dict); Vr = defaultdict(lambda: defaultdict(list)); lanci = []
    try:
        with zipfile.ZipFile(put) as z:
            vel = {x.filename: x.file_size for x in z.infolist()}
            for ch,_ in LANCI:
                if vel.get(f"{ch}/prices.csv",0) < 1000 or vel.get(f"{ch}/products.csv",0) < 100: continue
                for t in ("products","prices"): z.extract(f"{ch}/{t}.csv", tmp)
                d = f"{tmp}/{ch}"; rd = lambda t: f"read_csv('{d}/{t}.csv',all_varchar=true,header=true)"
                stup = {r[0] for r in con.execute(f"describe select * from {rd('prices')}").fetchall()}
                dost = "coalesce(available,'1')<>'0' and" if "available" in stup else ""
                sp, an = (x if x in stup else "null" for x in ("special_price","anchor_price"))
                con.execute(f"""create or replace table ci as select store_id,product_id pid,case when sp>0.02 then least(pc,sp) else pc end c,
                    case when coalesce(sp,0)<>0 and pc>least(pc,sp)*1.02 then pc when coalesce(sp,0)<>0 and coalesce(an,0)>least(pc,sp)*1.02 then an end ref, abs(up-pc)<.006 poj
                    from (select store_id,product_id,try_cast(price as double) pc,try_cast({sp} as double) sp,try_cast({an} as double) an,try_cast(unit_price as double) up
                      from {rd('prices')} where {dost} try_cast(price as double)>0.02)""")
                tr = con.execute("select count(distinct store_id) from ci").fetchone()[0]
                if not tr: continue
                red = {r[0]: r[1:] for r in con.execute("""select pid,c,ref,sum(n) over (partition by pid),bool_or(poj) over (partition by pid) from (select pid,c,ref,count(*) n,bool_or(poj) poj from ci group by all)
                    qualify row_number() over (partition by pid order by n desc,c,ref desc nulls last)=1""").fetchall()}
                lanci.append(CI[ch])
                for pid,bc,n,un,q in con.execute(f"select product_id,barcode,name,unit,quantity from {rd('products')}").fetchall():
                    x = red.get(pid)
                    if not x: continue
                    c,ref,ima,poj = x; bc = bc or ""; n = n or ""
                    if re.fullmatch(r"\d{8,14}", bc) and not (bc.startswith("2") and len(bc)==13):
                        e = bc.lstrip("0"); s = P[e].get(CI[ch])
                        if not s or s[2] < ima: P[e][CI[ch]] = [round(c*100), round(ref*100) if ref else 0, ima]
                    if ima < tr*.25: continue
                    an = asc(n)
                    for v,ri,re_,rm in RX:
                        if ch in ("dm","bipa") and v[2] not in ("higijena","kuca","ciscenje"): continue
                        if not ri.search(an) or re_.search(an) or (rm and not rm.search(an)): continue
                        k = kol_vrste(v, n, an, un, q, poj)
                        if k: Vr[v[0]][CI[ch]].append(round(c/k*100,1))
                shutil.rmtree(d)
    finally: con.close(); shutil.rmtree(tmp, ignore_errors=True)
    return dict(p={e:{c:x[:2] for c,x in o.items()} for e,o in P.items()}, v={k:{c:sorted(l)[:5] for c,l in o.items()} for k,o in Vr.items()}, l=lanci)

if __name__ == "__main__":
    o = izdvoji(sys.argv[1]); o["d"] = sys.argv[2]
    with gzip.open(sys.argv[3]+".dio","wt",encoding="utf-8",compresslevel=5) as h: json.dump(o,h,separators=(",",":"))
    os.rename(sys.argv[3]+".dio", sys.argv[3]); print(sys.argv[2], "proizvoda", len(o["p"]), "lanaca", len(o["l"]), "vrsta", len(o["v"]), flush=True)
