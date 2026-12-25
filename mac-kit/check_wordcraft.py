"""#9723 footnotes and #11107 equations. Usage: check_wordcraft.py BINARY CLI INPUTS WORK TAG"""
import json, os, subprocess, sys
from craftapp import App
binary, cli, inputs, work, tag = sys.argv[1:6]; os.makedirs(work, exist_ok=True)
source = os.path.join(inputs, "drop.tex")
app = App("wordcraft", binary, work)
try:
    print("open", app.attempt("file.open", path=source)); print(app.shot(f"wordcraft-{tag}"))
    saved = os.path.join(work, f"back-{tag}.tex"); print("save", app.attempt("file.saveAs", path=saved))
finally: app.close()
print(open(saved).read().split("\\begin{document}")[1] if os.path.exists(saved) else "nothing saved")
docx = os.path.join(work, f"notes-{tag}.docx")
subprocess.run([cli, "convert", os.path.join(inputs, "footnotes.docx"), os.path.join(work, f"from-docx-{tag}.tex")], check=False)
print(open(os.path.join(work, f"from-docx-{tag}.tex")).read().split("\\begin{document}")[1])
