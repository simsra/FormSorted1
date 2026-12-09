"""Blue Badge answers: taps -> answers to paste into the online Blue Badge application (grouped by its sections),
a hidden-disability write-up, a document checklist and, if refused, a letter asking the council to look again.
Sold as a £15 add-on to a paid AA / DLA / PIP order (prefilled from that order, no re-asking) or £29 on its own.
Text is built only from what the customer tapped or typed (no drafting model), so nothing is added that they didn't say.
Rules: pay at the end; nothing usable before payment; no outbound links; never imply eligibility or council affiliation;
the customer applies themselves; we are an online form-filling service."""
import re, html, json, datetime, os
esc=lambda s: html.escape(str(s or ""),quote=True)
ADDON_TIER = "15"
# Blue Badge pack v2 (Dec 2026, test copy for Simon's approval): BB_V2=1 turns on the grouped questions, free preview,
# on-screen check-and-confirm and the PDF pack. BB_PRICE picks the one-off price for the price test: 29, 39 or 49 (default 39).
# Unset (as live today) = the £29 answers product exactly as before.
V2=os.getenv("BB_V2","0")=="1"
PRICES=("29","39","49")
SOLO_TIER=(os.getenv("BB_PRICE","39").strip() if os.getenv("BB_PRICE","39").strip() in PRICES else "39") if V2 else "29"
PARENT_FORMS=("aa","dla","pip")
NOT_ELIG=("We can't tell you whether a badge will be issued. Your council decides. "
          "FormSorted is an online form-filling service, not part of any council, DWP or GOV.UK. You apply yourself."+(" This isn't medical or legal advice." if V2 else ""))
DIST=[("none","Can't walk at all"),("lt20","Under 20 metres"),("20_50","20 to 50 metres"),("50_100","50 to 100 metres"),("100p","More than 100 metres"),("ns","Not sure")]
TIME=[("lt1","Under 1 minute"),("1_5","1 to 5 minutes"),("5_10","5 to 10 minutes"),("10p","Over 10 minutes"),("ns","Not sure")]
EFFECTS=[("pain","Pain"),("breath","Breathlessness"),("tired","Exhaustion"),("dizzy","Dizziness"),("unsteady","Unsteady or loses balance"),("falls","Falls")]
AIDS=[("stick","Walking stick"),("crutches","Crutches"),("frame","Walking frame"),("wheelchair","Wheelchair"),("scooter","Mobility scooter"),("arm","Someone's arm"),("none","No aids")]
RECOVER=[("lt10","Under 10 minutes"),("10_60","10 minutes to an hour"),("hours","Hours"),("nextday","Until the next day"),("ns","Not sure")]
HIDDEN=[("panic","Panic or severe anxiety in traffic, car parks or crowds"),("danger","No sense of danger near roads"),("runs","Runs off or bolts"),
        ("melt","Meltdowns or intense distress on journeys"),("lost","Gets lost or confused"),("toilet","Needs a toilet quickly"),("freeze","Freezes or refuses to move")]
HFREQ=[("every","Every journey"),("most","Most journeys"),("some","Some journeys"),("rarely","Rarely")]
PROS=[("GP","GP"),("Consultant","Consultant"),("Physiotherapist","Physiotherapist"),("Occupational therapist","Occupational therapist"),("Nurse","Nurse"),("Mental health team","Mental health team"),("Social worker","Social worker")]
DOCS=[("pip","PIP award letter"),("dla","DLA award letter"),("aa","Attendance Allowance letter"),("meds","Repeat prescription list"),("hosp","Hospital or consultant letters"),
      ("ot","Occupational therapist or physio report"),("ehcp","EHCP or school report"),("photo","Recent passport-style photo"),("id","Proof of identity"),("addr","Proof of address (last 3 months)")]
T=lambda opts:dict(opts)
# ---- v2 lists (BB_V2=1). Every list also offers "Something else". Distance bands follow the DfT guidance points (30 and 80 metres sit inside them).
DIST2=[("none","Can't walk at all"),("lt20","Under 20 metres"),("20_50","20 to 50 metres"),("50_80","50 to 80 metres"),("80p","More than 80 metres"),("ns","Not sure")]
DIST_ALL=DIST+[x for x in DIST2 if x not in DIST]   # labels for both question sets
SINCE=[("lt1","Under a year"),("1_3","1 to 3 years"),("3p","More than 3 years"),("birth","Since birth")]
SPEED=[("vslow","Much more slowly than most people"),("slow","A bit more slowly than most people"),("same","About the same speed"),("ns","Not sure")]
BAD=[("all","Every day is like this"),("most","Most days (4 or more a week)"),("some","Some days (1 to 3 a week)"),("varies","It changes a lot")]
FALLSF=[("week","Every week"),("month","Every month"),("rare","A few times a year"),("never","Never")]
COPE=[("someone","Someone comes with me"),("quiet","I only go out at quiet times"),("plan","I plan routes to avoid crowds or long walks"),("rests","I stop to rest often"),("avoid","I avoid going out"),("taxi","I use taxis or lifts to the door")]
LIMITS=[("shops","Shopping"),("gp","Getting to medical appointments"),("family","Seeing family or friends"),("work","Work, college or school"),("carpark","Getting from a car park to the door"),("transport","Using buses or trains")]
def _chk(n,v,t,on): return f'<label class=chip><input type=checkbox name="{n}" value="{esc(v)}" {"checked" if on else ""}><span>{esc(t)}</span></label>'
def _rad(n,v,t,cur): return f'<label class=chip><input type=radio name="{n}" value="{esc(v)}" {"checked" if cur==v else ""}><span>{esc(t)}</span></label>'
def _else(n,txt): return f'<span class=else><label class=chip><input type=checkbox name="{n}_xon" value=1 {"checked" if txt else ""}><span>Something else</span></label><input class=elsebox name="{n}_x" value="{esc(txt)}" maxlength=200 placeholder="Tell us briefly" aria-label="Something else: tell us briefly"></span>'
def checks(n,opts,cur,x=""): return "<div class=chips>"+"".join(_chk(n,v,t,v in (cur or [])) for v,t in opts)+_else(n,x)+"</div>"
def radios(n,opts,cur,x=None):
    """x is not None (v2): a 'Something else' choice with a short text box, so every list has one."""
    if x is None: return "<div class=chips>"+"".join(_rad(n,v,t,cur) for v,t in opts)+"</div>"
    return ("<div class=chips>"+"".join(_rad(n,v,t,cur) for v,t in opts)+f'<span class=else><label class=chip><input type=radio name="{n}" value="x" {"checked" if cur=="x" else ""}><span>Something else</span></label>'
            f'<input class=elsebox name="{n}_x" value="{esc(x)}" maxlength=200 placeholder="Tell us briefly" aria-label="Something else: tell us briefly"></span></div>')
def q(label,inner,hint=""): return f'<fieldset class=iq><legend>{esc(label)}</legend>{f"<p class=hint>{esc(hint)}</p>" if hint else ""}{inner}</fieldset>'
def nm(d): return (d.get("name") or "").strip() or ("you" if d.get("who","me")=="me" else "them")

def prefill(form,I):
    """Reuse what the customer already told us on their AA / DLA / PIP order. Only taps they made; nothing inferred beyond a direct mapping."""
    I=I or {}; R=I.get("rows") or {}; c=lambda rid:(R.get(rid) or {}).get("c") or []
    d={"who":"me" if (form!="dla" and I.get("who","me") in ("me","")) else "other","name":I.get("name",""),"from":form,
       "conds":[{"name":x.get("name"),"since":x.get("since","")} for x in I.get("conds") or [] if x.get("name")],"else":{}}
    eff,aid,hid=set(),set(),set()
    if form=="pip":
        a12=c("a12"); d["dist"]="lt20" if "lt20" in a12 else "20_50" if "lt50" in a12 else ""
        pass   # "Pain or exhaustion afterwards" is ambiguous: tick nothing, the customer chooses on the Blue Badge screen
        if "wheel" in a12: aid.add("wheelchair")
        a11=c("a11"); hid|={"panic"} if "panic" in a11 else set(); hid|={"lost"} if "lost" in a11 else set()
    if form=="dla":
        w=c("walk"); eff|={k for k in ("pain","tired","breath") if k in w}
        if "carry" in w: aid.add("arm")
        o=c("out"); hid|={"runs"} if "road" in o else set(); hid|={"danger"} if "danger" in o else set(); hid|={"melt"} if "anx" in o else set()
        if "falls" in o: eff.add("falls")
    if form=="aa":
        if (I.get("falls") or "") not in ("","0","none","ns"): eff.add("falls")
        if "walk" in c("indoors"): eff.add("unsteady")
    amap={"Walking stick":"stick","Walking frame":"frame","Wheelchair":"wheelchair","Crutches":"crutches","Mobility scooter":"scooter"}
    aid|={amap[a] for a in I.get("aids") or [] if a in amap}
    d["eff"],d["aids"],d["hidden"]=sorted(eff),sorted(aid),sorted(hid)
    d["pros"]=[p for p in I.get("people") or [] if p in T(PROS)]
    d["docs"]=[form] if form in ("pip","dla","aa") else []
    d["prefilled"]=[k for k in ("conds","dist","eff","aids","hidden","pros") if d.get(k)]
    if V2: d["v"]=2
    return d

def body(d):
    if V2: return body_v2(d)
    me=d.get("who","me")=="me"; you="you" if me else nm(d)
    pre=f'<div class=inset>We\'ve filled in what you told us on your {esc({"aa":"Attendance Allowance","dla":"DLA","pip":"PIP"}.get(d.get("from"),""))} form. Check it and add anything missing.</div>' if d.get("prefilled") else ""
    h=pre
    if not d.get("from"):
        h+=q("Who is the badge for?",radios("who",[("me","Me"),("other","Someone I help")],d.get("who")))
        h+=q("Their first name (if it's not you)",f'<input name=name value="{esc(d.get("name",""))}" maxlength=40 autocomplete=off>',"Optional.")
    conds=", ".join(c["name"] for c in d.get("conds") or [])
    h+=q("Health conditions or disabilities",f'<input name=conds value="{esc(conds)}" maxlength=300 placeholder="e.g. Arthritis, COPD, autism">',"Separate them with commas. No diagnosis needed.")
    h+=q("What happens when walking?",checks("eff",EFFECTS,d.get("eff"),d["else"].get("eff","")))
    h+=q("What do "+("you" if me else "they")+" use to get around?",checks("aids",AIDS,d.get("aids"),d["else"].get("aids","")))
    h+=q(f"How far can {you} walk before needing to stop?",radios("dist",DIST,d.get("dist")),"Using any aids you normally use, on flat ground.")
    h+=q("How long does that take?",radios("time",TIME,d.get("time")))
    h+=q("How long to recover after walking that far?",radios("rec",RECOVER,d.get("rec")))
    h+=q("On journeys: anything that isn't about walking?",checks("hidden",HIDDEN,d.get("hidden"),d["else"].get("hidden","")),"For example anxiety, distress or risk near traffic. Skip if none.")
    h+=q("How often does that happen?",radios("hfreq",HFREQ,d.get("hfreq")))
    h+=q("Medicines or treatments (optional)",f'<input name=meds value="{esc(d.get("meds",""))}" maxlength=300 placeholder="e.g. Morphine patches, inhalers, physio">')
    h+=q("Who treats or supports "+("you" if me else "them")+"?",checks("pros",PROS,d.get("pros"),d["else"].get("pros","")))
    h+=q("Which of these do you have?",checks("docs",DOCS,d.get("docs"),d["else"].get("docs","")),"We list what to upload with the application.")
    return h

def save(d,fm):
    g=lambda k:fm.getlist(k) if hasattr(fm,"getlist") else ([fm[k]] if isinstance(fm.get(k),str) else fm.get(k) or [])
    x=lambda n:re.sub(r"\s+"," ",str(fm.get(f"{n}_x") or "")).strip()[:200] if fm.get(f"{n}_xon") else ""
    if "who" in fm: d["who"]=fm.get("who")
    if "name" in fm: d["name"]=str(fm.get("name"))[:40]
    d["conds"]=[{"name":c.strip()[:80]} for c in str(fm.get("conds","")).split(",") if c.strip()][:10]
    rx=lambda n:re.sub(r"\s+"," ",str(fm.get(f"{n}_x") or "")).strip()[:200]
    for k,opts in (("dist",DIST2 if V2 else DIST),("time",TIME),("rec",RECOVER),("hfreq",HFREQ),("since",SINCE),("speed",SPEED),("bad",BAD),("fallsf",FALLSF)):
        v=fm.get(k,""); d[k]=v if v in T(opts) else ("x" if V2 and v=="x" and rx(k) else "")
        if V2: d.setdefault("else",{})[k]=rx(k) if d[k]=="x" else ""
    for k,opts in (("eff",EFFECTS),("aids",AIDS),("hidden",HIDDEN),("pros",PROS),("docs",DOCS))+((("cope",COPE),("limits",LIMITS)) if V2 else ()):
        d[k]=[v for v in g(k) if v in T(opts)]; d.setdefault("else",{})[k]=x(k)
    d["meds"]=re.sub(r"\s+"," ",str(fm.get("meds",""))).strip()[:300]
    if V2: d["v"]=2; d["words"]=re.sub(r"[ \t]+"," ",re.sub(r"[\x00-\x08\x0b-\x1f<>]"," ",str(fm.get("words","")))).strip()[:1200]
    return d

def ready(d): return bool(d.get("dist") or d.get("hidden") or d["else"].get("hidden") or (V2 and (d["else"].get("dist") or d.get("words"))))
def _list(keys,opts,extra=""):
    t=T(opts); xs=[t[k] if t[k][:2].isupper() else t[k][0].lower()+t[k][1:] for k in keys if k in t]+([extra] if extra else [])
    return ", ".join(xs[:-1])+(" and " if len(xs)>1 else "")+xs[-1] if xs else ""

def reasons(d):
    """Which of the online pre-check's 'main reasons' options the taps relate to. The customer picks; we never say they qualify."""
    r=[]
    if d.get("dist")=="none": r.append("I am unable to walk")
    elif d.get("dist") or d.get("eff") or [k for k in d.get("aids") or [] if k!="none"]: r.append("I find walking very difficult")
    h=set(d.get("hidden") or [])
    if h&{"panic","melt","freeze","lost","toilet"} or d["else"].get("hidden"): r.append("I experience psychological distress when walking or on journeys")
    if h&{"danger","runs"}: r.append("I am a risk near vehicles or in traffic")
    return r
def answers(d):
    """(section, answer) pairs in the order the online application asks them (public council and adviser guides, Oct 2026):
    main reasons (pre-check) -> conditions and how long -> what happens when walking -> aids -> how far and how long -> journeys -> treatments -> professionals."""
    me=d.get("who","me")=="me"; I="I" if me else nm(d).capitalize(); out=[]
    rs=reasons(d)
    if rs: out.append(("Main reasons you need a Blue Badge (options that match your answers; you choose)","; ".join(rs if me else [x.replace("I am","They are").replace("I find","They find").replace("I experience","They experience") for x in rs])+"."))
    if d.get("conds"):
        cs=[c["name"]+(f" (since {c['since']})" if c.get("since") else "") for c in d["conds"]]
        out.append(("Conditions or disabilities that affect walking or journeys",("I have " if me else f"{I} has ")+", ".join(cs)+"."))
    ef=_list(d.get("eff") or [],EFFECTS,d["else"].get("eff",""))
    if ef: out.append(("Describe the difficulties with walking",("When I walk I get " if me else f"When {I} walks, they get ")+ef+"."))
    ai=[k for k in d.get("aids") or [] if k!="none"]
    al=_list(ai,[("stick","a walking stick"),("crutches","crutches"),("frame","a walking frame"),("wheelchair","a wheelchair"),("scooter","a mobility scooter"),("arm","someone's arm")],d["else"].get("aids",""))
    if al: out.append(("Walking aids",("I use " if me else f"{I} uses ")+al+" to get around."))
    elif "none" in (d.get("aids") or []): out.append(("Walking aids",("I don't" if me else f"{I} doesn't")+" use any walking aids."))
    if d.get("dist") and d["dist"]!="ns":
        if d["dist"]=="none": s=f"{I} can't walk at all."
        else:
            s=f"{I} can walk {T(DIST_ALL)[d['dist']].lower()} before {'I have' if me else 'they have'} to stop"
            if d.get("time") not in ("","ns",None): s+=f", and it takes {T(TIME)[d['time']].lower()}"
            s+="."
            if d.get("rec") not in ("","ns",None): s+=f" It takes {'me' if me else 'them'} {T(RECOVER)[d['rec']].lower()} to recover."
        out.append(("How far you can walk, and how long it takes",s))
    hw=hidden_writeup(d)
    if hw: out.append(("Difficulties on journeys (hidden disability)",hw))
    if d.get("meds"): out.append(("Treatments and medicines",d["meds"].rstrip(".")+"."))
    pl=_list(d.get("pros") or [],[(k,("my " if me else "their ")+(k if k=="GP" else k.lower())) for k,_ in PROS],d["else"].get("pros",""))
    if pl: out.append(("Healthcare professionals",("I see " if me else f"{I} sees ")+pl+"."))
    return out

def hidden_writeup(d):
    if not (d.get("hidden") or d["else"].get("hidden")): return ""
    me=d.get("who","me")=="me"; I="I" if me else nm(d).capitalize()
    parts=[f"{T(HIDDEN)[k]}." for k in d.get("hidden") or []]+([d["else"]["hidden"].rstrip(".")+"."] if d["else"].get("hidden") else [])
    f=f" This happens on {T(HFREQ)[d['hfreq']].lower()}." if d.get("hfreq") else ""
    return (("These are the difficulties I have on journeys, in my own words:" if me else f"These are the difficulties {I} has on journeys:")+" "+" ".join(parts)+f)

def checklist(d):
    have=set(d.get("docs") or []); t=T(DOCS); out=[]
    out.append("Upload: "+("✓ " if "photo" in have else "☐ ")+"Recent colour passport-style photo (head and shoulders, plain background)")
    out.append("Upload: "+("✓ " if "id" in have else "☐ ")+"Proof of identity (e.g. passport, driving licence or birth certificate)")
    out.append("Upload: "+("✓ " if "addr" in have else "☐ ")+"Proof of address (e.g. council tax bill, or a bank statement or utility bill from the last 3 months)")
    if not have&{"pip","dla","aa","meds","hosp","ot","ehcp"}: out.append("Upload: ☐ Recent medical evidence (e.g. a GP patient summary or hospital letter)")
    for k in ("pip","dla","aa","meds","hosp","ot","ehcp"):
        if k in have: out.append("Upload: ✓ "+t[k]+" (medical or benefit evidence; upload a clear photo or scan of every page)")
    if d["else"].get("docs"): out.append("✓ "+d["else"]["docs"])
    out.append("☐ Your National Insurance number, if you have one")
    out.append("☐ Your council may charge a fee of up to £10 when the badge is issued")
    return out

def letter(d,decision_date,reason):
    me=d.get("who","me")=="me"; who="me" if me else nm(d)
    try: dd=datetime.date.fromisoformat(decision_date).strftime("%-d %B %Y")
    except Exception: dd="[date on your decision letter]"
    lines=["[Your name]","[Your address]","","[Date]","","To the Blue Badge team, [council name]","",f"Blue Badge application: request to look at the decision again",f"Decision letter dated: {dd}","",
           f"I am writing to ask you to look again at your decision not to issue a Blue Badge to {who}. Please consider the information below, which may not have been clear in the application.",""]
    if reason.strip(): lines+=["Your letter said: "+re.sub(r"\s+"," ",reason.strip())[:600],""]
    for s,a in answers(d): lines.append(f"{s}: {a}")
    lines+=["","I have enclosed copies of: "+", ".join(T(DOCS)[k] for k in d.get("docs") or [] if k not in ("photo","id","addr")) if [k for k in d.get("docs") or [] if k not in ("photo","id","addr")] else "", "",
            "Please contact me if you need anything else.","","Yours faithfully,","","[Signature]","[Your name]"]
    return "\n".join(l for l in lines if l is not None)

def answers_html(d,brand="FormSorted"):
    rows="".join(f"<h2>{esc(s)}</h2><p class=you>{esc(a)}</p>" for s,a in answers(d))
    return f"""<!doctype html><meta charset=utf-8><title>Blue Badge answers</title><style>body{{font:16px/1.5 system-ui;max-width:720px;margin:2em auto;padding:0 1em}}h2{{font-size:1.05em;margin:1.4em 0 .3em}}.you{{background:#f3f6f8;padding:.6em .8em;border-radius:6px}}</style>
<h1>Your Blue Badge answers</h1><p>Copy each answer into the matching part of the online Blue Badge application, or onto your council's paper form. Change anything that isn't right. You apply yourself.</p>{rows}
<h2>What to have ready</h2><ul>{"".join(f"<li>{esc(x)}</li>" for x in checklist(d))}</ul>
<p><small>{esc(NOT_ELIG)}</small></p>"""

# ================= v2: Blue Badge application pack (BB_V2=1) =================
# Grouped plain questions, a free preview, an on-screen check-and-confirm, and a PDF pack. All text is built only from
# what the customer tapped or typed; nothing is inferred, and nothing is sent anywhere to be written.
def is_v2(d): return bool(d.get("v")==2)
def _rx(d,k,opts):
    v=d.get(k) or ""
    if v=="x": return (d.get("else") or {}).get(k,"")
    return "" if v in ("","ns") else T(opts).get(v,"")
def body_v2(d):
    me=d.get("who","me")=="me"; you="you" if me else nm(d); they="you" if me else "they"; X=d.get("else") or {}
    pre=f'<div class=inset>We\'ve filled in what you told us on your {esc({"aa":"Attendance Allowance","dla":"DLA","pip":"PIP"}.get(d.get("from"),""))} form. Check it and add anything missing.</div>' if d.get("prefilled") else ""
    sec=lambda n,t,sub: f'<h2 class="h3 bbsec"><span class=bbn>{n}</span>{esc(t)}</h2><p class=hint>{esc(sub)}</p>'
    h=pre+sec(1,"About the condition","In plain words. No diagnosis needed."+("" if d.get("from") or d.get("who")=="other" else " If the badge is for someone you help, answer every question about them."))
    if not d.get("from"):
        h+=q("Who is the badge for?",radios("who",[("me","Me"),("other","Someone I help")],d.get("who")))
        h+=q("Their first name (if it's not you)",f'<input name=name value="{esc(d.get("name",""))}" maxlength=40 autocomplete=off>',"Optional.")
    conds=", ".join(c["name"] for c in d.get("conds") or [])
    h+=q("Health conditions or disabilities",f'<input name=conds value="{esc(conds)}" maxlength=300 placeholder="e.g. Arthritis, COPD, autism">',"Separate them with commas.")
    h+=q("How long has this affected "+("you" if me else "them")+"?",radios("since",SINCE,d.get("since"),X.get("since","")))
    h+=q("Medicines or treatments (optional)",f'<input name=meds value="{esc(d.get("meds",""))}" maxlength=300 placeholder="e.g. Morphine patches, inhalers, physio">')
    h+=q("Who treats or supports "+("you" if me else "them")+"?",checks("pros",PROS,d.get("pros"),X.get("pros","")))
    h+=sec(2,"Walking","Think about a normal pavement outside, using any aids "+they+" normally use.")
    h+=q(f"How far can {you} walk before needing to stop?",radios("dist",DIST2,d.get("dist"),X.get("dist","")))
    h+=q("How long does that take?",radios("time",TIME,d.get("time"),X.get("time","")))
    h+=q("Compared with other people, how fast "+("do you" if me else "do they")+" walk?",radios("speed",SPEED,d.get("speed"),X.get("speed","")))
    h+=q("What happens when walking, or afterwards?",checks("eff",EFFECTS,d.get("eff"),X.get("eff","")))
    h+=q("How long to recover after walking that far?",radios("rec",RECOVER,d.get("rec"),X.get("rec","")))
    h+=q("How often "+("do you" if me else "do they")+" fall or nearly fall?",radios("fallsf",FALLSF,d.get("fallsf"),X.get("fallsf","")))
    h+=q("What "+("do you" if me else "do they")+" use to get around?",checks("aids",AIDS,d.get("aids"),X.get("aids","")))
    h+=q("How many days are like this?",radios("bad",BAD,d.get("bad"),X.get("bad","")))
    h+=sec(3,"Journeys and daily life","Including hidden disabilities, such as anxiety, distress or risk near traffic. Skip anything that doesn't apply.")
    h+=q("On journeys: anything that isn't about walking?",checks("hidden",HIDDEN,d.get("hidden"),X.get("hidden","")))
    h+=q("How often does that happen?",radios("hfreq",HFREQ,d.get("hfreq"),X.get("hfreq","")))
    h+=q("What "+("do you" if me else "do they")+" do to cope?",checks("cope",COPE,d.get("cope"),X.get("cope","")))
    h+=q("What does this make hard?",checks("limits",LIMITS,d.get("limits"),X.get("limits","")))
    h+=q("In your own words (optional)",f'<textarea name=words rows=4 maxlength=1200 placeholder="For example: what happened the last time {esc(you)} walked from a car park to a shop.">{esc(d.get("words",""))}</textarea>',"We use your words exactly as you write them.")
    h+=q("Which of these do you have?",checks("docs",DOCS,d.get("docs"),X.get("docs","")),"We list what to upload with the application.")
    return h

def _sent(parts): return " ".join(p.strip().rstrip(".")+"." for p in parts if p and p.strip())
def answers_v2(d):
    me=d.get("who","me")=="me"; I="I" if me else nm(d).capitalize(); X=d.get("else") or {}
    my="my" if me else "their"; me_="me" if me else "them"; they="I" if me else "they"; out=[]
    rs=reasons(d)
    if rs: out.append(("Main reasons you need a Blue Badge (options that match your answers; you choose)",". ".join(rs if me else [x.replace("I am","They are").replace("I find","They find").replace("I experience","They experience") for x in rs])+"."))
    if d.get("conds"):
        s=("I have " if me else f"{I} has ")+", ".join(c["name"] for c in d["conds"])+"."
        sl=_rx(d,"since",SINCE)
        if sl: s+=(" It has affected "+me_+" "+("since birth" if d.get("since")=="birth" else "for "+sl[0].lower()+sl[1:])+"." if d.get("since")!="x" else " How long: "+sl.rstrip(".")+".")
        out.append(("Conditions or disabilities that affect walking or journeys",s))
    w=[]
    E=set(d.get("eff") or [])
    ef=_list([k for k in ("pain","breath","tired","dizzy") if k in E],[("pain","pain"),("breath","breathlessness"),("tired","exhaustion"),("dizzy","dizziness")],X.get("eff",""))
    if ef: w.append(("When I walk, or afterwards, I get " if me else f"When {I} walks, or afterwards, they get ")+ef)
    if "unsteady" in E: w.append("I am unsteady and lose my balance" if me else f"{I} is unsteady and loses their balance")
    if "falls" in E and not d.get("fallsf"): w.append("I fall" if me else f"{I} falls")
    sp=_rx(d,"speed",SPEED)
    if sp: w.append(("Walking speed: "+sp) if d.get("speed")=="x" else f"{I} walk{'' if me else 's'} at about the same speed as other people" if d.get("speed")=="same" else (f"{I} walk " if me else f"{I} walks ")+sp[0].lower()+sp[1:])
    ff=_rx(d,"fallsf",FALLSF)
    if ff and d.get("fallsf")!="never": w.append(("Falls: "+ff) if d.get("fallsf")=="x" else (f"{I} fall or nearly fall " if me else f"{I} falls or nearly falls ")+ff[0].lower()+ff[1:])
    bd=_rx(d,"bad",BAD)
    if bd: w.append({"all":"It is like this every day","most":"It is like this on most days, 4 or more a week","some":"It is like this on some days, 1 to 3 a week","varies":"It changes a lot from day to day"}.get(d.get("bad"),"Good and bad days: "+bd))
    if w: out.append(("Describe the difficulties with walking",_sent(w)))
    ai=[k for k in d.get("aids") or [] if k!="none"]
    al=_list(ai,[("stick","a walking stick"),("crutches","crutches"),("frame","a walking frame"),("wheelchair","a wheelchair"),("scooter","a mobility scooter"),("arm","someone's arm")],X.get("aids",""))
    if al: out.append(("Walking aids",("I use " if me else f"{I} uses ")+al+" to get around."))
    elif "none" in (d.get("aids") or []): out.append(("Walking aids",("I don't" if me else f"{I} doesn't")+" use any walking aids."))
    dv=d.get("dist") or ""
    if dv=="none": out.append(("How far you can walk, and how long it takes",f"{I} can't walk at all."))
    elif dv and dv!="ns":
        s=(f"{I} can walk {T(DIST_ALL)[dv].lower()} before {'I have' if me else 'they have'} to stop" if dv!="x" else f"How far {they} can walk: {X.get('dist','')}")
        tm=_rx(d,"time",TIME)
        if tm: s+=(f", and it takes {tm[0].lower()+tm[1:]}" if d.get("time")!="x" else f". Time it takes: {tm}")
        s+="."
        rc=_rx(d,"rec",RECOVER)
        if rc: s+=(f" It takes {me_} {rc[0].lower()+rc[1:]} to recover." if d.get("rec")!="x" else f" Recovery: {rc}.")
        out.append(("How far you can walk, and how long it takes",s))
    hw=hidden_writeup(d) if (d.get("hidden") or X.get("hidden")) else ""
    hw=hw.replace("These are the difficulties I have on journeys, in my own words:","On journeys, I have these difficulties:").replace(f"These are the difficulties {I} has on journeys:",f"On journeys, {I} has these difficulties:")
    if hw:
        hf=_rx(d,"hfreq",HFREQ)
        if d.get("hfreq")=="x" and hf: hw=hw.replace(f" This happens on {hf.lower()}.","")+f" How often: {hf}."
        cp=_list(d.get("cope") or [],[(k,t if me else t.replace("with me","with them").replace("I ","they ")) for k,t in COPE],X.get("cope",""))
        if cp: hw+=" To cope, "+cp+"."
        out.append(("Difficulties on journeys (hidden disability)",hw))
    lx=X.get("limits","")
    if len(lx)>1 and lx[1].islower(): lx=lx[0].lower()+lx[1:]   # 'Getting to church' -> 'getting to church' inside the sentence
    lm=_list(d.get("limits") or [],[(k,t[0].lower()+t[1:]) for k,t in LIMITS],lx)
    if lm: out.append(("How this affects daily life","Because of this, "+("I find these hard: " if me else f"{I} finds these hard: ")+lm+"."))
    if d.get("words"): out.append(("In your own words",d["words"]))
    if d.get("meds"): out.append(("Treatments and medicines",d["meds"].rstrip(".")+"."))
    pl=_list(d.get("pros") or [],[(k,(my+" ")+(k if k=="GP" else k.lower())) for k,_ in PROS],X.get("pros",""))
    if pl: out.append(("Healthcare professionals",("I see " if me else f"{I} sees ")+pl+"."))
    ed=d.get("edits") or {}
    return [(s,ed.get(s,a)) for s,a in out]

_answers_v1=answers
def answers(d): return answers_v2(d) if is_v2(d) else _answers_v1(d)

# What councils look at (DfT, Blue Badge scheme local authority guidance for England, paras 4.47-4.57), and whether the answers mention it.
FACTORS=[("Pain while walking, or afterwards",lambda d:"pain" in (d.get("eff") or [])),
         ("Breathlessness while walking, or afterwards",lambda d:"breath" in (d.get("eff") or [])),
         ("How far you can walk",lambda d:(d.get("dist") or "") not in ("","ns")),
         ("How long you can walk for, and your speed",lambda d:(d.get("time") or "") not in ("","ns") or (d.get("speed") or "") not in ("","ns")),
         ("How you walk: balance, falls, unsteadiness",lambda d:bool(set(d.get("eff") or [])&{"unsteady","falls","dizzy"}) or d.get("fallsf") in ("week","month","rare","x")),
         ("Walking aids you use",lambda d:bool(d.get("aids") or (d.get("else") or {}).get("aids"))),
         ("Distress or risk on journeys (hidden disability)",lambda d:bool(d.get("hidden") or (d.get("else") or {}).get("hidden"))),
         ("Treatments, medicines and who treats you",lambda d:bool(d.get("meds") or d.get("pros"))),
         ("Evidence you can upload",lambda d:bool(set(d.get("docs") or [])-{"photo","id","addr"}))]
def coverage(d): return [(t,bool(f(d))) for t,f in FACTORS]
def teaser(d,words=7):
    """Free preview: each section heading with only its first few words. Nothing usable before payment."""
    out=[]
    for s,a in answers(d):
        w=a.split(); n=min(words,max(1,len(w)//2)); out.append((s," ".join(w[:n])+" …"))   # never the whole answer
    return out

APPLY_URL="https://www.gov.uk/apply-blue-badge"
def pdf(d,brand="FormSorted"):
    """The pack as a PDF (fpdf2, DejaVu so ✓ ☐ – … print). Answers (with the customer's edits), what councils look at,
    the checklist and how to apply. Returns bytes."""
    from fpdf import FPDF
    F=os.path.join(os.path.dirname(os.path.abspath(__file__)),"fonts")
    p=FPDF(format="A4"); p.set_auto_page_break(True,18); p.set_margins(18,16,18)
    p.add_font("D","",os.path.join(F,"DejaVuSans.ttf")); p.add_font("D","B",os.path.join(F,"DejaVuSans-Bold.ttf"))
    p.set_title("Blue Badge application pack"); p.set_author(brand); p.set_creator(brand)
    def foot():
        p.set_y(-14); p.set_font("D","",7.5); p.set_text_color(110,110,110)
        p.cell(0,5,f"{brand} · Blue Badge application pack · page {p.page_no()}",align="C")
        p.set_text_color(20,20,20)
    p.footer=foot
    p.add_page(); W=p.w-p.l_margin-p.r_margin
    from fpdf.enums import XPos, YPos
    _mc=p.multi_cell
    def mc(*a,**k): return _mc(*a,new_x=XPos.LMARGIN,new_y=YPos.NEXT,align=k.pop("align","L"),**k)
    p.multi_cell=mc
    who="you" if d.get("who","me")=="me" else nm(d)
    p.set_font("D","B",19); p.set_text_color(28,49,140); p.multi_cell(W,9,"Your Blue Badge application pack"); p.set_text_color(20,20,20)
    p.set_font("D","",10.5); p.ln(1)
    p.multi_cell(W,5.6,f"Prepared for {who} on {datetime.date.today().strftime('%-d %B %Y')}. Every answer is built only from what you told us. "
                 "Read each one, change anything that isn't right, then copy it into the matching part of the online Blue Badge application or your council's paper form. You apply yourself.")
    p.ln(2)
    def h2(t):
        p.ln(3); p.set_font("D","B",12.5); p.set_text_color(28,49,140); p.multi_cell(W,6.5,t); p.set_text_color(20,20,20); p.ln(0.5)
    h2("1. Your answers, ready to copy")
    for s,a in answers(d):
        if p.get_y()>p.h-48: p.add_page()   # keep each heading with its answer
        p.set_font("D","B",10); p.multi_cell(W,5.4,s); p.set_font("D","",10.5)
        p.set_fill_color(242,245,250); p.multi_cell(W,5.8,a,fill=True,padding=(2.2,3,2.2,3)); p.ln(2.2)
    h2("2. What councils look at, and where your answers cover it")
    p.set_font("D","",9.5); p.multi_cell(W,5,"From the Department for Transport's guidance to councils in England. If something applies but isn't covered, add it before you apply. This list doesn't mean a badge will or won't be issued.")
    p.ln(1)
    for t,ok in coverage(d):
        p.set_font("D","B" if ok else "",10); p.cell(8,6.2,"✓" if ok else "–"); p.set_font("D","",10)
        p.cell(W-48,6.2,t); p.set_text_color(30,120,60) if ok else p.set_text_color(150,90,0)
        p.cell(40,6.2,"Covered" if ok else "Not mentioned",align="R"); p.set_text_color(20,20,20); p.ln(6.2)
    h2("3. What to have ready")
    p.set_font("D","",10.5)
    for x in checklist(d):
        x=x.replace("Upload: ","").replace("Recent colour passport-style photo (head and shoulders, plain background)","A recent digital photo showing your head and shoulders").replace("Proof of address (e.g. council tax bill, or a bank statement or utility bill from the last 3 months)","Proof of address (such as a recent Council Tax bill or a recent letter from a government department)").replace("Your council may charge a fee of up to £10 when the badge is issued","A fee when the badge is issued, if your council charges one: GOV.UK says up to £10 in England and £20 in Scotland, free in Wales")
        p.multi_cell(W,5.8,x); p.ln(0.6)
    h2("4. How to apply"); p.set_font("D","",10.5)
    for i,x in enumerate(["Go to the official application page: "+APPLY_URL.replace("https://www.",""),
                          "Choose the reasons that match your answers, then copy each answer above into the matching box.",
                          "Upload your photo, proof of identity and address, and any evidence from your checklist.",
                          "Your council decides. GOV.UK says they usually decide within 12 weeks.",
                          "If you're turned down, you can ask the council to look at the decision again. Your documents page makes a letter for this."],1):
        p.multi_cell(W,5.8,f"{i}. {x}"); p.ln(0.6)
    p.ln(3); p.set_font("D","",8.5); p.set_text_color(90,90,90)
    p.multi_cell(W,4.6,NOT_ELIG+" Giving false information on a Blue Badge application is an offence. Check every answer is true before you use it.")
    return bytes(p.output())
