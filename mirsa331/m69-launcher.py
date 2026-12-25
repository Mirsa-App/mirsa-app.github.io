# Mirsa a-Shell installer launcher. Pins the exact reviewed release; verifies SHA256 in memory before anything is written or run.
import contextlib, re, fcntl, hashlib, json, math, os, pathlib, runpy, secrets, stat, sys, time, urllib.request

os.environ["MIRSA_LANG"] = "ar"

BINDING = {'attempt_id': 'm69-mirsa331-38b7e1e4dc7b22291ae24516', 'release_sha256': 'f038adc5f55e53322386f97c15fe185608e20dc436c51d309aadfaf7eb614c64', 'files': [{'name': 'm69-bootstrap.py', 'url': 'https://mirsa-app.github.io/mirsa331/m69-bootstrap.py', 'sha256': '4c6be501cc0e7233ac79472498a42ff89e1865bfb462ea791a0804ba182a4de0', 'size': 84920}, {'name': 'm69-release.json', 'url': 'https://mirsa-app.github.io/mirsa331/m69-release.json', 'sha256': 'f038adc5f55e53322386f97c15fe185608e20dc436c51d309aadfaf7eb614c64', 'size': 1891}]} # authenticated69 generation required

COOLDOWN_SECONDS = 60
MAX_PINNED_FILE_BYTES = 1024 * 1024

MESSAGES = {
    "verify": {
        "ar": "فشل التحقق من ملفات المثبّت. ما شغّلت شي.",
        "en": "Installer file verification failed. Nothing was run.",
        "de": "Die Installationsdateien konnten nicht verifiziert werden. Nichts wurde ausgeführt.",
        "kmr": "Piştrastkirina pelên sazkirinê têk çû. Ti tişt nehat xebitandin.",
        "ckb": "پشتڕاستکردنەوەی پەڕگەکانی دامەزرێنەر سەرکەوتوو نەبوو. هیچ شتێک جێبەجێ نەکرا.",
    },
    "prepare": {
        "ar": "ما قدرت نزّل أو جهّز المثبّت بأمان. جرّب الأمر بنفسك بعد شوي.",
        "en": "The installer could not be downloaded or prepared safely. Run the command yourself again shortly.",
        "de": "Der Installer konnte nicht sicher geladen oder vorbereitet werden. Führe den Befehl später selbst erneut aus.",
        "kmr": "Sazker bi ewlehî nehat daxistin an amadekirin. Piştî demeke kurt fermanê xwe ji nû ve bimeşîne.",
        "ckb": "نەتوانرا دامەزرێنەر بە سەلامەتی دابەزێنرێت یان ئامادە بکرێت. دوای کەمێک خۆت فەرمانەکە دووبارە جێبەجێ بکە.",
    },
    "wait": {
        "ar": "استنى {seconds} ثانية قبل محاولة جديدة.",
        "en": "Wait {seconds} seconds before another attempt.",
        "de": "Warte vor einem neuen Versuch {seconds} Sekunden.",
        "kmr": "Berî hewldaneke din {seconds} çirkeyan bisekine.",
        "ckb": "پێش هەوڵێکی تر {seconds} چرکە چاوەڕێ بکە.",
    },
    "busy": {
        "ar": "في محاولة تثبيت شغّالة. سكّرها قبل ما تبدأ محاولة جديدة.",
        "en": "An installer is already running. Close it before starting another attempt.",
        "de": "Eine Installation läuft bereits. Beende sie vor einem neuen Versuch.",
        "kmr": "Sazkerek jixwe dixebite. Berî hewldaneke din wê bigire.",
        "ckb": "دامەزرێنەرێک هەر ئێستا کار دەکات. پێش هەوڵێکی تر دایبخە.",
    },
    "unsafe": {
        "ar": "ما قدرت أتحقق من حالة المحاولات بأمان. ما بدأت محاولة جديدة.",
        "en": "The attempt state could not be checked safely. No new attempt was started.",
        "de": "Der Versuchsstatus konnte nicht sicher geprüft werden. Kein neuer Versuch wurde gestartet.",
        "kmr": "Rewşa hewldanan bi ewlehî nehat kontrolkirin. Hewldaneke nû dest pê nekir.",
        "ckb": "نەتوانرا دۆخی هەوڵەکان بە سەلامەتی بپشکنرێت. هیچ هەوڵێکی نوێ دەستی پێ نەکرد.",
    },
}


def message(key, **values):
    raw = (os.environ.get("MIRSA_LANG") or os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG", "en")).lower().replace("_", "-").split(".")[0]
    lang = "ckb" if raw.startswith(("ckb", "sor")) else raw.split("-")[0]
    return MESSAGES[key].get(lang, MESSAGES[key]["en"]).format(**values)








class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def pinned_get(url, digest, size, http=None, clock=time.monotonic):
    if (type(size) is not int or not 0<size<=1024*1024
            or type(digest) is not str or re.fullmatch("[0-9a-f]{64}",digest) is None):
        raise ValueError("Invalid immutable file binding")
    client=http or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPSHandler())
    req=urllib.request.Request(url,headers={"User-Agent":"Mirsa-aShell-Installer/1","Accept-Encoding":"identity"})
    until=clock()+180
    with client.open(req,timeout=30) as response:
        if (response.status!=200 or response.geturl()!=url
                or response.headers.get("Content-Encoding","identity")!="identity"
                or response.headers.get("Content-Length",str(size))!=str(size)):
            raise ValueError("Unexpected immutable response")
        chunks=[];count=0
        while True:
            if clock()>=until:raise ValueError("Download deadline")
            chunk=response.read1(min(65536,size-count+1))
            if clock()>=until:raise ValueError("Download deadline")
            if not chunk:break
            count+=len(chunk)
            if count>size:raise ValueError("Exact size exceeded")
            chunks.append(chunk)
    raw=b"".join(chunks)
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("Immutable file binding mismatch")
    return raw

def launch():
    if BINDING is None:
        raise ValueError("Unbound .69 launcher")
    blobs=[]
    for item in BINDING["files"]:
        blobs.append((item["name"],pinned_get(item["url"],item["sha256"],item["size"])))
    # All files verified inside-out before any file write or execution.
    for name,raw in blobs:
        fd=os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            if f.write(raw)!=len(raw):raise OSError("Incomplete immutable write")
            f.flush();os.fsync(f.fileno())
    sys.argv=["m69-bootstrap.py","--release","m69-release.json",
              "--release-sha256",BINDING["release_sha256"],"--install",
              "--attempt-id",BINDING["attempt_id"]]
    runpy.run_path("m69-bootstrap.py",run_name="__main__")



def main():
    if (type(BINDING) is not dict or re.fullmatch(r"m69-[A-Za-z0-9_-]{16,80}",BINDING.get("attempt_id","")) is None):
        raise SystemExit("Unbound .69 source, no attempt permitted")
    docs=pathlib.Path.home()/"Documents"
    for p in (docs,*docs.parents):
        if p.is_symlink() or not p.is_dir():
            raise SystemExit(message("unsafe"))
    root=docs/".mirsa69-launches"
    if root.is_symlink():raise SystemExit(message("unsafe"))
    root.mkdir(mode=0o700,exist_ok=True)
    info=root.stat()
    if info.st_uid!=os.getuid() or info.st_mode & 0o077 or not stat.S_ISDIR(info.st_mode):
        raise SystemExit(message("unsafe"))
    attempt=root/BINDING["attempt_id"]
    # Exclusive claim survives all failures. No retry/fallback or overwrite.
    attempt.mkdir(mode=0o700,exist_ok=False)
    os.chdir(attempt)
    launch()



if __name__ == "__main__":
    main()
