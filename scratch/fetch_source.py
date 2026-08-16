#!/usr/bin/env python3
"""Fetch & save a contract's verified source (all formats) to a directory tree."""
import json, os, sys, re
from eth import es_get

def save_source(addr, outdir, label=None):
    addr = addr.lower()
    d = es_get({"module":"contract","action":"getsourcecode","address":addr})
    if d.get("status") != "1" and not (isinstance(d.get("result"), list) and d["result"]):
        print(f"[{addr}] getsourcecode failed: {d.get('message')} / {str(d.get('result'))[:200]}")
        return None
    item = d["result"][0]
    name = item.get("ContractName","")
    src = item.get("SourceCode","")
    meta = {k:item.get(k) for k in ["ContractName","CompilerVersion","OptimizationUsed","Runs",
            "EVMVersion","LicenseType","Proxy","Implementation","ConstructorArguments"]}
    os.makedirs(outdir, exist_ok=True)
    verified = bool(src.strip())
    if not verified:
        print(f"[{addr}] NOT VERIFIED (no source). ContractName={name!r}")
        # still save ABI/meta if present
        json.dump({"address":addr,"verified":False,"meta":meta,"abi":item.get("ABI")},
                  open(os.path.join(outdir,"_meta.json"),"w"), indent=2)
        return {"address":addr,"verified":False,"name":name,"meta":meta,"outdir":outdir}

    files_written = []
    s = src.strip()
    parsed = None
    # Format: {{...}} double-brace standard-json-input
    if s.startswith("{{"):
        try:
            parsed = json.loads(s[1:-1])
        except Exception as e:
            parsed = None
    elif s.startswith("{"):
        # could be standard json input or a {sources:...} dict
        try:
            parsed = json.loads(s)
        except Exception:
            parsed = None

    if parsed and isinstance(parsed, dict) and ("sources" in parsed or "language" in parsed):
        sources = parsed.get("sources", parsed)
        for path, obj in sources.items():
            content = obj.get("content") if isinstance(obj, dict) else obj
            safe = path.replace("..","__")
            fp = os.path.join(outdir, safe)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "w") as f:
                f.write(content)
            files_written.append(safe)
    elif parsed and isinstance(parsed, dict):
        # dict of path->{content}
        for path, obj in parsed.items():
            content = obj.get("content") if isinstance(obj, dict) else str(obj)
            safe = path.replace("..","__")
            fp = os.path.join(outdir, safe)
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "w") as f:
                f.write(content)
            files_written.append(safe)
    else:
        # flattened single file
        fname = (name or "Contract") + ".sol"
        fp = os.path.join(outdir, fname)
        with open(fp, "w") as f:
            f.write(src)
        files_written.append(fname)

    meta["files"] = files_written
    meta["address"] = addr
    meta["verified"] = True
    meta["label"] = label
    json.dump({"address":addr,"verified":True,"name":name,"meta":meta,
               "abi":item.get("ABI"),"files":files_written},
              open(os.path.join(outdir,"_meta.json"),"w"), indent=2)
    print(f"[{addr}] {name}: verified, {len(files_written)} file(s) -> {outdir}")
    for fw in files_written[:40]:
        print("   ", fw)
    return {"address":addr,"verified":True,"name":name,"meta":meta,"files":files_written,"outdir":outdir}

if __name__ == "__main__":
    addr = sys.argv[1]
    outdir = sys.argv[2]
    label = sys.argv[3] if len(sys.argv)>3 else None
    save_source(addr, outdir, label)
