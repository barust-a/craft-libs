"""#11047 translated transition names, #9659 drop-frame timecode. Usage: check_filmcraft.py BINARY CLI INPUTS WORK TAG"""
import json, os, sys
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
app = App("filmcraft", binary, work)
try:
    for name in ("german-cross-dissolve", "german-dip-to-black"):
        app.run("file.newProject", force=True) if name != "german-cross-dissolve" else None
        reply = app.run("file.import", paths=[os.path.join(inputs, name + ".prproj")])
        document = reply["documents"][0]; app.run("sequence.open", item=document["sequences"][0])
        kinds = [t["effect"] for track in app("sequence.inspect")["sequence"]["tracks"] for t in track.get("transitions", [])] if False else ""
        print(name, "report:", document["report"]); app.shot(f"filmcraft-{name}-{tag}")
    app.run("file.newSequence", name="Drop frame", fps=29.97); app.run("sequence.settings", dropFrame=True)
    for typed in ("00;00;59;29", "00;00;59;30", "00;00;60;00", "00;01;00;02"):
        print(typed, app.attempt("playhead.set", timecode=typed))
    app.run("playhead.set", timecode="00;00;59;30"); app.shot(f"filmcraft-timecode-{tag}")
finally: app.close()
