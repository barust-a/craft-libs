"""#10991 a dialog's whole-number rows. Usage: check_photocraft.py BINARY CLI INPUTS WORK TAG"""
import json, os, sys, time
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
app = App("photocraft", binary, work)
def top(): return app("ui.inspect")["dialogs"][-1:]
def confirm():
    print("  OK:", json.dumps(app("ui.dialog.confirm", dialog="top"))[:300]); time.sleep(1)
def look(command, params, field):
    print(command, "run with", params, app.attempt(command, **params)[:120])
    app("ui.menu.invoke", id=command); time.sleep(1.5); print("  reopened:", json.dumps(top())[:700]); app.shot(f"photocraft-{command.split('.')[-1]}-{tag}")
    app("ui.dialog.set", dialog="top", field=field, value=5.4); time.sleep(0.5); print("  set 5.4:", json.dumps(top())[:700]); confirm()
try:
    app.run("file.new", width=600, height=400, resolution=72); app.run("select.rect", x=200, y=120, width=200, height=160)
    look("select.modify.expand", {"radius": 6.687}, "radius"); app.run("select.deselect")
    look("filter.pixelate.crystallize", {"cellSize": 6.687}, "cellSize")
finally: app.close()
