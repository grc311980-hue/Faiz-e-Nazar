import urllib.request,re,html,json,time
from concurrent.futures import ThreadPoolExecutor
ROOT="1uDsKGcdZmv0j5D8k-kPJSue7G_HBjxd9"
def get(fid):
    for i in range(5):
        try:
            rq=urllib.request.Request(f"https://drive.google.com/embeddedfolderview?id={fid}#list",headers={"User-Agent":"Mozilla/5.0","Accept-Language":"en"})
            return urllib.request.urlopen(rq,timeout=60).read().decode("utf-8")
        except Exception as e:
            err=e;time.sleep(3*(i+1))
    raise err
def entries(page):
    out=[]
    for block in page.split('class="flip-entry"')[1:]:
        href=re.search(r'href="([^"]+)"',block).group(1)
        title=html.unescape(re.search(r'class="flip-entry-title">(.*?)</div>',block,re.S).group(1))
        m=re.search(r'/folders/([\w-]+)',href)
        if m: out.append(("folder",m.group(1),title))
        else: out.append(("file",re.search(r'/d/([\w-]+)',href).group(1),title))
    return out
files,folders=[],[]
def walk(fid,path):
    es=entries(get(fid))
    folders.append({"path":path,"count":len(es)})
    for kind,i,t in es:
        if kind=="folder": walk(i,path+[t])
        else: files.append({"id":i,"title":t,"path":path})
walk(ROOT,[])
json.dump({"files":files,"folders":folders},open("listing.json","w"),ensure_ascii=False,indent=0)
print(len(files),len(folders))
