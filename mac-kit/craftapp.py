"""Start one Craft app with a throwaway profile and drive it through its own control channel (no mouse, no keyboard)."""
import json, os, secrets, shutil, signal, socket, subprocess, time

class App:
    def __init__(self, name, binary, work, args=(), port=17800):
        self.name, self.work = name, work
        self.port = port + sum(map(ord, name + binary)) % 900
        profile = os.path.join(work, "profile-" + os.path.basename(binary)); shutil.rmtree(profile, ignore_errors=True); os.makedirs(profile)
        token = secrets.token_hex(32); token_file = os.path.join(profile, "tok")
        with open(token_file, "w") as f: f.write(token)
        os.chmod(token_file, 0o600)
        up = name.upper()
        env = dict(os.environ, **{f"{up}_CONFIG_DIR": profile, f"{up}_PROFILE_DIR": profile, f"{up}_DATA_DIR": profile, "HOME": profile, f"{up}_CONTROL_TOKEN": token})
        args = list(args)
        if name == "photocraft":
            env.pop(f"{up}_CONTROL_TOKEN")
            args += ["--control-token-file", token_file, "--automation-read-root", work, "--automation-write-root", work]
        if name == "soundcraft": args += ["--no-audio"]
        self.log = open(os.path.join(work, os.path.basename(binary) + ".log"), "w")
        self.process = subprocess.Popen([binary, "--control", str(self.port), *args], env=env, stdout=self.log, stderr=subprocess.STDOUT, cwd=work)
        for _ in range(180):
            try: self.sock = socket.create_connection(("127.0.0.1", self.port)); break
            except OSError:
                if self.process.poll() is not None: raise SystemExit(open(self.log.name).read()[-2000:])
                time.sleep(0.5)
        self.sock.settimeout(120); self.file = self.sock.makefile("rw"); self.n = 0
        if name == "soundcraft":
            line = next(l for l in open(self.log.name) if "CONTROL_TOKEN_FILE=" in l); token = open(line.split("=", 1)[1].strip()).read().strip()
        if name != "designcraft": self("auth", token=token)
        time.sleep(3)
    def __call__(self, method, **params):
        self.n += 1
        self.file.write(json.dumps({"id": self.n, "method": method, "params": params}) + "\n"); self.file.flush()
        while True:
            line = self.file.readline()
            if not line: raise RuntimeError(method + ": connection closed")
            reply = json.loads(line)
            if reply.get("id") == self.n: break
        if reply.get("error"): raise RuntimeError(f"{method} {str(params)[:150]}: {reply['error']}")
        return reply.get("result")
    def run(self, command, **params): return self("engine.execute", command=command, params=params)
    def attempt(self, command, **params):
        try: return "ok: " + json.dumps(self.run(command, **params))[:400]
        except RuntimeError as e: return "refused: " + str(e)[:400]
    def shot(self, name):
        time.sleep(1.5); path = os.path.join(self.work, name + ".png"); self("ui.screenshot", path=path); return path
    def close(self):
        self.process.send_signal(signal.SIGTERM)
        try: self.process.wait(15)
        except subprocess.TimeoutExpired: self.process.kill()
