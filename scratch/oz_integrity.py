#!/usr/bin/env python3
import re, urllib.request, difflib, json, os
from eth import UA

FLAT = "../contracts/target/AGCCToken/AGCCToken.sol"
src = open(FLAT).read()

# Split into segments by "// node_modules/@openzeppelin/..." or "// contracts/..." markers
lines = src.splitlines()
seg_starts = [(i, ln) for i,ln in enumerate(lines)
              if re.match(r'^// (node_modules/@openzeppelin/contracts/|contracts/)', ln)]
segs = {}
for idx,(i,ln) in enumerate(seg_starts):
    end = seg_starts[idx+1][0] if idx+1 < len(seg_starts) else len(lines)
    path = ln[3:].strip()
    segs[path] = "\n".join(lines[i+1:end])

def norm(code):
    out=[]
    for ln in code.splitlines():
        s=ln.strip()
        if s.startswith("// SPDX"): continue
        if s.startswith("pragma solidity"): continue
        if s.startswith("import "): continue
        if re.match(r'^// OpenZeppelin Contracts \(last updated', s): continue
        if s=="": continue
        out.append(s)
    return out

def fetch(url):
    req=urllib.request.Request(url, headers={"User-Agent":UA})
    return urllib.request.urlopen(req,timeout=30).read().decode()

results=[]
os.makedirs("../integrity/openzeppelin_diffs", exist_ok=True)
for path,code in segs.items():
    if not path.startswith("node_modules/@openzeppelin/contracts/"): continue
    rel = path.replace("node_modules/@openzeppelin/","")   # contracts/....sol
    m = re.search(r'last updated v([0-9]+\.[0-9]+\.[0-9]+)', code)
    ver = m.group(1) if m else None
    tag = f"v{ver}" if ver else "master"
    url = f"https://raw.githubusercontent.com/OpenZeppelin/openzeppelin-contracts/{tag}/{rel}"
    try:
        up = fetch(url)
        ok=True
    except Exception as e:
        results.append((rel, ver, "FETCH_FAIL", str(e)[:80])); continue
    a=norm(code); b=norm(up)
    if a==b:
        results.append((rel, ver, "IDENTICAL", ""))
    else:
        diff=list(difflib.unified_diff(b,a,fromfile=f"upstream {tag}",tofile="embedded",lineterm="",n=2))
        # write diff file
        fn="../integrity/openzeppelin_diffs/"+rel.replace("/","__")+".diff"
        open(fn,"w").write("\n".join(diff))
        results.append((rel, ver, f"DIFF ({len(diff)} lines)", fn))

print(f"{'file':60s} {'ver':8s} status")
print("-"*100)
idcount=0
for rel,ver,status,extra in sorted(results):
    print(f"{rel:60s} {str(ver):8s} {status}  {extra if 'DIFF' in status or 'FAIL' in status else ''}")
    if status=="IDENTICAL": idcount+=1
print(f"\n{idcount}/{len(results)} byte-identical (after normalizing SPDX/pragma/import)")
json.dump([{"file":r,"version":v,"status":s,"extra":e} for r,v,s,e in results],
          open("../integrity/openzeppelin_diffs/summary.json","w"), indent=2)
