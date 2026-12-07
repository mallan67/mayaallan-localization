"""Translate only verified public website text. Output is draft, never live site content."""
import argparse, collections, hashlib, json, os, pathlib, re
MODEL = "mydubber-org/m2m100-418M-ct2-int8"
REVISION = "71ff251"
SHA256 = "590e9c7e229e84de8affe7b15487660a286d3d76e44a4ca10e33099b198d9a76"
LANG = {x:x for x in ("es","pt","de","fr","he","it","nl","vi","ja","pl","hi","ru","el","ko")}
LANG.update({"zh-Hans":"zh","zh-Hant":"zh"})
ROOT = pathlib.Path(__file__).resolve().parent
# Preserve URL destinations, numbered references, and the author's identifiers.
PROTECTED = re.compile(r"(\[[0-9]+\]|\]\([^)]+\)|https?://[^\s)]+|Psilocybin Integration Guide|Maya Allan|[0-9]+(?:[.,][0-9]+)?)")
PREFIX = re.compile(r"^(\s*(?:#{1,6}\s+|[-*+]\s+|[0-9]+\.\s+|>\s+)?)")
def digits(s):
    return collections.Counter(re.findall(r"\d+(?:[.,]\d+)?", s))
def refs(s):
    return re.findall(r"\[[0-9]+\]|\]\([^)]+\)|https?://[^\s)]+",s)
def validate(a,b):
    if not b.strip() or a.strip()==b.strip():
        if a.strip() and re.search(r"[A-Za-z]{4,}", PROTECTED.sub("",a)):
            raise ValueError("empty or unchanged translation")
    if digits(a)!=digits(b) or refs(a)!=refs(b):
        raise ValueError("numbers or reference targets changed")
    if len(re.findall(r"(?m)^#{1,6}\s",a))!=len(re.findall(r"(?m)^#{1,6}\s",b)):
        raise ValueError("heading structure changed")
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--locale",choices=LANG,default="pt")
    args=parser.parse_args()
    import ctranslate2, sentencepiece
    from huggingface_hub import snapshot_download
    model=pathlib.Path(snapshot_download(MODEL, revision=REVISION, token=False, allow_patterns=["model.bin","config.json","shared_vocabulary.json","sentencepiece.bpe.model","LICENSE"]))
    with (model/"model.bin").open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=SHA256:
            raise RuntimeError("Model checksum did not match")
    sp=sentencepiece.SentencePieceProcessor(model_file=str(model/"sentencepiece.bpe.model"))
    tr=ctranslate2.Translator(str(model),device="cpu",compute_type="int8",inter_threads=1,intra_threads=4)
    target="__"+LANG[args.locale]+"__"
    converter=None
    if args.locale=="zh-Hant":
        from opencc import OpenCC
        converter=OpenCC("s2twp")
    def piece(s):
        if not s.strip() or not re.search(r"[A-Za-z]",s): return s
        leading=s[:len(s)-len(s.lstrip())]
        trailing=s[len(s.rstrip()):]
        core=s.strip()
        # Chunk at word boundaries; never let the model silently truncate.
        chunks=[]; current=[]
        for word in core.split():
            candidate=" ".join(current+[word])
            if current and len(sp.encode(candidate,out_type=str))>360:
                chunks.append(" ".join(current));current=[word]
            else: current.append(word)
        if current: chunks.append(" ".join(current))
        results=[]
        for chunk in chunks:
            tokens=["__en__",*sp.encode(chunk,out_type=str),"</s>"]
            if len(tokens)>512: raise ValueError("source exceeds safe context")
            result=tr.translate_batch([tokens],target_prefix=[[target]],beam_size=4,max_input_length=512,max_decoding_length=600)[0].hypotheses[0]
            if result and result[0]==target: result=result[1:]
            if len(result)>=598: raise ValueError("translation may be truncated")
            out=sp.decode(result).strip()
            if not out: raise ValueError("empty output")
            results.append(out)
        value=" ".join(results)
        if converter: value=converter.convert(value)
        return leading+value+trailing
    def translate(s):
        lines=[]
        for line in s.split("\n"):
            pre=PREFIX.match(line).group(0)
            body=line[len(pre):]
            # Keep protected syntax and identifiers exactly, translate surrounding text.
            parts=PROTECTED.split(body)
            lines.append(pre+"".join(x if i%2 else piece(x) for i,x in enumerate(parts)))
        out="\n".join(lines)
        validate(s,out)
        return out
    source=json.loads((ROOT/"public-source.json").read_text(encoding="utf-8-sig"))
    outdir=ROOT/"drafts";outdir.mkdir(exist_ok=True)
    path=outdir/(args.locale+".json")
    saved=json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"locale":args.locale,"model":"facebook/m2m100_418M (CTranslate2 int8)","status":"UNREVIEWED - NOT PUBLISHED","items":[]}
    existing={(x["kind"],x["id"],x["source"]) for x in saved["items"]}
    failed=[]
    for item in source:
        key=(item["kind"],item["id"],item["source"])
        if key in existing: continue
        try:
            fields={k:[translate(v) for v in val] if isinstance(val,list) else translate(val) for k,val in item["fields"].items()}
            translated={k:item[k] for k in ("kind","id","url","source")}
            translated["fields"]=fields
            saved["items"].append(translated)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps(saved,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
            tmp.replace(path)
            print("Draft saved:",item["kind"],item["id"],flush=True)
        except Exception as e:
            failed.append({"kind":item["kind"],"id":item["id"],"reason":str(e)})
            print("Rejected:",item["kind"],item["id"],str(e),flush=True)
    print(json.dumps({"locale":args.locale,"saved":len(saved["items"]),"failed":failed},ensure_ascii=False),flush=True)
    if not saved["items"]: raise SystemExit("No verified-structure translation drafts saved")
if __name__=="__main__":
    main()
