"""Higher-quality draft translation with the benchmarked Hy-MT2 model on the cloud runner."""
import argparse, json, pathlib, re, urllib.request
from translate import validate
ROOT=pathlib.Path(__file__).resolve().parent
LANG={"pt":"Brazilian Portuguese","es":"Spanish","de":"German","fr":"French","it":"Italian","nl":"Dutch","vi":"Vietnamese","zh-Hans":"Simplified Chinese","zh-Hant":"Traditional Chinese","ja":"Japanese","hi":"Hindi","pl":"Polish","ru":"Russian","ko":"Korean"}
PT=[("shrooms","cogumelos"),("magic mushrooms","cogumelos magicos"),("mushroom trip","viagem com cogumelos"),("psilocybin","psilocibina"),("integration","integracao"),("ego dissolution","dissolucao do ego"),("shadow work","trabalho com a sombra"),("inner child","crianca interior"),("afterglow","efeito residual positivo"),("psychedelic","psicodelico")]
# Use proper accents in the actual reference glossary.
PT=[(a,b.replace("magicos","m\u00e1gicos").replace("integracao","integra\u00e7\u00e3o").replace("dissolucao","dissolu\u00e7\u00e3o").replace("crianca","crian\u00e7a").replace("psicodelico","psicod\u00e9lico")) for a,b in PT]
MODEL="Tencent Hy-MT2-7B Q4_K_M (llama.cpp CPU)"
def ask(text,locale):
    if not text.strip(): return text
    terms=PT if locale=="pt" else []
    used=[(a,b) for a,b in terms if a.lower() in text.lower()]
    reference=("Reference the following translations:\n"+"\n".join(a+" translates to "+b for a,b in used)+"\n\n") if used else ""
    style=" Address the reader as voc\u00ea." if locale=="pt" else ""
    prompt=reference+"Translate the following text into "+LANG[locale]+". Preserve every sentence, heading, Markdown link, citation, number, and proper name. Keep the author's educational tone."+style+" Note that you must ONLY output the translated result without any additional explanation:\n\n"+text
    body={"model":"hy-mt2-7b","messages":[{"role":"user","content":prompt}],"max_tokens":min(2300,int(len(text)/1.5)+180),"temperature":0.7,"top_p":0.6,"top_k":20,"repeat_penalty":1.05}
    req=urllib.request.Request("http://127.0.0.1:8080/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=900) as r:
        data=json.load(r)
    ch=data["choices"][0]
    if ch["finish_reason"]!="stop": raise ValueError("Model did not finish translation")
    translated=ch["message"]["content"].strip()
    validate(text,translated)
    if locale=="pt" and re.search(r"psilocybin",text,re.I) and not re.search(r"psilocibin",translated,re.I):
        raise ValueError("Incorrect or omitted psilocybin terminology")
    if re.search(r"psilocin",translated,re.I) and not re.search(r"psilocin",text,re.I):raise ValueError("Different substance introduced")
    if len(text)>100 and len(translated)<len(text)*0.65:raise ValueError("Possible content omitted")
    return translated
def translate_text(text,locale):
    if len(text)<=2200: return ask(text,locale)
    parts=re.split(r"(\n\n+)",text)
    out="".join(part if i%2 else ask(part,locale) for i,part in enumerate(parts))
    validate(text,out)
    return out
def main():
    p=argparse.ArgumentParser();p.add_argument("--locale",choices=LANG,default="pt"); args=p.parse_args()
    source=json.loads((ROOT/"public-source.json").read_text(encoding="utf-8-sig"))
    outdir=ROOT/"drafts";outdir.mkdir(exist_ok=True);file=outdir/(args.locale+".json")
    saved=json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"locale":args.locale,"model":MODEL,"status":"UNREVIEWED - NOT PUBLISHED","items":[]}
    if saved.get("model")!=MODEL: raise RuntimeError("Draft model provenance mismatch; do not reuse failed output")
    existing={(x["kind"],x["id"],x["source"]) for x in saved["items"]}
    failed=[]
    for item in source:
        key=(item["kind"],item["id"],item["source"])
        if key in existing:continue
        print("Translating",item["kind"],item["id"],flush=True)
        try:
            fields={k:[translate_text(v,args.locale) for v in val] if isinstance(val,list) else translate_text(val,args.locale) for k,val in item["fields"].items()}
            result={k:item[k] for k in ("kind","id","url","source")}; result["fields"]=fields
            saved["items"].append(result)
            tmp=file.with_suffix(".tmp");tmp.write_text(json.dumps(saved,ensure_ascii=False,indent=2)+"\n",encoding="utf-8");tmp.replace(file)
            print("Draft saved:",item["id"],flush=True)
        except Exception as e:
            failed.append({"kind":item["kind"],"id":item["id"],"reason":str(e)})
            print("Rejected:",item["id"],str(e),flush=True)
    print(json.dumps({"locale":args.locale,"saved":len(saved["items"]),"failed":failed}),flush=True)
    if not saved["items"]:raise SystemExit("No structural-check-passing drafts")
if __name__=="__main__":main()
