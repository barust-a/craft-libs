"""#11314 an older JSON document. Usage: check_designcraft.py BINARY CLI INPUTS WORK TAG"""
import os, sys
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
app = App("designcraft", binary, work)
try:
    print("open", app.attempt("file.open", path=os.path.join(inputs, "older-document.json"))); app.shot(f"designcraft-{tag}")
finally: app.close()
