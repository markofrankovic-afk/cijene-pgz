#!/usr/bin/env python3
"""Iz dnevne arhive cijene.dev izdvaja cijene po županijama i područjima (jedna mapa po županiji).
Upotreba: python3 obrada.py izlazna_mapa GGGG-MM-DD [mapa_s_arhivama]
Ako neki lanac tog dana nije objavio cjenik (praznik, kašnjenje), uzima se njegov zadnji, najviše 7 dana star."""
import sys, os, re, json, zipfile, tempfile, statistics as stat, unicodedata, subprocess, datetime
from collections import defaultdict
import duckdb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vrste import V
from podrucja import ZUP, POST, NAS, kljuc, smjesti, polozaj, mjesta
from functools import lru_cache
from collections import Counter
GLAVNI = __name__ == "__main__"      # povijest.py uvozi funkcije odavde
OUT, DATUM = sys.argv[1:3] if GLAVNI else (None, None)
ARH = sys.argv[3] if GLAVNI and len(sys.argv) > 3 else tempfile.mkdtemp()
UNATRAG = 7
def arhiva(dan):
    """putanja arhive za taj dan, po potrebi je preuzima; None ako je nema"""
    p = os.path.join(ARH, dan + ".zip")
    if not os.path.exists(p):
        r = subprocess.run(["curl","-fsSL","--retry","3","-o",p+".dio",f"https://api.cijene.dev/v0/archive/{dan}.zip"])
        if r.returncode: return None
        os.rename(p+".dio", p)
    return p if zipfile.is_zipfile(p) else None
def izvori():
    """za svaki lanac najnovija arhiva u kojoj ima cjenik: {lanac: (putanja, dan)}"""
    d0 = datetime.date.fromisoformat(DATUM); izv = {}
    for i in range(UNATRAG+1):
        dan = (d0 - datetime.timedelta(days=i)).isoformat(); p = arhiva(dan)
        if not p: print("nema arhive", dan); continue
        with zipfile.ZipFile(p) as z: vel = {x.filename: x.file_size for x in z.infolist()}
        for ch,_ in LANCI:
            if ch not in izv and vel.get(f"{ch}/prices.csv",0) > 1000 and vel.get(f"{ch}/stores.csv",0) > 0: izv[ch] = (p, dan)
        if len(izv) == len(LANCI): break
    return izv
LANCI = [("konzum","Konzum"),("lidl","Lidl"),("kaufland","Kaufland"),("spar","Spar"),("eurospin","Eurospin"),("plodine","Plodine"),("tommy","Tommy"),("studenac","Studenac"),
 ("trgovina-krk","Trgovina Krk"),("gavranovic","Gavranović"),("jadranka_trgovina","Jadranka"),("stanic","Diskont Stanić"),("dm","dm"),("bipa","Bipa"),
 # novi lanci uvijek na kraj: redni broj je spremljen u postavkama korisnika
 ("ktc","KTC"),("ntl","NTL"),("boso","Boso"),("trgocentar","Trgocentar"),("bakmaz","Bakmaz"),("ribola","Ribola")]
CI = {k:i for i,(k,_) in enumerate(LANCI)}
# u Primorsko-goranskoj su područja zadana ručno, po mjestima
PGZ = [("rijeka","Rijeka i okolica","Rijeka|Viškovo|Kastav|Matulji|Kostrena|Čavle|Kukuljanovo|Bakar|Škrljevo|Marinići|Opatija|Lovran|Ičići|Volosko|Jurdani|Rubeši|Pobri|Rukavac|Veprinac|Mošćenička Draga|Dražice|Cernik|Klana|Šapjane|Krasica|Hreljin|Zlobin|Kraljevica|Bakarac|Šmrika|Podhum|Jelenje|Praputnjak"),
 ("gorski-kotar","Gorski kotar","Delnice|Fužine|Benkovac Fužinski|Lokve|Lič|Vrata|Mrkopalj|Ravna Gora|Skrad|Brod Moravice|Vrbovsko|Moravice|Gomirje|Lukovdol|Severin na Kupi|Čabar|Tršće|Gerovo|Prezid"),
 ("crikvenica","Crikvenica i Vinodol","Crikvenica|Selce|Dramalj|Jadranovo|Novi Vinodolski|Klenovica|Bribir|Grižane|Tribalj|Triblje|Drivenik"),
 ("krk","Otok Krk","Krk|Malinska|Omišalj|Njivice|Punat|Baška|Draga Bašćanska|Stara Baška|Vrbnik|Dobrinj|Šilo|Kornić|Pinezići"),
 ("cres-losinj","Cres i Lošinj","Cres|Mali Lošinj|Veli Lošinj|Nerezine|Ćunski|Belej|Osor|Martinšćica|Punta Križa"),
 ("rab","Otok Rab","Rab|Banjol|Barbat|Kampor|Lopar|Supetarska Draga|Palit|Mundanije")]
GRAD = {g:i for i,(_,_,x) in enumerate(PGZ) for g in x.split("|")}
KAT = [("mlijecno","Mliječno i jaja"),("kruh","Kruh i pekara"),("meso","Meso i suhomesnato"),("riba","Riba"),("voce","Voće i povrće"),("smrznuto","Smrznuto i sladoled"),("osnovno","Osnovne namirnice"),("konzerve","Konzerve, umaci, začini"),
 ("slatko","Slatko i grickalice"),("kava","Kava i čaj"),("pica","Pića"),("alkohol","Pivo, vino, žestoko"),("djeca","Za bebe"),("ciscenje","Čišćenje i pranje"),("kuca","Papir i kućanstvo"),("higijena","Higijena i kozmetika"),("ljubimci","Kućni ljubimci")]
OST = "ostalo"
def asc(s): return "".join(ch for ch in unicodedata.normalize("NFD", s.lower().replace("đ","d")) if not unicodedata.combining(ch))
NUM = r"(\d+(?:[.,]\d+)?)"
UN = {"kg":("kg",1),"g":("kg",.001),"gr":("kg",.001),"dag":("kg",.01),"l":("l",1),"lit":("l",1),"lt":("l",1),"ml":("l",.001),"dl":("l",.1),"cl":("l",.01)}
def f(x):
    x = str(x).strip(); x = "0"+x if x[:1] in ",." else x
    return float(x.replace(",","."))
@lru_cache(None)
def kolicina(name, unit, q):
    """(iznos, jedinica) pakiranja: prvo iz naziva, pa iz polja količine"""
    n = re.sub(r"_\w{1,3}$","",asc(name))
    m = re.search(r"(\d+)\s*[x*]\s*"+NUM+r"\s*(kg|dag|gr|g|lit|l|ml|dl|cl)\b", n)
    if m: u,k = UN[m[3]]; return round(int(m[1])*f(m[2])*k,4), u
    m = re.search(NUM+r"\s*(kg|dag|gr|g|lit|lt|l|ml|dl|cl)\s*[x*]\s*(\d+)\b", n)
    if m: u,k = UN[m[2]]; return round(int(m[3])*f(m[1])*k,4), u
    ms = re.findall(r"(?<![\d.,])"+NUM+r"\s*(kg|dag|gr|g|lit|lt|l|ml|dl|cl)\b(?!\s*/)", n)
    if ms:
        v,un = ms[0]; u,k = UN[un]; v = f(v)*k
        if v > 0: return round(v,4), u
    q = asc(q or "").strip(); un = asc(unit or "").strip()
    m = re.match(NUM+r"\s*([a-z]*)", ("0"+q) if q[:1] in ",." else q)
    if m:
        v = f(m[1]); u = m[2]
        if u in UN and v>0: return round(v*UN[u][1],4), UN[u][0]
        b = re.sub(r"\s*\(.*","",un)
        # Lidl: jedinica "g (1kg)" znači da je količina već u kg
        if "1kg" in un.replace(" ","") or b=="kg": return (round(v,4),"kg") if v>0 else (None,None)
        if "1l" in un.replace(" ","") or b in ("l","lt"): return (round(v,4),"l") if v>0 else (None,None)
    if un=="kg": return 1.0,"kg"
    return None,None
@lru_cache(None)
def komada(name, unit, q):
    n = asc(name)
    for p in (r"(\d+)\s*/\s*1\b", r"\b(\d+)\s*(?:kom|rol|r\b|wc|toal)", r"\b(\d+)\s*x?\s*jaj", r"\ba?(\d+)\s*k\b", r"[x*]\s*(\d+)\b"):
        m = re.search(p, n)
        if m and 1 < int(m[1]) <= 60: return int(m[1])
    m = re.match(NUM+r"\s*kom", asc(q or ""))
    if m and f(m[1])>1: return f(m[1])
    return None
# Kategorije: glavna skupina iz lanaca + riječi u nazivu
R = [(k,re.compile(p)) for k,p in [
("ljubimci",r"\b(za )?(pse|psi|macke|macka|pas|macak)\b|whiskas|friskies|pedigree|felix|kitekat|purina|gourmet gold|cesar|sheba|pijesak za mac|chappi|dog|cat\b|dreamies|poslastic\w* za|granul\w* za"),
("djeca",r"pelen|pampers|hipp|aptamil|dojen|dudic|bebi|\bbebe\b|za bebe|kasica|nan opti|nestle nan|bebimil|baby|milumil|novalac|frutek|violeta (air|premium).*pel|cekolino|cokolino|lino kas|humana"),
("ciscenje",r"deterd|omeksiv|izbjeljiv|sredstvo za|cistac|za cisc|cif\b|domestos|ajax|\barf|ariel|persil|faks|lenor|silan|ornel|somat|finish|fairy|cillit|\bwc\b(?!.*papir)|bref|varikina|vanish|calgon|perwoll|osvjeziv\w* (pros|zrak)|airwick|air wick|glade|kapsul\w* za (pr|rub|sud)|prasak za (rub|pr)|za rublje|za sude|za posude|mr\.? ?proper|dixan|rubel|likvi|bonux|weisser|tablet\w* za (perilic|strojn)"),
("kuca",r"toal\w*\.? ?pap|papirn|ubrus|salvet|maramic|vrec\w* za (sme|zamr|led|otp)|folij|spuzv|krpa|rukavic|svijec|baterij|zaruj|upaljac|sibic|papir za pec|cackal|slamk|casa|tanjur|aluminij\w*|pribor|metla|kanta|insekt|raid|biokill|vjesalic|kozarac|staklenk"),
("higijena",r"sampon|sapun|gel za|pasta za zub|zubn|cetkic|dezod|deo\b|roll.?on|antipersp|krema za|losion|ulosk|tampon|britv|gillette|za brijanje|regenerator|balzam|boja za kos|lak za|nivea|dove|rexona|axe|old spice|colgate|aquafresh|sensodyne|kozm|parfem|toaletna voda|njega|maska za|mlijeko za tij|vate|vatic|durex|prezerv|flaster|listerin|vodic\w* za|serum|micel|maskar|kupka|always|libresse|carefree|naturella|tuš|\btus\b|eau de|garnier|loreal|syoss|taft|head ?& ?sh|pantene|elmex|kalodont|blend.a|fa gel|palette"),
("smrznuto",r"smrz|sladol|ledo\b|kornet|king\b|quattro|frikom|snjeguljic|macho|maximo|twice|zamrz|magnum|\bdeep\b"),
("alkohol",r"\bpivo\b|\bvino\b|rakij|viski|whisk|vodka|votka|\bgin\b|\brum\b|liker|konjak|brandy|sampanj|pjenus|prosec|aperol|campari|martini|jager|pelin|ozujsko|karlovacko|heineken|stella|lager|radler|malvaz|grasevin|plavac|merlot|cabern|chardon|muskat|rose\b|cider|somersby|loza\b|sljivov|travaric|tequil|bacardi|jack dan|ballant|johnn|stock|bitter|vermut|kuhano vino|gemist|bambus|staropr|corona|tuborg|becks|laško|lasko|union|osjecko|pan (zl|lag|rad|gre)|vina?rij|frankov|rizling|pinot|zlahtin|traminac|teran|posip|dingac|postup|kvalitetno|suho|polusuh"),
("kava",r"\bkav[aeu]\b|nescafe|nes\b|barcaffe|franck.*(jub|cap|cof|kava)|lavazza|espres|cappuc|\bcaj\b|caj\w* |kakao napit|jacobs|dolce gusto|tassimo|illy|kapsul|cedevita|nesquik|instant nap|bijela kava|divka|tcibo|tchibo|jubilar|minas|latte macc|benquick|kraš ?express|express kakao|mokate"),
("riba",r"\brib[aelin]|tuna|tunj|sardin|sarden|losos|skus|oslic|bakalar|srdel|incun|lignj|hobotn|skamp|kozic|dagnj|pastrv|brancin|orad|haring|kavij|surimi|plodovi mora"),
("slatko",r"cokol|bombon|keks|vafl|napolit|cips|chips|stapic|krek|grisin|kikirik|badem|ljesnj|orah|orasc|indijsk|pistac|smok[iy]|flips|kokic|zvak|zele|guma|gumeni|lizalic|kras |milka|kinder|ferrero|raffael|nutella|lino lada|namaz.*(kak|ljes|cok)|bajadera|dorina|napolitank|biskvit|domacic|jaffa|oreo|puding|torta|kolac|krafn|sladak|med\b|dzem|pekmez|marmelad|slag|desert|haribo|toffif|twix|snickers|mars\b|bounty|kit ?kat|tuc\b|pringles|lays|chio|cipi|tortilj?a chi|clipsy|medenj|puslic|bananic|bar\b|proteinsk|halva|ratluk|rolada|strudl|rum ploc|merci|lindt|lindor|tic ?tac|orbit|airwaves|mentos|skittles|\bm&m|ki-ki|kiki|bobi|pez\b|dragee|plazma|albert|petit|integralne plo|muesli bar|corny|plocic"),
("pica",r"\bsok\b|nektar|voda|mineral|gazir|negaz|coca|cola|kola\b|fanta|sprite|pepsi|schwepp|cockta|jamnica|jana\b|juicy|sirup|energ|red ?bull|monster|ledeni|ice tea|limunad|naranc\w* 1|pago|rauch|cappy|radensk|smooth|isoton|tonic|tonik|orangina|mirinda|hell\b|vindi|napitak|pipi|7 ?up|dona|studena|kala|guarana"),
("mlijecno",r"mlijek|jogurt|vrhnj|\bsir\b|sir[ae]?\w{0,2}\b|mozz|maslac|margar|jaja\b|kefir|skuta|gauda|edam|parmez|ricott|mascar|feta|abc\b|zdenka|dukat|vindija|z.?bregov|actimel|activia|zottz|monte\b|fruchtz|puding.*mlij|vivis|president|philad|acidof|sirut|milkiland|grana pad|cottage|camemb|brie|emment|trapist|podravec|cheddar|toplj|tofu|bjelanj|biljno vrh|jog\.|alpro|zobeni nap|sojin"),
("meso",r"pile|pure|svinj|junec|govei|goved|telec|janj|kobas|salam|sunk|prsut|slanin|panc|hrenov|cevap|pljesk|mljeven|kulen|cajn|pastet|narez|parizer|mortad|kare\b|buncek|vratin|but\b|file\b|jetr|odrez|spek|budola|pec?enica|cvarc|zimsk|poli\b|posebna|jeger|carne|mesni|gavril|kranjsk|debrec|burger|rebr|bataka|krilc|lungic|frankf|pik\b|kokos\b|patk|pace"),
("kruh",r"kruh|peciv|kifl|toast|tost|burek|baget|bague|kroas|croiss|lepinj|tortil|zeml|pogac|prepec|dvopek|pita|pizza|sendvic|mlinc|kore za|lisnat|hamburger pec|strudel|focac|panin|somun|raznic|bun\b"),
("konzerve",r"umak|kecap|ketch|majon|senf|ajvar|pasir|rajcic|pelat|koncentr|konz|grasak|grah\b|kukuruz\b|kisel|krastav|cikl|maslin|zacin|vegeta|papar|paprik|origan|bosilj|cimet|juha|juhe|kock|ocat|aceto|pesto|tatarsk|gljiv|sampinj|curry|lovor|podravka|kotany|ren\b|soja sos|sojin um|tabas|leca|slanut|varivo|gulas|fant\b|fant |kapar|kupus|dresing|humus|sos\b|cesnjak gra|muskat|kurkum|ruzmar|persin|kumin|kim\b"),
("osnovno",r"brasn|secer|\bsol\b|ulje|riza|tjesten|spag|makar|fusil|penne|rezanc|griz|palent|kvas|prasak za pec|vanilin|zitar|pahulj|corn ?fl|muesl|musli|zobe|puz|lazan|barilla|taljatel|njok|kus ?kus|kvin|bulgur|heljd|jecam|proso|psenic|krusne mrv|mrvic|soda bik|skrob|zelat|sjemen|chia|lan\b|fino\b|dolcela|mast\b|kokos|rogac|mak\b|groz|susen|suhe|datul|smokv|zlat\w+ zrn|granol|kasa"),
("voce",r"jabuk|banan|naranc|limun|mandar|krusk|grozd|krump|\bluk\b|mrkv|cesnj|tikvic|patlid|salat|spinat|blitv|kelj|brokul|cvjet|celer|poriluk|rotkv|avokad|kivi|mango|ananas|bresk|sljiv|jagod|borov|malin|lubenic|dinj|batat|repa|rukol|matovil|smjes\w* sal|voce|povrce|klice"),
]]
# prva riječ naziva najčešće kaže što je proizvod
GLAVA = [(k,re.compile("^(?:s\\.|bio |mini |nmnp\\.? ?|klc\\. ?)*(?:"+p+")")) for k,p in [
("ljubimci",r"hrana (za )?(pse|psi|mac)|sp |mm |hr(ana)?\.? ?(mac|pse|pas)|whiskas|felix|pedigree|friskies|gourmet gold|sheba|cesar|darling|pijesak|macja|pseca|dreamies|kitekat|brit |purina"),
("djeca",r"pelen|pel |kas(ica|\.)? (hipp|lino|frut|inst|bio)|kasica|kas |ml\.? zamj|mlijeko zamj|zamj|dudic|dud |bebivita|hipp|aptamil"),
("higijena",r"zp |zub|past\w* za z|gel (tus|za t|za k|za b|za int)|gel\b|sampon|samp|deo\b|dezod|krema (amb|za |loreal|dove|nivea|garn|z |ruk|lice|sun|dn|noc|afro|mixa|balea)|losion|sapun|sap\.? |kupka|lak |boja (za|olia|exc|pal|gar|sy|cas|kos|z )|pre?gler|regen|balz\w* za|mlijeko (ecran|za tij|nivea|garnier|sun|afrod|za c|za s)|ulje (afrod|ambre|j.s|baby|za tij|nivea|za sun|ecran|mass?|za mas|za brad)|brijac|patrone|hig|ulos|dnev|tampon|naturella|always|maska|serum|tonik (za|garn)|parf|toaletna v|edt|edp|after|pjena za (br|kos|kup)|tus|vat|stap\w* (za usi|vat)|vit\w* |magnez|kalcij|gum bom|konac|cetk\w* za z|cetkic|zc |voda za us|vod\w* za us|micel|label|ruz |maskara|olovka za|puder|sprej (nivea|garn|amb|sun)|kondom|durex|flaster"),
("ciscenje",r"det|wc|osvj\w*\.? (arw|air|glade|pros|zrak|wc|el|ref|sprej|gel|za|ambi)|osvjezivac|omeks|kapsule (ar|per|za pr|za rub)|sred\w*\.?|sre\.|cist|kh-?7|izbj|odst|tabl\w* (za (st|per)|som|fin)|sol za (peril|per)|prasak za (r|p\b|pra)|domestos|cif|ajax|somat|finish|bref|vanish|persil|ariel|lenor|coccolino|silan|faks|osvj"),
("kuca",r"vrec\w* (za|s?mec|smece|zam|led|top)|folija|al\w* fol|papir (za|toal|pec)|toal|ruc\w*\.? ?pap|pap\w*\.? ?ruc|ubrus|salvet|maram|vl\w*\.? ?mar|spuzv|krpa|svijec|bat|zaruljа|zarulja|sibice|upaljac|sprej raid|raid|rukavice"),
("alkohol",r"vino|pivo|liker|rakija|viski|whisk|votka|vodka|gin |rum |konjak|pjenus|brandy|loza|travar|sljivov|pelin|aperitiv|koktel|cider|radler|vermut|tequila|bitter"),
("smrznuto",r"slad\b|sladol|slad\.|smrz"),
("kava",r"kav[ae]|caj\b|cajevi|instant (nes|kava|cap|jac)|kakao|cappuc|capuc|kapsule|nescafe|napitak (cap|kak|ness)|mix nes|led\.? ?kava|bijela kava|tople cok"),
("pica",r"sok|nektar|voda|min\.? voda|mineral|piće|pice|gaz|neg|negaz|sirup|napitak|energet|coca|fanta|sprite|pepsi|led\w*\.? ?caj|ledeni|limunada|smoothie|osvj\.? ?pice|os\.pice"),
("slatko",r"cok|bombon|bomb |keks|vafel|napolit|desert|praline|kreker|cips|stapici|smoki|flips|kikiriki|badem|ljesnj|orah|indijski|pistac|zvak|zv gum|zele|lizal|torta|puding|pud |namaz (lino|nut|kak|cok|ljes|milk|eur)|adventski|grisini|krek|proteinsk|plocica|muesli plo|baja|dorina|kinder|milka|raffaello|ferrero|kokice|med |dzem|pekmez|marmelad|halva|biskvit|kolac|savijac|musli plo|protein bar|snack|med\b"),
("konzerve",r"umak|juha|zac|zacin|papar|paprika|kecap|ketchup|majon|senf|ajvar|namaz (hum|od|s |ajv|veg|bilj)|pas\w* rajc|pasir|rajc\w* (pas|sjec|pel|konc|gul)|pelat|konc|masline|maslin\w |ocat|bals\w*\.? ?ocat|krast\w* (kis|del)|kocka|temeljac|pesto|kis |ren |vlasac|lovor|dodatak jel|vegeta|cikla|gljive|sampinjoni|kukuruz (sec|slat)|grah|grasak|slanutak|leca|tofu|dres|humus|hummus|cimet|kurk|gulas|sataras|varivo"),
("riba",r"tun[aj]|sardin|srdel|incun|fileti sl|skusa|losos|oslic|pastet\w* (tuna|tun|losos|od tun)|lignj|hobot|kozice|skamp|dagnj|riblj|bakalar|haring|surimi"),
("mlijecno",r"mlijeko|ml |jog|sir |sir\b|sirni|vrhnje|maslac|marg|jaja|kefir|skyr|skuta|mozz|parmez|namaz (sir|sirni|abc|phil)|feta|acidofil|mocar|puding mlij|protein"),
("meso",r"pastet|salam|kobas|sunka|prsut|slanin|panceta|hrenov|parizer|mortad|kulen|pile|pure|svinj|govedi|junec|mljev|cevap|pljesk|mesni|narezak|budola|vratina|kare|poli |spek|cajna|narezak|kosana|prsa"),
("kruh",r"kruh|pecivo|toast|tost|tortil|dvopek|krispi|kroas|croiss|burek|mlinci|lepinj|baget|baguet|kore|pizza pod|kifla|krafna|zeml|mrvice|krusne"),
("osnovno",r"brasno|bras |secer|sol\b|ulje|riza|tjest|tijesto|tj\.|tje\w*\.|spag|makar|fusil|rezanci|kvas|prasak za pec|krupica|palenta|griz|zob|pahulj|musli|muesli|granola|mlinci|njoki|gris|vanil|skrob|zelat|sjem|chia|datul|smokva|groz|suhe|brusn|kokos|mak |rogac|lazanj"),
("voce",r"jabuk|banan|naranc|limun|mandar|krusk|groz\w* (bij|crn|svj)|krumpir|luk |mrkva|cesnjak|tikvic|salata (ice|zel|ledena|glav|putar|matov|rukol|mix)|spinat svj|rajcica|avokad|kivi|celer|kupus|persin"),
]]
GRUPA = {"neprehrana":"neh","hrana":"hrana","food":"hrana","pakirana hrana i pice":"hrana","hladeno i smrznuto":"hrana","svjezi odjeli":"hrana","pice":"pice","pica":"pice","kozmetika":"higijena","sredstva za ciscenje":"ciscenje","toaletne potrepstine":"higijena","proizvodi za kucanstvo":"kuca"}
JESTIVO = {"mlijecno","kruh","meso","riba","voce","smrznuto","osnovno","konzerve","slatko","kava","pica","alkohol","djeca"}
NIJE = re.compile(r"plis|\btablet (moj|djec)|grijac|kristali za|jaja set|\bset\b.*(jaja|boj)|bojanje|\batlas|moj prvi|figuric|\bpje(s|z)|jaja (u boji|pvc|plas|stir|dekor)|boj\w* za jaja|\blego|igrack|lutk|puzzl|bojank|ribez|kalup|rezalic|philips|tefal|\bbalon|slikovn|biljezn|play doh|autic|vozilo|barbie|hot ?wheels|cigaret|duhan|glo stick|heets|\bnoz\b|posuda|zdjela|presa za|ljustac|kosaric|bokseric|zica|lampic|disney fig|dzezva|loncic|gumica|plastic mini|aparat za|toster|suskalic|poski|pribor za skol|nerf|squizi|casopis|magazin|set za igru|knjig|suncobran|carap|remington|braun|dekor|ukras|maska eva|zvucnik|mikrofon|stylpro|kostim|razdjeln|kutija za")
NEHRANA = {"ciscenje","kuca","higijena","ljubimci","djeca"}
def kategorija(names, votes):
    g = max(votes, key=votes.get) if votes else None
    def smije(k):
        if g in ("hrana","pice") and k in ("ciscenje","kuca","higijena"): return False
        if g in ("higijena","ciscenje","kuca","neh") and k not in NEHRANA: return False
        if g=="pice" and k not in ("alkohol","kava","pica","mlijecno","djeca"): return False
        return True
    if any(NIJE.search(asc(n)) for n in names[:3]): return OST
    txt = [re.sub(r"\s+"," ",asc(n)).strip() for n in names]
    br = defaultdict(int)
    for n in txt:
        for k,rx in GLAVA:
            if smije(k) and rx.search(n): br[k] += 1; break
    if br: return max(br, key=br.get)
    if g is None: return OST   # nijedan lanac ne kaže da je hrana, a ni naziv nije jasan
    for k,rx in R:
        if smije(k) and rx.search(" | ".join(txt[:3])): return k
    return {"pice":"pica","higijena":"higijena","ciscenje":"ciscenje"}.get(g,"ostalo")
MARKE = set("dukat vindija ledo kraš podravka franck zvijezda čepin gavrilović vegeta barilla milka nivea dove violeta nescafe jamnica jana ožujsko karlovačko vrbovec meggle dolcela kotanyi kandit lavazza lino zott president heinz knorr maggi argeta fructal juicy cedevita fanta sprite viro agragold diamant oetker giana calvo palmolive colgate kalodont sensodyne aquafresh ariel persil lenor somat finish fairy domestos cif ajax pampers hipp frutek perutnina cekin klara mlinar dorina kinder nutella nestle haribo pringles orbit badel heineken zdenka belje monini".split())
VELIKA = {}   # riječ → točan oblik marke (npr. kotanyi → Kotanyi), puni nauci_marke()
VEL = re.compile(r"^[a-zčćžšđ&'’.-]{2,}$")
VEZ = re.compile(r"[a-zčćžšđäöü]{3,}")
def nauci_marke(P):
    """riječi koje lanci u stupcu "marka" doista vode kao marku, da ih u svim nazivima pišemo velikim slovom"""
    svi, kao, lanci = Counter(), Counter(), defaultdict(set)
    for (c,_), (_, n, b, *_r) in P.items():
        m = set(re.findall(r"[^\W\d_]{3,}", b.lower())) if b else ()
        if not m: continue
        for x in set(re.findall(r"[^\W\d_]{3,}", n.lower())):
            svi[x] += 1
            if x in m: kao[x] += 1; lanci[x].add(c)
    for x,k in kao.items():
        if k >= 5 and len(lanci[x]) >= 2 and k >= .6*svi[x] and x not in OPCE: VELIKA[x] = x.capitalize()
    for x in MARKE: VELIKA.setdefault(x, x.capitalize())
OPCE = set("pekar pekara trgovina trgo tvornica polje podrumi dobro djeca družba drniška grafika farina fior dates live net must from being create boxes cases classics clase economic garden goose good home head hill humble lab late limonce meat mill mills model mlinovi mljekara moods moons nails najfiniji naturel ljuto one park proteini precious rainbow raw sabor secret selection simple solution sorbetto stock superfoods talking tail tangle techniques things toys trade tumble ulov vegetariana vinogradar west wet zlato zmajska znanje zone žito with accessoires among ego difeel dirt heaven heets monday mole proper protect respect spice every twin limun drugi celjske krem original sixty five three nutty mare mane manner pag plantaže proizvodi rekord lista bel dida die delicia due tim tom doh doo klein nice pure".split())
@lru_cache(None)
def uredi(n, br=""):
    n = re.sub(r"_\w{1,3}$","",n); n = re.sub(r"\s+"," ",n).strip(" .,-")
    if sum(c.isupper() for c in n) > sum(c.islower() for c in n):
        w = n.lower().split(" ")
        marka = {x for x in re.split(r"[^\wčćžšđ]+", br.lower()) if len(x)>2} - {"kom","proizvod","ostalo","trgovina","sir","mlijeko","kava"}
        n = " ".join([w[0].capitalize()]+[x.capitalize() if x.strip(".,") in marka or x.strip(".,") in MARKE else x for x in w[1:]])
    w = n.split(" ")
    n = " ".join([w[0][:1].upper()+w[0][1:]]+[VEZ.sub(lambda m: VELIKA.get(m[0], m[0]), x) if x.islower() else x for x in w[1:]])
    n = re.sub(r"(\d)\s*(kg|g|dag|ml|dl|cl)\b",r"\1 \2",n,flags=re.I); n = re.sub(r"(\d)\s*l\b",r"\1 l",n,flags=re.I)
    return re.sub(r"(\d)\.(\d)",r"\1,\2",n)
PRI = ["konzum","tommy","spar","kaufland","dm","bipa","plodine","trgovina-krk","gavranovic","studenac","stanic","ktc","ntl","bakmaz","ribola","trgocentar","boso","lidl","eurospin","jadranka_trgovina"]
KAT_I = {k:i for i,(k,_) in enumerate(KAT)}; KAT_I[OST] = -1
RX = [(v, re.compile(v[3]), re.compile(v[4]), re.compile(v[9]) if v[9] else None) for v in V]
KATM = {}
def kat_pamti(names, votes):
    k = (names, tuple(sorted(votes.items())))
    if k not in KATM: KATM[k] = kategorija(list(names), votes)
    return KATM[k]
def ucitaj(con, izv, tmp):
    """sve trgovine i tipične cijene po (županija, područje) u tablice tr i tip, podaci proizvoda u P"""
    P = {}; trg = defaultdict(list); br = Counter(); bez = []
    trgovine = {}; veze = defaultdict(Counter)
    for ch in izv:
        with zipfile.ZipFile(izv[ch][0]) as z:
            z.extract(f"{ch}/stores.csv", tmp)
        trgovine[ch] = con.execute(f"select store_id,address,city,zipcode from read_csv('{tmp}/{ch}/stores.csv',all_varchar=true,header=true)").fetchall()
        for _,_,city,zc in trgovine[ch]:
            if zc in POST:
                t = [y for y in NAS.get(kljuc(city),[]) if y[0] in POST[zc]]
                if t: veze[kljuc(city)][t[0][0]] += 1
    con.execute("create table tip(ch int,pid varchar,zup int,zona int,c double,akc boolean,ref double,udio double)")
    for ch,naziv in LANCI:
        if ch not in izv: print("NEMA", ch); continue
        red = []
        for sid,adr,city,zc in trgovine[ch]:
            if ch=="dm": continue
            m = smjesti(city, zc, veze)
            g = (city or "").strip()
            if g in GRAD and ((zc or "").startswith("51") or not zc and m and m[0]==0): m = (0, GRAD[g])
            if not m: bez.append((ch,city,adr)); continue
            red.append([sid,m[0],m[1]]); br[(CI[ch],*m)] += 1
            trg[m[0]].append([CI[ch], m[1], city, uredi(adr or "").title() if (adr or "").isupper() else (adr or ""), *polozaj(city, m[0])])
        with zipfile.ZipFile(izv[ch][0]) as z:
            for t in ("products","prices"): z.extract(f"{ch}/{t}.csv", tmp)
        d = f"{tmp}/{ch}"; rd = lambda t: f"read_csv('{d}/{t}.csv',all_varchar=true,header=true)"
        con.execute("create or replace table s(id varchar,zup int,zona int)")
        if ch=="dm": red = [[sid,-1,-1] for sid,*_ in trgovine[ch]]   # jedan cjenik za cijelu državu
        if not red: print("BEZ TRGOVINA", ch); continue
        con.executemany("insert into s values(?,?,?)", red)
        con.execute(f"""create or replace table pr as select distinct p.store_id,p.product_id pid,s.zup,s.zona,
            try_cast(price as double) pc,try_cast(special_price as double) sp,try_cast(anchor_price as double) an,try_cast(unit_price as double) up
            from {rd('prices')} p join s on s.id=p.store_id where coalesce(available,'1')<>'0' and try_cast(price as double) is not null""")
        con.execute("""create or replace table ci as select *,case when sp>0.02 then least(pc,sp) else pc end c,coalesce(sp,0)<>0 akc from pr""")
        con.execute("""insert into tip select ?,pid,zup,zona,c,akc,ref,sum(n) over w / b from (
              select ci.*,count(*) n from (select pid,zup,zona,c,akc,case when akc and pc>c*1.02 then pc when akc and coalesce(an,0)<>0 and an>c*1.02 then an end ref from ci where c>0.02) ci group by all)
            join (select zup,zona,count(*) b from s group by all) using(zup,zona)
            window w as (partition by pid,zup,zona)
            qualify row_number() over (partition by pid,zup,zona order by n desc,c,ref desc nulls last)=1""", [CI[ch]])
        poj = {r[0] for r in con.execute("select distinct pid from pr where abs(up-pc)<.006").fetchall()}
        for pid,bc,n,b,cat,un,q in con.execute(f"select product_id,barcode,name,brand,category,unit,quantity from {rd('products')} where product_id in (select pid from ci)").fetchall():
            bc = bc or ""; e = bc.lstrip("0") if re.fullmatch(r"\d{8,14}", bc) and not (bc.startswith("2") and len(bc)==13) else ""
            n = n or ""; an = asc(n); vv = []
            for vi,(v,ri,re_,rm) in enumerate(RX):
                if ch in ("dm","bipa") and v[2] not in ("higijena","kuca","ciscenje"): continue
                if not ri.search(an) or re_.search(an) or (rm and not rm.search(an)): continue
                k = kol_vrste(v, n, an, un, q, pid in poj)
                if k: vv.append((vi,k))
            P[(CI[ch],pid)] = (e, n, b or "", asc(cat or "").strip(), un, q, vv)
        for t in ("stores","products","prices"): os.remove(f"{d}/{t}.csv")
        print(ch, izv[ch][1], "trgovina", len(red), "proizvoda", con.execute("select count(distinct pid) from tip where ch=?",[CI[ch]]).fetchone()[0], flush=True)
    return P, trg, br, bez
def kol_vrste(v, n, an, un, q, poj):
    """količina pakiranja za vrstu v ili None"""
    vid,u,mn,mx = v[0],v[5],v[6],v[7]
    if u=="kom": k = komada(n,un,q)
    else:
        k,uu = kolicina(n,un,q)
        if uu != u and not (k and {uu,u}=={"kg","l"} and vid in ("jogurt","vrhnje","rajcica-pasirana","deterdzent-sude","sampon","pasta-zubi")): return None
        if k!=1 and poj and re.search(r"\bcca|\bca\.", an): k = 1.0   # rinfuza: cijena je već po kg
    return k if k and mn<=k<=mx else None
def zupanija(con, zi, P, trg, br, izv, dst):
    slug,naziv,_,podr = ZUP[zi]
    # područja bez ijedne trgovine ne prikazujemo
    stara = [j for j in range(len(podr)) if any(br[(c,zi,j)] for c in range(len(LANCI)))]
    nova = {j:i for i,j in enumerate(stara)}; NZ = len(stara)
    b = lambda c,z: 1 if LANCI[c][0]=="dm" and "dm" in izv else br[(c,zi,stara[z])]
    tip = defaultdict(dict)
    for c,pid,z,x,a,ref,ud in con.execute("select ch,pid,zona,c,akc,ref,udio from tip where zup=?",[zi]).fetchall(): tip[(c,pid)][nova[z]] = (x,a,ref,ud)
    for c,pid,x,a,ref in con.execute("select ch,pid,c,akc,ref from tip where zup=-1").fetchall(): tip[(c,pid)] = {z:(x,a,ref,1) for z in range(NZ)}
    # --- isti proizvodi po barkodu
    ean = defaultdict(dict)
    for (c,pid),zz in tip.items():
        p = P.get((c,pid))
        if not p or not p[0]: continue
        o = ean[p[0]]
        if c in o and (len(tip[(c,o[c])]),o[c]) >= (len(zz),pid): continue
        o[c] = pid
    pri = [CI[k] for k in PRI]; jaki = {CI["kaufland"],CI["eurospin"]}; pro = []; odb = 0
    for e,chs in ean.items():
        if len(chs) < 3: continue
        sr = {c:stat.median([x[0] for x in tip[(c,p)].values()]) for c,p in chs.items()}; med = stat.median(sr.values())
        ok = {c:p for c,p in chs.items() if med/2.6 <= sr[c] <= med*2.6}
        odb += len(chs)-len(ok)
        if len(ok) < 3: continue
        votes = defaultdict(int); red = [c for c in pri if c in ok]
        for c in ok:
            g = GRUPA.get(P[(c,ok[c])][3])
            if g: votes[g] += 3 if c in jaki else 1
        k = KAT_I[kat_pamti(tuple(P[(c,ok[c])][1] for c in red[:6]), votes)]
        if k < 0: continue   # igračke, papirnica, cigarete i sl.
        pp = P[(red[0],ok[red[0]])]
        kol = [kolicina(P[(c,p)][1],P[(c,p)][4],P[(c,p)][5]) for c,p in ok.items()]
        kol = [x for x in kol if x[0]]; kq = max(sorted(set(kol)), key=kol.count) if kol else (None,None)
        if kq[0] and kol.count(kq) < max(2, len(kol)*.4): kq = (None,None)
        cij = {}; akc = {}
        for c in sorted(ok):
            zz = tip[(c,ok[c])]; v = {zz[z][0] if z in zz else None for z in range(NZ) if b(c,z)}
            cij[c] = v.pop() if len(v)==1 else [zz[z][0] if z in zz else None for z in range(NZ)]
            a = [x for x in zz.values() if x[1]]
            if len(a)*2 > len(zz): akc[c] = max(x[2] or 0 for x in a) or 0
        pro.append([e, uredi(pp[1],pp[2]), k, kq[0], kq[1], cij, akc])
    pro.sort(key=lambda p:(-len(p[5]), p[1], p[0]))
    # --- osnovne namirnice po vrsti
    kand = defaultdict(list); vr = []
    for (c,pid) in tip:
        for vi,q in (P.get((c,pid)) or ((),)*7)[6]: kand[vi].append((c,pid,q))
    for vi,v in enumerate(V):
        svi = [x[0]/q for c,p,q in kand[vi] for x in tip[(c,p)].values()]
        po = {z:{} for z in range(NZ)}
        if svi:
            med = stat.median(svi)
            for z in range(NZ):
                red = defaultdict(list)
                for c,p,q in kand[vi]:
                    x = tip[(c,p)].get(z)
                    if not x or x[3] < .34 or not med/3.2 <= x[0]/q <= med*3: continue
                    red[c].append([round(x[0]/q,3), uredi(P[(c,p)][1],P[(c,p)][2]), x[0], q, 1 if x[1] else 0, x[2] or 0])
                for c,l in sorted(red.items()):
                    vid_, top = set(), []
                    for x in sorted(l):
                        if x[1] not in vid_: vid_.add(x[1]); top.append(x)
                    po[z][c] = top[:3]
        vr.append([v[0],v[1],KAT_I[v[2]],v[5],v[8],po])
    meta = dict(datum=DATUM, mjesta=mjesta(zi), datumi=[izv[k][1] if k in izv else None for k,_ in LANCI], lanci=[n for _,n in LANCI], zupanija=naziv, zone=[podr[j][0] for j in stara], kategorije=[n for _,n in KAT],
        trgovine=sorted([c,nova[z],g,a,la,lo] for c,z,g,a,la,lo in trg[zi]), imaZona=[[bool(b(c,z)) for z in range(NZ)] for c in range(len(LANCI))])
    os.makedirs(f"{dst}/{slug}", exist_ok=True)
    J = lambda x: json.dumps(x,ensure_ascii=False,separators=(",",":"))
    for n,o in (("meta",meta),("proizvodi",pro),("vrste",vr)):
        with open(f"{dst}/{slug}/{n}.json","w",encoding="utf-8") as h: h.write(J(o) if n=="meta" else "[\n"+",\n".join(map(J,o))+"\n]\n")
    print(f"{slug}: trgovina {len(trg[zi])}, područja {NZ}, proizvoda {len(pro)}, odbačeno cijena {odb}, vrsta {sum(1 for v in vr if any(v[5].values()))}", flush=True)
    return [slug, naziv, len(trg[zi])]
def main():
    izv = izvori()
    if not any(d == DATUM for _,d in izv.values()): sys.exit("nema novih cijena za " + DATUM)
    tmp = tempfile.mkdtemp(); con = duckdb.connect(f"{tmp}/r.db"); con.execute("set preserve_insertion_order=false")
    P, trg, br, bez = ucitaj(con, izv, tmp)
    print("nesmješteno trgovina", len(bez), dict(Counter(x[0] for x in bez)))
    nauci_marke(P); uredi.cache_clear(); print("marke", len(VELIKA))
    popis = [zupanija(con, i, P, trg, br, izv, OUT) for i in range(len(ZUP))]
    with open(f"{OUT}/zupanije.json","w",encoding="utf-8") as h: json.dump(dict(datum=DATUM,zupanije=popis),h,ensure_ascii=False,separators=(",",":"))
if GLAVNI: main()
