#!/usr/bin/env python3
"""Download Microsoft's PBIR JSON schemas (and everything they $ref) into reference/schemas/web for offline validation."""
import json, os, re, sys, urllib.request, urllib.parse
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HOST = "https://developer.microsoft.com/json-schemas/"
RAW = "https://raw.githubusercontent.com/microsoft/json-schemas/main/"
D = f"{HOST}fabric/item/report/definition"
seed = [f"{D}/visualContainer/2.9.0/schema.json", f"{D}/report/3.3.0/schema.json", f"{D}/page/2.1.0/schema.json",
        f"{D}/pagesMetadata/1.0.0/schema.json", f"{D}/versionMetadata/1.0.0/schema.json"]
done, todo = {}, list(seed)
while todo:
    u = todo.pop()
    if u in done: continue
    rel = u[len(HOST):]
    try: txt = urllib.request.urlopen(RAW + rel, timeout=30).read().decode()
    except Exception as e: print("FAILED", rel, e); done[u] = None; continue
    path = os.path.join(R, "reference", "schemas", "web", rel); os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w").write(txt); done[u] = True
    for ref in re.findall(r'"\$ref"\s*:\s*"([^"#][^"]*)"', txt):
        todo.append(urllib.parse.urljoin(u, ref.split("#")[0]))
print(len([v for v in done.values() if v]), "schemas fetched;", sum(1 for v in done.values() if v is None), "failed")
