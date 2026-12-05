# Mirsa a-Shell installer launcher. Pins the exact reviewed release; verifies SHA256 before running anything.
import hashlib, os, pathlib, runpy, secrets, sys, urllib.request

COMMIT = "aa5a32726d62cc9dfd036e570ee4d54a49f0262c"
BASE = "https://raw.githubusercontent.com/Alaaaya/Mirsa-iOS/" + COMMIT + "/ashell-port-installer/"
FILES = (
    ("mirsa-terminal-bootstrap.py", "bootstrap.py", "fa0709108b0eb0f6de02dab4290969b77bee7c5c8db0d3110178673f6db2fb7a"),
    ("mirsa-terminal-release.json", "review-release.json", "fb26eed11dc6c8a322ccffffddf6a099491dd425f78c5e5635912bac944a8e16"),
)
RELEASE_SHA256 = "fb26eed11dc6c8a322ccffffddf6a099491dd425f78c5e5635912bac944a8e16"

docs = pathlib.Path.home() / "Documents"
if docs.is_dir():
    os.chdir(docs)
for name, remote, _ in FILES:
    pathlib.Path(name).write_bytes(urllib.request.urlopen(BASE + remote, timeout=60).read())
for name, _, sha in FILES:
    if hashlib.sha256(pathlib.Path(name).read_bytes()).hexdigest() != sha:
        sys.exit("Verification failed: " + name)
sys.argv = [
    "mirsa-terminal-bootstrap.py", "--release", "mirsa-terminal-release.json",
    "--release-sha256", RELEASE_SHA256, "--install",
    "--attempt-id", "web-" + secrets.token_hex(4),
]
runpy.run_path("mirsa-terminal-bootstrap.py", run_name="__main__")
