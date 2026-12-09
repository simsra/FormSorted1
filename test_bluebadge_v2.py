"""Blue Badge application pack v2 (BB_V2=1). DEV server started with BB_V2=1 [BB_PRICE=..]: python test_bluebadge_v2.py URL [expected_price]"""
import sys, re, io, os, subprocess, urllib.request, urllib.parse, json
B=sys.argv[1]; PRICE=sys.argv[2] if len(sys.argv)>2 else "39"
# ---- config: price switch (fresh interpreters, so env is read at import)
def cfg(env): return subprocess.check_output([sys.executable,"-c","import forms,bluebadge as b;print(b.SOLO_TIER,list(forms.FORMS['bb']['tiers']),forms.tier_info('bb',b.SOLO_TIER)[1],sorted(forms.FORMS['bb']['hidden_tiers']))"],env={**os.environ,**env},text=True).split("\n")[0]
assert cfg({"BB_V2":"0","BB_PRICE":"49"}).startswith("29 ['29', '15'] 2900"), cfg({"BB_V2":"0"})    # flag off: live product unchanged
assert cfg({"BB_V2":"1","BB_PRICE":""}).startswith("39 ['39', '15'] 3900 ['29', '49']")
assert cfg({"BB_V2":"1","BB_PRICE":"49"}).startswith("49 ['49', '15'] 4900")
assert cfg({"BB_V2":"1","BB_PRICE":"29"}).startswith("29 ['29', '15'] 2900")
assert cfg({"BB_V2":"1","BB_PRICE":"99"}).startswith("39 ")   # anything else falls back to £39
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
op=urllib.request.build_opener(NR)
def req(p,data=None):
    r=urllib.request.Request(B+p,urllib.parse.urlencode(data,doseq=True).encode() if data is not None else None)
    try: return op.open(r)
    except urllib.error.HTTPError as e: return e
body=lambda p: req(p).read().decode(); loc=lambda r: r.headers["location"]
G=f"£{PRICE}"
def clean(h,apply_ok=False):
    main=h.split("<footer")[0]; low=re.sub(r"<[^>]+>"," ",main).lower()
    for bad in (r"\bstripe\b",r"\bai\b",r"\bgemini\b",r"\bgoogle\b",r"\bclaude\b",r"\banthropic\b",r"\bmodel\b","we claim","we submit","we apply","eligible","guarantee","you will get","our team","an adviser","a real person","reviewed by"):
        assert not re.search(bad,low), bad
    links=set(re.findall(r'href="?(https?://[^" >]+)',h))-{"https://formsorted.com/privacy.html","https://formsorted.com/terms.html"}
    assert links <= ({"https://www.gov.uk/apply-blue-badge"} if apply_ok else set()), links
    import html as _h; u=_h.unescape(h); assert "online form-filling service" in u and "isn't medical or legal advice" in u
h=body("/?form=bb"); clean(h); assert G in h and "Start my pack" in h and "free preview" in h
tok=loc(req("/checkout",{"form":"bb","tier":"29"})).split("/")[-1]      # an old £29 link lands on today's price
assert req("/checkout",{"form":"bb","tier":"15"}).status==400
import app as A
assert A.get(tok)["tier"]==PRICE
req(f"/consent/{tok}",{"health":"on","truth":"on"}); assert loc(req(f"/start/{tok}"))==f"/bb/{tok}"
f=body(f"/bb/{tok}"); clean(f)
# every list (chips) has "Something else", except the 2-choice "who is it for"
for fs in re.findall(r"<fieldset class=iq>.*?</fieldset>",f,re.S):
    if "class=chips" in fs and 'name="who"' not in fs: assert "Something else" in fs, fs[:120]
assert f.count("<legend>")==len(set(re.findall(r"<legend>(.*?)</legend>",f))), "same question twice"
for u in (f"/bb/{tok}/documents",f"/bb/{tok}/file/blue-badge-pack.pdf"): assert req(u).status==402, u
WORDS="Last week I parked in the disabled bay at Tesco and still had to stop twice before the door. My hips burned for the rest of the day."
case={"who":"other","name":"Margaret","conds":"Osteoarthritis in both hips, COPD","since":"3p","meds":"Co-codamol, two inhalers, physio exercises","pros":["GP","Physiotherapist"],
      "dist":"20_50","time":"x","time_x":"About 3 minutes with two stops","speed":"vslow","eff":["pain","breath","unsteady"],"rec":"hours","fallsf":"month",
      "aids":["stick","arm"],"bad":"most","hidden":["panic"],"hfreq":"some","cope":["someone","rests"],"limits":["shops","gp","carpark"],"limits_xon":"1","limits_x":"Church on Sundays",
      "words":WORDS,"docs":["pip","meds","hosp","photo"]}
assert loc(req(f"/bb/{tok}",case))==f"/preview/{tok}"
d=json.loads(A.get(tok)["intake"]); assert d["v"]==2 and d["time"]=="x" and d["else"]["time"]=="About 3 minutes with two stops" and d["else"]["limits"]=="Church on Sundays"
pv=body(f"/preview/{tok}"); clean(pv)
assert "Here's what your pack will say" in pv and f"Pay {G} and get my pack" in pv and "discount code" in pv and "Your answers cover" in pv
assert WORDS not in pv and "Co-codamol, two inhalers" not in pv and "burned" not in pv     # nothing usable before payment
assert req(f"/bb/{tok}/file/blue-badge-pack.pdf").status==402
assert loc(req(f"/pay/{tok}",{"waive":"on"}))==f"/start/{tok}"; assert loc(req(f"/start/{tok}"))==f"/bb/{tok}/documents"
dc=body(f"/bb/{tok}/documents"); clean(dc); assert "Confirm my answers" in dc and WORDS in dc and "Download PDF" not in dc
assert loc(req(f"/bb/{tok}/file/blue-badge-pack.pdf")).endswith("/documents#pack")    # confirm first
secs=re.findall(r'name=s_(\d+) value="([^"]*)"',dc); ix={s:i for i,s in secs}
data={f"s_{i}":s for i,s in secs}; data.update({f"e_{i}":re.search(rf'<textarea id=e_{i} name=e_{i}[^>]*>(.*?)</textarea>',dc,re.S).group(1).replace("&#x27;","'").replace("&quot;",'"').replace("&amp;","&") for i,_ in secs})
k=ix["Treatments and medicines"]; data[f"e_{k}"]="Co-codamol four times a day, two inhalers, and physio exercises at home."
req(f"/bb/{tok}/check",{**data,"act":"confirm"})                      # no tick: not confirmed
assert not json.loads(A.get(tok)["intake"]).get("confirmed_at")
req(f"/bb/{tok}/check",{**data,"act":"confirm","truth":"1"})
d=json.loads(A.get(tok)["intake"]); assert d.get("confirmed_at") and list(d["edits"])==["Treatments and medicines"], d.get("edits")
dc=body(f"/bb/{tok}/documents"); clean(dc,apply_ok=True); assert "Download PDF" in dc and "Copy" in dc
r=req(f"/bb/{tok}/file/blue-badge-pack.pdf"); pdf=r.read(); assert r.status==200 and pdf[:4]==b"%PDF"
from pypdf import PdfReader
tx=" ".join(" ".join(p.extract_text().split()) for p in PdfReader(io.BytesIO(pdf)).pages)
for must in ("Co-codamol four times a day","Osteoarthritis in both hips","20 to 50 metres","About 3 minutes with two stops","much more slowly","church on Sundays","What councils look at","gov.uk/apply-blue-badge","isn't medical or legal advice","Margaret"):
    assert must.lower() in tx.lower(), must
low=tx.lower()
for bad in (r"\bstripe\b",r"\bai\b",r"\bgemini\b",r"\bgoogle\b",r"\bclaude\b",r"\banthropic\b",r"\bmodel\b"): assert not re.search(bad,low), bad
open(os.environ.get("BB_PDF_OUT","/tmp/bb-pack-test.pdf"),"wb").write(pdf)
lt=req(f"/bb/{tok}/letter",{"decision_date":"2026-11-20","reason":"You can walk more than 80 metres."}).read().decode()
assert "20 November 2026" in lt and "Co-codamol four times a day" in lt
print("bluebadge v2 ok", PRICE)
