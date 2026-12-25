"""#11038 and #11109 OMF, #11397 damaged AC-3, #9715 Opus in Bounce. Usage: check_soundcraft.py BINARY CLI INPUTS WORK TAG"""
import json, os, sys
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
app = App("soundcraft", binary, work)
try:
    for name in ("44100-at-25fps", "nested-gains"):
        plan = app.run("file.preview_aaf", path=os.path.join(inputs, name + ".omf"), media_dir=work)
        print(name, {k: plan[k] for k in ("sample_rate", "frame_rate", "start_timecode", "warnings")})
        app.run("session.new", name=name, sample_rate=plan["sample_rate"], force=True) if False else None
        print(" import", app.attempt("file.import_aaf", plan=plan["plan"], media_dir=work, selected=[0])); app.run("view.zoom_fit"); app.shot(f"soundcraft-{name}-{tag}")
    for name in ("good", "damaged-first", "damaged-middle"):
        print(name, app.attempt("file.import_audio", path=os.path.join(inputs, name + ".ac3")))
    app.run("view.zoom_fit"); app.shot(f"soundcraft-ac3-{tag}")
    out = os.path.join(work, f"mix-{tag}.opus"); print("bounce", app.attempt("file.bounce_mix", path=out, sample_rate=48000)); print(os.path.exists(out) and os.path.getsize(out))
finally: app.close()
