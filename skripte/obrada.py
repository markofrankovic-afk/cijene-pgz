#!/usr/bin/env python3
"""Iz dnevne arhive cijene.dev izdvaja cijene za Primorsko-goransku županiju.
Upotreba: python3 obrada.py izlazna_mapa GGGG-MM-DD [mapa_s_arhivama]
Ako neki lanac tog dana nije objavio cjenik (praznik, kašnjenje), uzima se njegov zadnji, najviše 7 dana star."""
import sys, os, re, json, zipfile, tempfile, statistics as stat, unicodedata, subprocess, datetime
from collections import defaultdict
import duckdb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vrste import V
OUT, DATUM = sys.argv[1:3]
ARH = sys.argv[3] if len(sys.argv) > 3 else tempfile.mkdtemp()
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
 ("trgovina-krk","Trgovina Krk"),("gavranovic","Gavranović"),("jadranka_trgovina","Jadranka"),("stanic","Diskont Stanić"),("dm","dm"),("bipa","Bipa")]
CI = {k:i for i,(k,_) in enumerate(LANCI)}
ZONE = [("rijeka","Rijeka i okolica","Rijeka|Viškovo|Kastav|Matulji|Kostrena|Čavle|Kukuljanovo|Bakar|Škrljevo|Marinići|Opatija|Lovran|Ičići|Volosko|Jurdani|Rubeši|Pobri|Rukavac|Veprinac|Mošćenička Draga|Dražice|Cernik|Klana|Šapjane|Krasica|Hreljin|Zlobin|Kraljevica|Bakarac|Šmrika|Podhum|Jelenje|Praputnjak"),
 ("gorski-kotar","Gorski kotar","Delnice|Fužine|Benkovac Fužinski|Lokve|Lič|Vrata|Mrkopalj|Ravna Gora|Skrad|Brod Moravice|Vrbovsko|Moravice|Gomirje|Lukovdol|Severin na Kupi|Čabar|Tršće|Gerovo|Prezid"),
 ("crikvenica","Crikvenica i Vinodol","Crikvenica|Selce|Dramalj|Jadranovo|Novi Vinodolski|Klenovica|Bribir|Grižane|Tribalj|Triblje|Drivenik"),
 ("krk","Otok Krk","Krk|Malinska|Omišalj|Njivice|Punat|Baška|Draga Bašćanska|Stara Baška|Vrbnik|Dobrinj|Šilo|Kornić|Pinezići"),
 ("cres-losinj","Cres i Lošinj","Cres|Mali Lošinj|Veli Lošinj|Nerezine|Ćunski|Belej|Osor|Martinšćica|Punta Križa"),
 ("rab","Otok Rab","Rab|Banjol|Barbat|Kampor|Lopar|Supetarska Draga|Palit|Mundanije")]
GRAD = {g:i for i,(_,_,s) in enumerate(ZONE) for g in s.split("|")}
KAT = [("mlijecno","Mliječno i jaja"),("kruh","Kruh i pekara"),("meso","Meso i suhomesnato"),("riba","Riba"),("voce","Voće i povrće"),("smrznuto","Smrznuto i sladoled"),("osnovno","Osnovne namirnice"),("konzerve","Konzerve, umaci, začini"),
 ("slatko","Slatko i grickalice"),("kava","Kava i čaj"),("pica","Pića"),("alkohol","Pivo, vino, žestoko"),("djeca","Za bebe"),("ciscenje","Čišćenje i pranje"),("kuca","Papir i kućanstvo"),("higijena","Higijena i kozmetika"),("ljubimci","Kućni ljubimci")]
OST = "ostalo"
def asc(s): return "".join(ch for ch in unicodedata.normalize("NFD", s.lower().replace("đ","d")) if not unicodedata.combining(ch))
NUM = r"(\d+(?:[.,]\d+)?)"
UN = {"kg":("kg",1),"g":("kg",.001),"gr":("kg",.001),"dag":("kg",.01),"l":("l",1),"lit":("l",1),"lt":("l",1),"ml":("l",.001),"dl":("l",.1),"cl":("l",.01)}
def f(x):
    x = str(x).strip(); x = "0"+x if x[:1] in ",." else x
    return float(x.replace(",","."))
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
VEL = re.compile(r"^[a-zčćžšđ&'’.-]{2,}$")
def uredi(n, br=""):
    n = re.sub(r"_\w{1,3}$","",n); n = re.sub(r"\s+"," ",n).strip(" .,-")
    if sum(c.isupper() for c in n) > sum(c.islower() for c in n):
        w = n.lower().split(" ")
        marka = {x for x in re.split(r"[^\wčćžšđ]+", br.lower()) if len(x)>2} - {"kom","proizvod","ostalo","trgovina","sir","mlijeko","kava"}
        n = " ".join([w[0].capitalize()]+[x.capitalize() if x.strip(".,") in marka or x.strip(".,") in MARKE else x for x in w[1:]])
    n = re.sub(r"(\d)\s*(kg|g|dag|ml|dl|cl)\b",r"\1 \2",n,flags=re.I); n = re.sub(r"(\d)\s*l\b",r"\1 l",n,flags=re.I)
    return re.sub(r"(\d)\.(\d)",r"\1,\2",n)
def main():
    con = duckdb.connect(); con.execute("set preserve_insertion_order=false")
    tmp = tempfile.mkdtemp()
    P = {}      # (lanac, sifra) -> podaci proizvoda
    CENE = defaultdict(lambda: defaultdict(list))  # (lanac,sifra) -> zona -> [(cijena, akcija, bazna)]
    trg = []; brzona = defaultdict(int)
    izv = izvori()
    if not any(d == DATUM for _,d in izv.values()): sys.exit("nema novih cijena za " + DATUM)
    if True:
        for ch,naziv in LANCI:
            if ch not in izv: print("NEMA", ch); continue
            with zipfile.ZipFile(izv[ch][0]) as z:
                for t in ("stores","products","prices"): z.extract(f"{ch}/{t}.csv", tmp)
            d = f"{tmp}/{ch}"
            rd = lambda t: f"read_csv('{d}/{t}.csv',all_varchar=true,header=true)"
            zs = {}
            for sid,typ,adr,city,zc in con.execute(f"select store_id,type,address,city,zipcode from {rd('stores')}").fetchall():
                if ch=="dm": zs[sid] = -1; continue
                if zc and not zc.startswith("51"): continue
                zi = GRAD.get((city or "").strip())
                if zi is None:
                    if zc: print("nepoznato mjesto", ch, city, zc)
                    continue
                if not zc and city=="Bribir" and ch not in("gavranovic",): continue
                zs[sid] = zi; brzona[(CI[ch],zi)] += 1
                trg.append([CI[ch], zi, city, uredi(adr or "").title() if (adr or "").isupper() else (adr or "")])
            if not zs: print("BEZ TRGOVINA", ch); continue
            con.execute("create or replace table s(id varchar)"); con.executemany("insert into s values(?)", [[k] for k in zs])
            con.execute(f"create or replace table pr as select distinct p.* from {rd('prices')} p join s on s.id=p.store_id")
            for pid,bc,n,br,cat,un,q in con.execute(f"select product_id,barcode,name,brand,category,unit,quantity from {rd('products')} where product_id in (select product_id from pr)").fetchall():
                P[(ch,pid)] = dict(bc=bc or "", n=n or "", br=br or "", cat=cat or "", un=un, q=q)
            for sid,pid,pc,sp,an,av,up in con.execute("select store_id,product_id,try_cast(price as double),try_cast(special_price as double),try_cast(anchor_price as double),available,try_cast(unit_price as double) from pr").fetchall():
                if av=="0" or pc is None: continue
                c = min(pc, sp) if sp and sp>0.02 else pc
                if c <= 0.02: continue
                ref = pc if sp and pc>c*1.02 else (an if sp and an and an>c*1.02 else None)
                if up and abs(up-pc)<.006: P[(ch,pid)]['poj'] = True
                zz = range(len(ZONE)) if zs[sid]==-1 else (zs[sid],)
                for zi in zz: CENE[(ch,pid)][zi].append((c, bool(sp), ref))
            for t in ("stores","products","prices"): os.remove(f"{d}/{t}.csv")
            print(ch, izv[ch][1], "trgovina", len(zs), "proizvoda", sum(1 for k in CENE if k[0]==ch))
    if "dm" in izv:
        for zi in range(len(ZONE)): brzona[(CI["dm"],zi)] = 1
    # tipična cijena u zoni = ona koju ima najviše trgovina
    tip = {}
    for k,zz in CENE.items():
        o = {}
        for zi,l in zz.items():
            br = defaultdict(int)
            for x in l: br[x] += 1
            naj = max(br, key=lambda x:(br[x],-x[0])); o[zi] = (*naj, len(l)/max(1,brzona[(CI[k[0]],zi)]))
        tip[k] = o
    # --- isti proizvodi po barkodu
    ean = defaultdict(dict)
    for (ch,pid),zz in tip.items():
        p = P.get((ch,pid));
        if not p: continue
        b = p["bc"]
        if not re.fullmatch(r"\d{8,14}", b) or b.startswith("2") and len(b)==13: continue
        b = b.lstrip("0")
        if ch in ean[b] and len(tip[(ch,ean[b][ch])])>=len(zz): continue
        ean[b][ch] = pid
    RED = ["kaufland","dm","konzum","tommy","spar","bipa","plodine","lidl","eurospin","studenac","trgovina-krk","gavranovic","stanic","jadranka_trgovina"]
    PRI = ["konzum","tommy","spar","kaufland","dm","bipa","plodine","trgovina-krk","gavranovic","studenac","stanic","lidl","eurospin","jadranka_trgovina"]
    kat_i = {k:i for i,(k,_) in enumerate(KAT)}; kat_i[OST] = -1; pro = []; odb = 0
    for b,chs in ean.items():
        if len(chs) < 3: continue
        med = stat.median([stat.median([x[0] for x in tip[(c,p)].values()]) for c,p in chs.items()])
        ok = {c:p for c,p in chs.items() if med/2.6 <= stat.median([x[0] for x in tip[(c,p)].values()]) <= med*2.6}
        odb += len(chs)-len(ok)
        if len(ok) < 3: continue
        votes = defaultdict(int)
        for c,p in ok.items():
            g = GRUPA.get(asc(P[(c,p)]["cat"]).strip())
            if g: votes[g] += 3 if c in ("kaufland","eurospin") else 1
        k = kategorija([P[(c,ok[c])]["n"] for c in PRI if c in ok][:6], votes)
        glavni = next(c for c in PRI if c in ok); pp = P[(glavni,ok[glavni])]
        kol = [kolicina(P[(c,p)]["n"],P[(c,p)]["un"],P[(c,p)]["q"]) for c,p in ok.items()]
        kol = [x for x in kol if x[0]]; kq = max(set(kol), key=kol.count) if kol else (None,None)
        if kq[0] and kol.count(kq) < max(2, len(kol)*.4): kq = (None,None)
        cij = {}; akc = {}
        for c,p in ok.items():
            zz = tip[(c,p)]; ima = [zi for zi in range(len(ZONE)) if brzona[(CI[c],zi)]]
            v = {zz[zi][0] if zi in zz else None for zi in ima}
            cij[CI[c]] = v.pop() if len(v)==1 else [zz[zi][0] if zi in zz else None for zi in range(len(ZONE))]
            a = [x for x in zz.values() if x[1]]
            if len(a)*2 > len(zz): akc[CI[c]] = max([x[2] or 0 for x in a]) or 0
        brend = pp["br"]
        pro.append([b, uredi(pp["n"], pp["br"]), kat_i[k], kq[0], kq[1], cij, akc])
    # igračke, papirnica, cigarete i sl. ne idu u aplikaciju; poredaj po zastupljenosti
    pro = [p for p in pro if p[2]!=kat_i["ostalo"]]
    pro.sort(key=lambda p:(-len(p[5]), p[1]))
    # --- osnovne namirnice po vrsti
    vr = []
    an = [(k, asc(P[k]["n"])) for k in tip if k in P]
    for vid,vn,vk,inc,exc,u,mn,mx,qq,must in V:
        ri,re_,rm = re.compile(inc), re.compile(exc), re.compile(must) if must else None
        kand = []
        for (ch,pid),n in an:
            if ch in ("dm","bipa") and vk not in ("higijena","kuca","ciscenje"): continue
            if not ri.search(n) or re_.search(n) or (rm and not rm.search(n)): continue
            p = P[(ch,pid)]
            if u=="kom": q = komada(p["n"],p["un"],p["q"]); 
            else:
                q,uu = kolicina(p["n"],p["un"],p["q"])
                if uu != u:
                    if q and {uu,u}=={"kg","l"} and vid in ("jogurt","vrhnje","rajcica-pasirana","deterdzent-sude","sampon","pasta-zubi"): pass
                    else: continue
                if q!=1 and p.get("poj") and re.search(r"\bcca|\bca\.", n): q = 1.0   # rinfuza: cijena je već po kg
            if not q or not mn<=q<=mx: continue
            kand.append((ch,pid,q))
        svi = [tip[(c,p)][zi][0]/q for c,p,q in kand for zi in tip[(c,p)]]
        if not svi: print("PRAZNO", vid); continue
        med = stat.median(svi); po = {}
        for zi in range(len(ZONE)):
            red = {}
            for c,p,q in kand:
                x = tip[(c,p)].get(zi)
                if not x or x[3] < .34 or not med/3.2 <= x[0]/q <= med*3: continue
                red.setdefault(CI[c],[]).append([round(x[0]/q,3), uredi(P[(c,p)]["n"], P[(c,p)]["br"]), x[0], q, 1 if x[1] else 0, x[2] or 0])
            po[zi] = {}
            for c,l in red.items():
                vid_, top = set(), []
                for x in sorted(l):
                    if x[1] not in vid_: vid_.add(x[1]); top.append(x)
                po[zi][c] = top[:3]
        vr.append([vid,vn,kat_i[vk],u,qq,po])
    DAT = os.path.join(OUT); os.makedirs(DAT, exist_ok=True)
    meta = dict(datum=DATUM, datumi=[izv[k][1] if k in izv else None for k,_ in LANCI], lanci=[n for _,n in LANCI], zone=[n for _,n,_ in ZONE], kategorije=[n for _,n in KAT], trgovine=sorted(trg), imaZona=[[bool(brzona[(c,z)]) for z in range(len(ZONE))] for c in range(len(LANCI))])
    for n,o in (("meta",meta),("proizvodi",pro),("vrste",vr)):
        with open(f"{DAT}/{n}.json","w",encoding="utf-8") as h: h.write(json.dumps(o,ensure_ascii=False,separators=(",",":")) if n=="meta" else "[\n"+",\n".join(json.dumps(x,ensure_ascii=False,separators=(",",":")) for x in o)+"\n]\n")
    print("proizvoda",len(pro),"odbačeno cijena",odb,"vrsta",len(vr))
main()
