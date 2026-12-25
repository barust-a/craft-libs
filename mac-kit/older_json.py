"""older_json.py SAMPLE.designcraft OUT.json: the sample as the single JSON file older versions wrote"""
import base64, json, sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); d = json.loads(z.read("document.json")); d.setdefault("format", 1)
d["assetData"] = {n.split("/")[-1].split(".")[0]: base64.b64encode(z.read(n)).decode() for n in z.namelist() if n.startswith("assets/")}
json.dump(dict(sorted(d.items())), open(sys.argv[2], "w"), separators=(",", ":"))
