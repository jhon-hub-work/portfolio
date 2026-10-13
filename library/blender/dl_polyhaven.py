# Download Poly Haven (CC0) 2k textures into assets_src/<slug>/. Usage: python dl_polyhaven.py slug [slug...]
import json, sys, os, urllib.request
UA={"User-Agent":"Mozilla/5.0 portfolio-lookdev"}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=UA))
ROOT = r"D:\Work\Claude\portfolio\library\assets_src"
for slug in sys.argv[1:]:
    d = json.load(get(f"https://api.polyhaven.com/files/{slug}"))
    out = os.path.join(ROOT, slug); os.makedirs(out, exist_ok=True)
    for key in ("Diffuse", "Rough", "nor_gl", "Displacement", "AO"):
        if key not in d: continue
        f = d[key]["2k"]
        f = f.get("jpg") or f.get("png")
        dest = os.path.join(out, os.path.basename(f["url"]))
        if not os.path.exists(dest):
            open(dest,"wb").write(get(f["url"]).read())
        print(slug, key, os.path.basename(dest))
