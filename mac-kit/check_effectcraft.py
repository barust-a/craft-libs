"""#9726 an SVG with @import before its rules. Usage: check_effectcraft.py BINARY CLI INPUTS WORK TAG"""
import os, sys
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
app = App("effectcraft", binary, work)
try:
    app.run("comp.new", name="SVG", width=600, height=240)
    print(app.attempt("edit.pasteSvg", svg=open(os.path.join(inputs, "import.svg")).read())); app.shot(f"effectcraft-{tag}")
finally: app.close()
