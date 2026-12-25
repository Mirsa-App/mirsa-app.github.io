"""Generated offline .69 entry candidate. Independent review required."""
import hashlib,re,time,urllib.request
BINDING={'url': 'https://mirsa-app.github.io/mirsa331/m69-launcher.py', 'sha256': '3f2123da95a453476c52d5074339bd26145938b9b44d72bcbd463efc5f1b51c5', 'size': 7325}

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

def main():
    raw=pinned_get(BINDING["url"],BINDING["sha256"],BINDING["size"])
    exec(compile(raw,"m69-launcher.py","exec"),{"__name__":"__main__"})

if __name__=="__main__":
    main()
