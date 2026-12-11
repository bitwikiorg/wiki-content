"""Rebuild the scholarly register from the two approved, local ZIPs (no network)."""
import argparse, collections as C, csv, hashlib, html, io, json, pathlib as P, re, unicodedata, urllib.parse as U, zipfile, xml.etree.ElementTree as ET

BASE="370e4d55cb2bd21d4942979cb371778731ae93d2954ff6ab0fd5deb769c6b509"
PAGE="Scholarly journal register"
TITLE="BITwiki:"+PAGE
D=P.Path("data/scholarly-journal-register")
TYPES={"original_research":"Original research","scholarly_review":"Scholarly review","preprint":"Preprint","table_of_contents":"Table of contents","tables_of_contents":"Table of contents","announcement":"Announcement","announcements":"Announcements","editorial":"Editorial","editorials":"Editorials","correction":"Correction","corrections":"Corrections","retraction":"Retraction notice","retractions":"Retraction notices","news":"News","other":"Other","unknown":"Unknown","retracted_work":"Retracted work"}
GROUPS={"sampled_paper_signal_no_nonpaper_observed":"Paper signals; no nonpaper item observed","sampled_paper_and_nonpaper_signals":"Mixed paper and nonpaper signals","sampled_nonpaper_signal_no_paper_observed":"Nonpaper signals; no paper observed","sampled_no_specific_paper_or_nonpaper_signal":"Sampled; specific type unresolved","no_usable_sample":"No usable sample"}
STATUS={"verified_for_attribution":"Verified attribution","candidate":"Candidate attribution","unresolved":"Unresolved attribution","verified_nonjournal":"Documented nonjournal"}
PAPER={"original_research","scholarly_review","preprint"}

def digest(p):
    return hashlib.sha256(P.Path(p).read_bytes()).hexdigest()

def asjson(z,n):
    return json.loads(z.read(n))

def txt(x):
    s=unicodedata.normalize("NFC",str(x or ""))
    return " ".join("".join(c for c in s if not unicodedata.category(c).startswith("C") or c in "\t\r\n").split())

def esc(s):
    s=txt(s)
    return "".join("&#"+str(ord(c))+";" if c in "&<>[]{}|!#='~" else c for c in s)

def slug(text):
    return re.sub(r"[^a-z0-9]+","-",text.casefold()).strip("-")

def url(x, drop_query=False):
    x=txt(x)
    if not x or any(c in x for c in " []<>\"\\{}|"): return None
    try:
        u=U.urlsplit(x)
        if u.scheme not in ("https","http") or not u.hostname or u.username or u.password: return None
        # An allowlist of public URL syntax; do not emit signed links or credentials.
        if not re.fullmatch(r"[a-zA-Z0-9.-]+",u.hostname) or "." not in u.hostname or re.fullmatch(r"[0-9.]+",u.hostname) or u.hostname.endswith((".local",".internal",".localhost")): return None
        if re.search(r"(?:^|[&;])(?:api[_-]?key|key|token|auth|access_token|password|signature|x-amz-[^=]*|x-goog-[^=]*|mailto|email)=",u.query,re.I):
            if not drop_query: return None
        return U.urlunsplit((u.scheme,u.netloc,u.path,"" if drop_query else u.query,""))
    except ValueError: return None

def outside(u,label):
    # Escape string context separately; URLs have already passed url().
    return "["+u.replace("&","&amp;")+" "+esc(label)+"]" if u else esc(label)

def ilink(s,label):
    return "[["+TITLE+s+"|"+esc(label)+"]]"

def grouped(xs,n):
    for i in range(0,len(xs),n):
        yield xs[i:i+n]

def wfile(root,path,body):
    p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(body.rstrip()+"\n",encoding="utf-8")

def write_json(root,name,obj):
    wfile(root,D/name,json.dumps(obj,ensure_ascii=False,indent=None,separators=(",",":")))

def write_csv(root,name,rows,keys):
    output=io.StringIO(newline=""); w=csv.writer(output,lineterminator="\n");w.writerow(keys)
    for row in rows:
        values=[]
        for k in keys:
            v=row.get(k)
            if isinstance(v,(list,dict)): v=json.dumps(v,ensure_ascii=False,separators=(",",":"))
            if isinstance(v,str) and v[:1] in ("=","+","-","@","\t","\r"): v="'"+v
            values.append(v)
        w.writerow(values)
    wfile(root,D/name,output.getvalue())

def issue_shape(x):
    return (txt(x.get("entry_type")) or "unknown",txt(x.get("confidence")).lower())

def notice_or_retracted(x):
    if x.get("retracted") is True: return True
    words=[x.get("resolution",""),*x.get("review_flags",[]),*x.get("secondary_type_signals",[])]
    return any(re.search(r"retract",str(w),re.I) for w in words)

def has_paper(x):
    return x["type"] in PAPER and x["confidence"] in {"high","medium"} and not x["retraction_signal"] and x["record_url"] is not None

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--baseline",required=True);ap.add_argument("--classification",required=True)
    ap.add_argument("--classification-sha256")
    ap.add_argument("--root",type=P.Path,default=P.Path("."))
    a=ap.parse_args(); root=a.root
    assert digest(a.baseline)==BASE,"Wrong accepted baseline"
    cs=digest(a.classification)
    if a.classification_sha256: assert cs==a.classification_sha256,"Wrong classified release"
    with zipfile.ZipFile(a.baseline) as z: b=asjson(z,"scholarly_register.json")
    with zipfile.ZipFile(a.classification) as z:
        assert z.testzip() is None
        c=asjson(z,"entry-classification.json")
    # Prevent accidentally pairing a release with a different immutable input.
    assert BASE in json.dumps({k:v for k,v in c.items() if k not in ("entries","endpoints","evidence","evidence_receipts","metadata_receipts","review_queue")}),"Missing baseline binding"
    ends={x["feed_id"]:x for x in c["endpoints"]}
    orig={x["feed_id"]:x for x in b["feeds"]}
    assert len(ends)==len(c["endpoints"])==len(orig)==3846 and set(ends)==set(orig)
    assert all(x["original_record"]==orig[k]["original_record"] for k,x in ends.items())
    auth={}
    for q in b["authority_receipts"]:
        u=url(q.get("final_url") or q.get("request_url"),True)
        if u: auth[q["evidence_id"]]=u
    # Only index/receipt URLs; never republish raw publisher responses.
    for q in b["evidence"]:
        data=q.get("data") or {}
        if isinstance(data,dict):
            for candidate in (data.get("id"),data.get("url"),data.get("source_url"),data.get("official_url")):
                u=url(candidate,True) if isinstance(candidate,str) else None
                if u: auth.setdefault(q["evidence_id"],u)
    domains=set(json.loads((root/"bitwiki-runtime-schema.json").read_text())["domains"])
    dc={x["journal_id"]:x for x in b["discipline_assertions"]}
    js={}
    for j in b["journals"]:
        ji=j["journal_id"]; d=dc[ji]
        candidates=sorted(set(d["domain_proposals"]) & domains)
        ix=sorted({q["issn"].upper() for q in j.get("serial_claims",[]) if re.fullmatch(r"[0-9]{4}-[0-9]{3}[0-9Xx]",q.get("issn","") or "")})
        pub=list(dict.fromkeys(txt(k.get("name")) for k in j.get("publisher_claims",[]) if k.get("name")))
        eids=sorted(set(j.get("evidence_ids",[])))
        js[ji]={"journal_id":ji,"title":txt(j["title"]),"identity_status":j["status"],"title_era":j.get("title_era"),
                "issn_observations":[{"issn":k.get("issn"),"medium":k.get("medium"),"status":k.get("status"),"evidence_id":k.get("evidence_id")} for k in j.get("serial_claims",[]) if (k.get("issn","") or "").upper() in ix],
                "issns":ix,"publisher_observations":pub,"domain_proposals":candidates,"domain_proposal_status":d["status"],
                "title_history_evidence":[{"label":txt(k.get("note") or k.get("title") or k.get("relation"))[:400],"evidence_id":k.get("evidence_id")} for k in j.get("title_history_claims",[]) if isinstance(k,dict)],
                "evidence_ids":eids,"source_links":sorted({auth[e] for e in eids if e in auth})}
    by_feed=C.defaultdict(list)
    for edge in b["links"]:
        assert edge["journal_id"] in js
        by_feed[edge["feed_id"]].append({k:edge.get(k) for k in ("link_id","journal_id","status","basis","evidence_ids")})
    entries={}
    for x in c["entries"]:
        fi=x["feed_id"]; ei=x["entry_id"]; typ,conf=issue_shape(x)
        doi=txt(x.get("doi")).lower()
        uri="https://doi.org/"+U.quote(doi,safe="/-._;():") if re.fullmatch(r"10\.\d{4,9}/\S{1,430}",doi) and txt(x.get("doi_match_status")).lower() not in {"candidate","conflict","unresolved"} else None
        pointer=x.get("source_pointer")
        if isinstance(pointer,dict): pointer=next((pointer[k] for k in ("url","canonical_url","entry_url","href","link") if isinstance(pointer.get(k),str)),None)
        uri=url(pointer) if isinstance(pointer,str) and url(pointer) else uri
        ref=[{k:txt(e.get(k))[:320] for k in ("source","value","strength","evidence_reference") if e.get(k) is not None and isinstance(e.get(k),(str,int,float))} for e in x.get("evidence",[]) if isinstance(e,dict)]
        assert fi in ends and ei not in entries
        entries[ei]={"entry_id":ei,"feed_id":fi,"work_key":txt(x.get("work_key")),"title":txt(x.get("title"))[:700],"type":typ,"confidence":conf,
                     "doi":doi if re.fullmatch(r"10\.\d{4,9}/\S{1,430}",doi) else None,"record_url":uri,
                     "date":txt(x.get("entry_date_claim"))[:80],"retraction_signal":notice_or_retracted(x),"evidence":ref,
                     "metadata_receipts":[e.get("receipt_id") for e in x.get("associated_identifier_metadata",[]) if isinstance(e,dict) and e.get("receipt_id")]}
    feeds=[]
    for fi,e in ends.items():
        z=orig[fi]; x=z["original_record"]; s=e["sampled_signals"]; receipt=e["sample_receipt"]
        ids=e["sampled_entry_ids"]
        assert len(ids)==s["sampled_item_count"] and all(i in entries and entries[i]["feed_id"]==fi for i in ids)
        claims=by_feed[fi]; jids={k["journal_id"] for k in claims}
        ojids=set(z.get("candidate_journal_ids",[]))|({z["journal_id"]} if z.get("journal_id") else set())
        assert jids==ojids or jids<=ojids or not ojids
        candidate_domains=sorted({d for k in jids for d in js[k]["domain_proposals"]})
        alias=[{"url":url(o["audit"].get("url")),"records":[{k:v for k,v in q.items() if k in ("source","record","label")} for q in o.get("source_records",[])]} for o in x["original_endpoints"]]
        feeds.append({"feed_id":fi,"label":txt(x["display_label"])[:450],"feed_url":url(x["feed_url"]),
                      "aliases":alias,"sources":x["source_ids"],"historical_audit_status":x["status"],"audit_as_of":x["last_checked_utc"],
                      "attribution_status":z["review_status"],"journal_links":claims,"domain_proposals":candidate_domains,
                      "declared_types":z["content_scope"]["labels"],"declared_scope_status":z["content_scope"]["status"],
                      "sample_state":receipt["sample_state"],"sample_as_of":receipt.get("checked_utc"),"sample_sha256":receipt.get("sample_sha256"),
                      "sample_group":s["group"],"sample_counts":s["entry_type_counts"],"sample_size":len(ids),"entry_ids":ids,
                      "evidence_ids":z["source_evidence_ids"]})
    assert C.Counter(f["attribution_status"] for f in feeds)=={"verified_for_attribution":542,"candidate":3037,"unresolved":264,"verified_nonjournal":3}
    assert set(entries)=={i for f in feeds for i in f["entry_ids"]}
    assert sum(len(f["aliases"]) for f in feeds)==4448
    feeds.sort(key=lambda f:(unicodedata.normalize("NFKD",f["label"]).casefold(),f["feed_id"]))
    rows_by_id={f["feed_id"]:f for f in feeds}
    pages=collections_pages(root,feeds,js,entries,rows_by_id,cs)
    data_files(root,feeds,js,entries,cs,pages,runtime_schema=domains)

def textrow(cells):
    return "|-\n"+"\n".join("| "+v for v in cells)+"\n"

def tables(heads,rows):
    return '{| class="wikitable sortable"\n'+"\n".join("! "+h for h in heads)+"\n"+"".join(textrow(r) for r in rows)+"|}\n"

def collections_pages(root,feeds,js,entries,byid,cs):
    nav=["'''Contents:''' "+ilink("", "Register")+" · "+ilink("/Journals","All journals")+" · "+ilink("/Feeds","All feeds")+" · "+ilink("/Disciplines","Disciplines")+" · "+ilink("/Feed signals","Feed signals")+" · "+ilink("/Items","Sampled items")]
    banner="\n".join(nav)+"\n\n"; path=P.Path("BITwiki")/PAGE
    saved={}
    def put(sub,body):
        target=(path/(sub+".mediawiki")) if sub else P.Path(str(path)+".mediawiki")
        if sub: body += "\n\n[[Category:BITwiki meta]]\n"
        saved[str(target)]=body
        wfile(root,target,body)
    def ident(fi): return "feed-"+fi
    floc={}
    fnav=[]
    for n,chunk in enumerate(grouped(feeds,100),1):
        sub=f"Feeds {n:02d}"; fnav.append("* "+ilink("/"+sub,f"{chunk[0]['label']} to {chunk[-1]['label']} ({len(chunk)})"))
        frows=[]
        for f in chunk:
            fi=f["feed_id"]; floc[fi]="/"+sub+"#"+ident(fi)
            claims=[]
            for l in f["journal_links"]:
                j=js[l["journal_id"]]
                il=", ".join(outside("https://portal.issn.org/resource/ISSN/"+k,k) for k in j["issns"][:3])
                claims.append(esc(j["title"])+(f" ({il})" if il else "")+"; "+esc(STATUS.get(l["status"],l["status"])))
            state=esc(STATUS[f["attribution_status"]])+"; "+esc(GROUPS[f["sample_group"]])
            if f["declared_types"]!=["unknown"]: state+="<br />Declared or indicated scope: "+esc(", ".join(TYPES.get(k,k) for k in f["declared_types"]))+" ("+esc(f["declared_scope_status"].replace("_"," "))+")"
            scope=", ".join(f"{TYPES.get(k,k)}: {v}" for k,v in sorted(f["sample_counts"].items()) if v)
            frows.append([f'<span id="{ident(fi)}"></span>'+outside(f["feed_url"],f["label"]),"<br />".join(claims) or "No identified journal link",state,"<br />".join(v for v in [esc(f["sample_state"].replace("_"," ")),esc(scope),esc((f["sample_as_of"] or "")[:10])] if v)," · ".join([esc(", ".join(f["sources"])),esc((f["audit_as_of"] or "")[:10])])])
        put(sub,"= Scholarly journal register: "+sub+" =\n\n"+banner+"This part of BITwiki’s feed directory lists audited subscriptions and their observed journal links, sampling status, and source catalogs. Use the attribution and sampling columns to distinguish verified links from candidates and sampled feeds from those without usable entries.\n\n"+tables(["Feed (audited label)","Journal and ISSN observations","Attribution and sampled signals","Sample state and observed item types","Audit catalogs"],frows))
    put("Feeds","= Scholarly journal register: Feeds =\n\n"+banner+"All 3,846 endpoints, including mixed, announcement, unknown, and nonjournal feeds. Links identify subscriptions, not guarantees of availability. Journal/ISSN values are observations; the row states attribution status.\n\n"+"\n".join(fnav))
    links_by_journal=C.defaultdict(list)
    for f in feeds:
        for link in f["journal_links"]:
            links_by_journal[link["journal_id"]].append((f,link["status"]))
    jnav=[]
    journal_rows=sorted(js.values(),key=lambda j:(unicodedata.normalize("NFKD",j["title"]).casefold(),j["journal_id"]))
    for n,chunk in enumerate(grouped(journal_rows,130),1):
        sub=f"Journals {n:02d}"
        jnav.append("* "+ilink("/"+sub,f"{chunk[0]['title']} to {chunk[-1]['title']} ({len(chunk)})"))
        rr=[]
        for j in chunk:
            pubs=", ".join(j["publisher_observations"][:3]) or "No publisher observation"
            serials=", ".join(outside("https://portal.issn.org/resource/ISSN/"+k,k) for k in j["issns"][:4])
            links="<br />".join(ilink(floc[f["feed_id"]],f["label"])+" ("+esc(STATUS.get(st,st))+")" for f,st in links_by_journal[j["journal_id"]])
            evidence=" · ".join(outside(k,"Source "+str(i+1)) for i,k in enumerate(j["source_links"][:3]))
            rr.append([esc(j["title"]),serials or "No ISSN claim",esc(pubs),esc(j["identity_status"].replace("_"," "))+"; "+esc(j["title_era"] or "Era unverified"),links or "No supported feed link",evidence or "See registry evidence IDs"])
        put(sub,"= Scholarly journal register: "+sub+" =\n\n"+banner+"Titles are journal title-era records, including candidates. ISSNs and publisher names are observed claims; use the source and era together before matching records.\n\n"+tables(["Journal title","ISSN observations","Publisher observations","Identity and era","Feeds and attribution","Evidence"],rr))
    put("Journals","= Scholarly journal register: Journals =\n\n"+banner+"Browse journal title-era records alphabetically. Candidate identities and historical title eras remain visible.\n\n"+"\n".join(jnav))
    signal_nav=[]
    for ix,(kind,label) in enumerate(GROUPS.items(),1):
        ff=[f for f in feeds if f["sample_group"]==kind]
        idx=[]
        for n,chunk in enumerate(grouped(ff,240),1):
            sub=f"Signal {ix} part {n:02d}"
            idx.append(ilink("/"+sub,str(n)))
            put(sub,"= Scholarly journal register: "+label+" =\n\n"+banner+"Classification is based on a bounded sample, not a guarantee of the feed's scope or health.\n\n"+"\n".join("* "+ilink(floc[f["feed_id"]],f["label"])+" · "+esc(f["sample_state"].replace("_"," ")) for f in chunk))
        signal_nav.append("* "+esc(label)+f" ({len(ff)}): "+(" · ".join(idx) or "No endpoints"))
    put("Feed signals","= Scholarly journal register: Feed signals =\n\n"+banner+"Classification is by observed sample signals. Declared announcements and other nonresearch feeds remain in the directory even when sampling was unavailable. No bucket asserts exclusive contents.\n\n"+"\n".join(signal_nav))
    dnav=[]
    dgroup=C.defaultdict(list)
    for f in feeds:
        for domain in f["domain_proposals"] or ["Unmapped or unclassified"]:dgroup[domain].append(f)
    for d,values in sorted(dgroup.items()):
        index=[]
        for n,chunk in enumerate(grouped(values,170),1):
            sub=d if len(values)<=170 else f"{d} {n:02d}"
            index.append(ilink("/"+sub,str(n) if len(values)>170 else d))
            ls=[]
            for f in chunk:
                jsname="; ".join(js[k["journal_id"]]["title"] for k in f["journal_links"])
                ls.append("* "+ilink(floc[f["feed_id"]],jsname or f["label"])+" · "+esc(STATUS[f["attribution_status"]])+" · "+esc(GROUPS[f["sample_group"]]))
            put(sub,f"= Scholarly journal register: {d} =\n\n"+banner+"This navigation uses proposed disciplinary mappings. A feed may appear in more than one discipline; a candidate link is not a verified journal–feed association.\n\n"+"\n".join(ls))
        dnav.append("* "+(esc(d)+": " if len(index)>1 else "")+" · ".join(index)+f" ({len(values)} feeds)")
    put("Disciplines","= Scholarly journal register: Disciplines =\n\n"+banner+"Browse proposed BITwiki disciplines, including unmapped records. These mappings are not assertions of journal quality or the topic of each sampled item.\n\n"+"\n".join(dnav))
    publishable=[x for x in entries.values() if has_paper(x)]
    visible_notices=[x for x in entries.values() if x["type"] in {"announcement","announcements","editorial","editorials","correction","corrections","retraction","retractions","news"} and x["confidence"] in {"high","medium"} and x["record_url"]]
    groups=C.defaultdict(list)
    for x in publishable+visible_notices: groups[x["type"]].append(x)
    inav=[]
    for k,xs in sorted(groups.items()):
        seen={}
        for x in sorted(xs,key=lambda v:(v["date"],v["entry_id"]),reverse=True):
            # A paper and a notice must never merge just because identifiers overlap.
            key=("doi",x["doi"]) if x["doi"] and k in PAPER else ("entry",x["entry_id"])
            seen.setdefault(key,x)
        xs=list(seen.values()); links=[]
        for n,chunk in enumerate(grouped(xs,110),1):
            sub=f"Items {k.replace('_',' ')} {n:02d}"
            links.append(ilink("/"+sub,str(n)))
            rr=[[outside(x["record_url"],x["title"] or x["doi"] or "Source record"),esc(x["date"] or "Date not established"),esc(x["confidence"]),ilink(floc[x["feed_id"]],byid[x["feed_id"]]["label"])] for x in chunk]
            put(sub,"= Scholarly journal register: "+TYPES.get(k,k)+" =\n\n"+banner+"This is a dated selection from sampled feeds, not a literature search or a live index. An item can be discoverable even when its feed attribution or journal identity remains provisional. Follow the publication link before citing.\n\n"+tables(["Item","Date reported","Classification confidence","Sampled feed"],rr))
        inav.append("* "+esc(TYPES.get(k,k))+f" ({len(xs)} displayed records): "+" · ".join(links))
    put("Items","= Scholarly journal register: Sampled publications and notices =\n\n"+banner+"Paper results are filtered at the item level. Original research, reviews, and preprints are grouped separately. Notices and editorials have separate groups and are not counted as papers. Results exclude unknown or unlinked items, low-confidence classifications, and paper records with retraction signals. A missing notice is not assurance that no correction or retraction exists.\n\n"+"\n".join(inav))
    n=C.Counter(f["sample_group"] for f in feeds)
    # The concise author-maintained lead plus generated navigation and coverage.
    base=(root/"data/scholarly-journal-register/landing.wiki").read_text()
    put("",base+"\n== Browse the register ==\n"+banner+
        "* '''Find publications and notices:''' "+ilink("/Items","Browse sampled items by type")+". Original research, reviews, and preprints are separate from notices.\n"+
        "* '''Find journals or subscribe:''' "+ilink("/Disciplines","Browse proposed disciplines")+" or "+ilink("/Journals","browse journal titles and ISSNs")+". For subscriptions, "+ilink("/Feeds","browse all feeds")+" or "+ilink("/Feed signals","filter by observed sample signals")+".\n"+
        "* '''Use the data:''' The versioned registry is maintained with the [https://github.com/bitwikiorg/wiki-content BITwiki content source] in <code>data/scholarly-journal-register/</code>. The downloadable <code>registry-data.zip</code> contains JSON shards, CSV indexes, and OPML; its adjacent manifest gives coverage and versions.\n\n"+
        "== Coverage and provenance ==\n"+
        f"This release preserves all {len(feeds):,} audited endpoints. The classification pass recorded {len(entries):,} sampled entry occurrences, not distinct publications. It used bounded samples; access restrictions and inconclusive results are retained. The historical feed audit was not rerun.\n\n"+
        tables(["Sample signal","Endpoints"],[[esc(GROUPS[k]),str(n[k])] for k in GROUPS])+
        "\nFeed labels and aliases come from the original catalogs and audit, not an automatic journal-ID match. Attribution and proposed disciplines retain their evidence separately. The paper view uses dated item-level evidence rather than feed names. The original catalogs are [https://github.com/sg-s/science-journal-feeds Science Journal Feeds] and [https://github.com/AxisLabAI/academic-journal-rss-feeds Academic Journal RSS Feeds]. The data manifest identifies both input releases; records carry their source and receipt identifiers. Use article and publisher links to inspect individual evidence.\n\n[[Category:BITwiki meta]]\n")
    return saved

def data_files(root,feeds,js,entries,cs,pages,runtime_schema):
    manifest={"baseline_sha256":BASE,"entry_release_sha256":cs,"endpoints":len(feeds),"journal_title_era_records_including_candidates":len(js),"sampled_entry_occurrences":len(entries),"generated_wiki_pages":len(pages),"available_domain_labels":sorted(runtime_schema),
              "endpoint_attribution_counts":dict(C.Counter(f["attribution_status"] for f in feeds)),
              "sample_group_counts":dict(C.Counter(f["sample_group"] for f in feeds)),
              "sample_access_dispositions":dict(C.Counter(f["sample_state"] for f in feeds)),
              "entry_type_counts":dict(C.Counter(e["type"] for e in entries.values())),
              "item_occurrences_eligible_for_paper_view":sum(has_paper(e) for e in entries.values())}
    assert set(manifest["sample_group_counts"])<=GROUPS.keys()
    for key,rows in [("feeds",feeds),("journals",list(js.values())),("entries",list(entries.values()))]:
        chunks=[]
        for i,chunk in enumerate(grouped(rows,150),1):
            name=f"{key}/{i:03d}.json"; write_json(root,name,chunk); chunks.append(name)
        manifest[key+"_json_files"]=chunks
    write_csv(root,"feeds.csv",feeds,["feed_id","label","feed_url","attribution_status","declared_types","domain_proposals","sample_group","sample_state","sample_as_of","sample_size","sample_counts"])
    paper=[e for e in entries.values() if has_paper(e)]
    for i,chunk in enumerate(grouped(paper,1200),1):
        write_csv(root,f"paper-items-{i:02d}.csv",chunk,["entry_id","feed_id","work_key","title","type","confidence","doi","record_url","date"])
    op=ET.Element("opml",version="2.0"); head=ET.SubElement(op,"head");ET.SubElement(head,"title").text="BITwiki scholarly subscriptions: sampled signals (not a paper-only export)"
    body=ET.SubElement(op,"body")
    leaves=[]
    for g,lab in GROUPS.items():
        node=ET.SubElement(body,"outline",text=lab,title=lab)
        for f in feeds:
            if f["sample_group"]==g and f["feed_url"]:
                ET.SubElement(node,"outline",text=f["label"],title=f["label"],type="rss",xmlUrl=f["feed_url"]);leaves.append(f["feed_id"])
    assert len(leaves)==len(set(leaves))
    manifest["opml_unique_publishable_urls"]=len(leaves)
    manifest["unexportable_url_records_retained"]=len(feeds)-len(leaves)
    wfile(root,D/"subscriptions.opml",ET.tostring(op,encoding="unicode"))
    write_json(root,"manifest.json",manifest)
    data_root=root/D
    files=(manifest["feeds_json_files"]+manifest["journals_json_files"]+manifest["entries_json_files"]+
           ["feeds.csv","subscriptions.opml","manifest.json"]+
           [f"paper-items-{i:02d}.csv" for i,_ in enumerate(grouped(paper,1200),1)])
    with zipfile.ZipFile(data_root/"registry-data.zip","w") as z:
        for name in sorted(files):
            info=zipfile.ZipInfo(name,date_time=(2026,12,11,0,0,0))
            z.writestr(info,(data_root/name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=8)
    # Every in-project link to a generated title must resolve, even if the
    # target does not provide true subpage behavior or a dynamic query engine.
    titles={x.removeprefix("BITwiki/").removesuffix(".mediawiki") for x in pages}
    for f,text in pages.items():
        for t,anchor in re.findall(r"\[\[BITwiki:(Scholarly journal register(?:/[^#|\]]+)?)(?:#([^|\]]+))?\|",text):
            assert t in titles,(f,t)
            if anchor: assert f'id="{anchor}"' in pages["BITwiki/"+t+".mediawiki"],(f,t,anchor)
    assert all(len(x.encode())<260000 for x in pages.values())
    print(json.dumps(manifest,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
