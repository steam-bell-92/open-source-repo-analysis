#!/usr/bin/env python3
"""Static validation of pbip/ (NO Power BI engine involved):
 1. every report JSON validates against Microsoft's published PBIR JSON schemas (reference/schemas)
 2. every table/column/measure referenced by a visual exists in the TMDL model
 3. TMDL structure sanity: relationships point at real columns, sortByColumn targets exist, DAX measure/column references resolve,
    no measure references a missing measure, balanced parentheses/quotes in DAX
Exit code 1 on any problem."""
import json, os, re, sys, glob
import warnings; warnings.filterwarnings('ignore')
from jsonschema import Draft7Validator, RefResolver
R = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCH = os.path.join(R, "reference", "schemas"); P = os.path.join(R, "pbip")
B = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
HOST = "https://developer.microsoft.com/json-schemas/"
store = {}
for dp, _, fs in os.walk(os.path.join(SCH, "web")):
    for f in fs:
        rel = os.path.relpath(os.path.join(dp, f), os.path.join(SCH, "web")).replace("\\", "/")
        store[HOST + rel] = json.load(open(os.path.join(dp, f)))
problems = []
schema_fallbacks = []
def validate(path, schema_name):
    inst = json.load(open(path))
    schema_uri = inst.get("$schema", "")
    if schema_uri in store:
        sch = store[schema_uri]
    else:
        family = schema_name.split("/", 1)[0]
        prefix = f"{B}/{family}/"
        candidates = [u for u in store if u.startswith(prefix) and u.endswith("/schema.json")]
        if not candidates:
            problems.append(f"SCHEMA {os.path.relpath(path, P)}: no bundled schema for {family}")
            return
        version_key = lambda u: tuple(int(x) for x in re.findall(r"\d+", u[len(prefix):]))
        fallback_uri = max(candidates, key=version_key)
        sch = store[fallback_uri]
        schema_fallbacks.append((schema_uri, fallback_uri))
        inst = dict(inst)
        inst["$schema"] = fallback_uri
        if family == "report":
            inst.pop("linguisticSchemaSyncVersion", None)
    res = RefResolver.from_schema(sch, store=store)
    for e in sorted(Draft7Validator(sch, resolver=res).iter_errors(inst), key=lambda e: list(e.path))[:5]:
        problems.append(f"SCHEMA {os.path.relpath(path, P)}: {'/'.join(map(str, e.path))}: {e.message[:200]}")

rep = glob.glob(f"{P}/*.Report")[0]; sm = glob.glob(f"{P}/*.SemanticModel")[0]
validate(f"{rep}/definition/report.json", "report/3.3.0"); validate(f"{rep}/definition/version.json", "versionMetadata/1.0.0")
validate(f"{rep}/definition/pages/pages.json", "pagesMetadata/1.0.0")
for f in glob.glob(f"{rep}/definition/pages/*/page.json"): validate(f, "page/2.1.0")
vis = glob.glob(f"{rep}/definition/pages/*/visuals/*/visual.json")
for f in vis: validate(f, "visualContainer/2.9.0")
page_dirs = [d for d in glob.glob(f"{rep}/definition/pages/*") if os.path.isdir(d)]
mobile_files = glob.glob(f"{rep}/definition/pages/*/visuals/*/mobile.json")
mobile_versions = set()
mobile_overlaps = 0
for page_dir in page_dirs:
    visual_dirs = {
        os.path.basename(os.path.dirname(f))
        for f in glob.glob(f"{page_dir}/visuals/*/visual.json")
    }
    page_mobile = glob.glob(f"{page_dir}/visuals/*/mobile.json")
    mobile_dirs = {os.path.basename(os.path.dirname(f)) for f in page_mobile}
    if not page_mobile:
        problems.append(f"MOBILE {os.path.basename(page_dir)}: no phone layout visuals")
    if visual_dirs != mobile_dirs:
        missing = sorted(visual_dirs - mobile_dirs)
        orphaned = sorted(mobile_dirs - visual_dirs)
        problems.append(f"MOBILE {os.path.basename(page_dir)}: missing={missing}, orphaned={orphaned}")
    positions = []
    for f in page_mobile:
        try:
            data = json.load(open(f, encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"MOBILE {os.path.relpath(f, P)}: invalid JSON: {e}")
            continue
        schema_uri = data.get("$schema", "")
        match = re.search(r"/visualContainerMobileState/([^/]+)/schema\.json$", schema_uri)
        if not match:
            problems.append(f"MOBILE {os.path.relpath(f, P)}: unexpected schema URI {schema_uri!r}")
        else:
            mobile_versions.add(match.group(1))
        pos = data.get("position", {})
        required = ("x", "y", "width", "height")
        if not isinstance(pos, dict) or any(
            not isinstance(pos.get(k), (int, float)) or isinstance(pos.get(k), bool)
            for k in required
        ):
            problems.append(f"MOBILE {os.path.relpath(f, P)}: position requires numeric x, y, width, height")
            continue
        if pos["x"] < 0 or pos["y"] < 0 or pos["width"] <= 0 or pos["height"] <= 0:
            problems.append(f"MOBILE {os.path.relpath(f, P)}: invalid phone position {pos}")
        if pos["x"] + pos["width"] > 324.5:
            problems.append(f"MOBILE {os.path.relpath(f, P)}: exceeds 324-unit portrait canvas")
        positions.append(pos)
    for i, a in enumerate(positions):
        for b in positions[i + 1:]:
            dx = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"])
            dy = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"])
            if dx > 0.5 and dy > 0.5:
                mobile_overlaps += 1
if mobile_overlaps:
    problems.append(f"MOBILE {mobile_overlaps} overlapping visual pairs")
mobile_schema_exact = all(
    f"{B}/visualContainerMobileState/{version}/schema.json" in store
    for version in mobile_versions
)
print(f"schema checks: report, version, pages, {len(page_dirs)} pages, {len(vis)} visuals (current report/visual schemas may use documented fallbacks)")
print(f"mobile layouts: {len(mobile_files)} visual states across {sum(bool(glob.glob(f'{d}/visuals/*/mobile.json')) for d in page_dirs)}/{len(page_dirs)} pages; overlaps: {mobile_overlaps}; schema versions: {sorted(mobile_versions)}")
if mobile_versions and not mobile_schema_exact:
    print("mobile-state JSON/position structure and page coverage checked; exact declared mobile schema is unavailable locally")

# ---- parse model
tables = {}; measures = {}
for f in glob.glob(f"{sm}/definition/tables/*.tmdl"):
    t = open(f, encoding="utf-8").read(); name = re.match(r"table (\S+)", t).group(1)
    tables[name] = {"cols": set(re.findall(r"^\tcolumn (\S+)", t, re.M)), "sort": re.findall(r"^\t\tsortByColumn: (\S+)", t, re.M)}
    for m in re.finditer(r"^\tmeasure (?:'([^']+)'|([^\s=]+)) =(.*?)(?=^\t(?:measure |column |partition |///)|\Z)", t, re.M | re.S):
        body = re.sub(r"^\t\t(formatString|displayFolder|lineageTag):.*$", "", m.group(3), flags=re.M).strip()
        measures[m.group(1) or m.group(2)] = body
    for s in tables[name]["sort"]:
        if s not in tables[name]["cols"]: problems.append(f"MODEL {name}: sortByColumn {s} missing")
    if "partition" not in t: problems.append(f"MODEL {name}: no partition")
rels = open(f"{sm}/definition/relationships.tmdl").read()
for a, b in re.findall(r"fromColumn: (\S+)\n\ttoColumn: (\S+)", rels):
    for x in (a, b):
        t, c = x.split(".")
        if c not in tables.get(t, {}).get("cols", ()): problems.append(f"MODEL relationship column {x} missing")
print(f"model: {len(tables)} tables, {len(measures)} measures, {len(re.findall('fromColumn', rels))} relationships")

# ---- DAX reference checks
for name, dax in measures.items():
    code = re.sub(r'"(?:[^"]|"")*"', '""', dax)                         # strip string literals
    if code.count("(") != code.count(")"): problems.append(f"DAX {name}: unbalanced parentheses")
    if dax.count('"') % 2: problems.append(f"DAX {name}: odd number of quotes")
    for t, c in re.findall(r"\b([A-Za-z_]+)\[([^\]]+)\]", code):
        if t not in tables: problems.append(f"DAX {name}: unknown table {t}")
        elif c not in tables[t]["cols"]: problems.append(f"DAX {name}: unknown column {t}[{c}]")
    for c in re.findall(r"(?<![A-Za-z_\]])\[([^\]]+)\]", code):
        if c not in measures: problems.append(f"DAX {name}: unknown measure [{c}]")
    # circular refs (simple)
def deps(n, seen=()):
    code = re.sub(r'"(?:[^"]|"")*"', '""', measures[n])
    for c in re.findall(r"(?<![A-Za-z_\]])\[([^\]]+)\]", code):
        if c in seen or c == n: problems.append(f"DAX circular reference {n} -> {c}")
        elif c in measures: deps(c, seen + (n,))
for n in measures: deps(n)

# ---- visual field references
used = set(); n = 0
def source_aliases(o, aliases):
    if isinstance(o, dict):
        for item in o.get("From", []):
            if isinstance(item, dict) and item.get("Name") and item.get("Entity"):
                aliases[item["Name"]] = item["Entity"]
        for value in o.values(): source_aliases(value, aliases)
    elif isinstance(o, list):
        for value in o: source_aliases(value, aliases)
def source_entity(source_ref, aliases):
    return source_ref.get("Entity") or aliases.get(source_ref.get("Source"))
def walk(o, aliases):
    global n
    if isinstance(o, dict):
        for k in ("Column", "Measure"):
            if k in o and isinstance(o[k], dict) and "Property" in o[k]:
                ent = source_entity(o[k]["Expression"]["SourceRef"], aliases); prop = o[k]["Property"]; n += 1
                if k == "Measure":
                    if ent != "_Measures" or prop not in measures: problems.append(f"VISUAL unknown measure {ent}.{prop}")
                    else: used.add(prop)
                elif prop not in tables.get(ent, {}).get("cols", ()): problems.append(f"VISUAL unknown column {ent}.{prop}")
        for v in o.values(): walk(v, aliases)
    elif isinstance(o, list):
        for v in o: walk(v, aliases)
for f in vis:
    data = json.load(open(f, encoding="utf-8"))
    aliases = {}
    source_aliases(data, aliases)
    walk(data, aliases)
page_meta = json.load(open(f"{rep}/definition/pages/pages.json", encoding="utf-8"))
page_dirs = {os.path.basename(d) for d in glob.glob(f"{rep}/definition/pages/*") if os.path.isdir(d)}
if set(page_meta.get("pageOrder", [])) != page_dirs:
    problems.append("NAVIGATION pageOrder does not match report page folders")
if page_meta.get("activePageName") not in page_dirs:
    problems.append("NAVIGATION activePageName does not identify a report page")
layout_overlaps = 0
slicers_by_page = {}
interaction_defaults = []
for f in vis:
    d = json.load(open(f, encoding="utf-8")); p = d["position"]
    aliases = {}
    source_aliases(d, aliases)
    if p["x"] < 0 or p["y"] < 0 or p["x"] + p["width"] > 1280 or p["y"] + p["height"] > 720: problems.append(f"LAYOUT {os.path.relpath(f, P)} outside 1280x720")
    page_id = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(f))))
    visual = d.get("visual", {})
    if visual.get("visualType") == "slicer":
        entities = []
        def find_slicer_fields(o):
            if isinstance(o, dict):
                for k in ("Column", "Measure"):
                    if k in o and isinstance(o[k], dict) and "Property" in o[k]:
                        ent = source_entity(o[k]["Expression"]["SourceRef"], aliases)
                        entities.append(f"{ent}[{o[k]['Property']}]")
                for value in o.values(): find_slicer_fields(value)
            elif isinstance(o, list):
                for value in o: find_slicer_fields(value)
        find_slicer_fields(visual.get("query", {}))
        slicers_by_page.setdefault(page_id, []).extend(entities)
    if visual.get("drillFilterOtherVisuals") is not False:
        interaction_defaults.append(os.path.relpath(f, P))
for page_id in page_meta.get("pageOrder", []):
    page_visuals = [json.load(open(f)) for f in vis if os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(f)))) == page_id]
    for i, a in enumerate(page_visuals):
        pa = a["position"]
        for b in page_visuals[i + 1:]:
            pb = b["position"]
            dx = min(pa["x"] + pa["width"], pb["x"] + pb["width"]) - max(pa["x"], pb["x"])
            dy = min(pa["y"] + pa["height"], pb["y"] + pb["height"]) - max(pa["y"], pb["y"])
            if dx > 0.5 and dy > 0.5:
                layout_overlaps += 1
if layout_overlaps:
    problems.append(f"LAYOUT {layout_overlaps} overlapping visual pairs")
print(f"visual field references checked: {n}; measures used by visuals: {len(used)}/{len(measures)}")
print(f"navigation: {len(page_meta.get('pageOrder', []))} ordered pages; layout overlaps: {layout_overlaps}")
print("slicers by page:", {next((json.load(open(f"{rep}/definition/pages/{pid}/page.json")).get("displayName") for f in glob.glob(f"{rep}/definition/pages/{pid}/page.json")), pid): slicers_by_page.get(pid, []) for pid in page_meta.get("pageOrder", [])})
required_state_slicers = {
    "5b891c5437c45f3b9fcd": "PullRequests[Outcome]",
    "5f0dc652edf55ede8020": "Issues[state]",
}
for page_id, field in required_state_slicers.items():
    if field not in slicers_by_page.get(page_id, []):
        problems.append(f"SLICER {page_id}: expected {field}")
print(f"visual interaction defaults enabled: {len(interaction_defaults)}/{len(vis)} (Desktop interaction behavior still requires manual testing)")
print(f"schema fallback instances: {len(schema_fallbacks)}; exact current-version schema validation is not claimed")
if schema_fallbacks:
    print("  compatibility validation uses a copy with fallback $schema; newer report linguisticSchemaSyncVersion is omitted from that copy")
for source, fallback in sorted(set(schema_fallbacks)):
    print(f"  {source} -> bundled {fallback}")
print("unused measures (kept as building blocks):", sorted(set(measures) - used)[:40])
print("\nPROBLEMS:" if problems else "\nNo problems found."); [print(" -", p) for p in problems]; sys.exit(1 if problems else 0)
