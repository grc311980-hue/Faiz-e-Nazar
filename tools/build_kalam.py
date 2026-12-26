#!/usr/bin/env python3
"""index.html کی فہرست والی ہر PDF کو Drive سے لا کر ہلکی تصویروں میں بدلتا ہے (آف لائن پڑھنے کے لیے)۔
kalam/<Drive id>/<صفحہ>.webp اور kalam/index.json = {id: [صفحات, نشان]}
tools/refresh.txt میں لکھے id دوبارہ بنائے جاتے ہیں (جب PDF اسی لنک پر بدلی گئی ہو)۔"""
import concurrent.futures as cf, glob, hashlib, io, json, os, random, re, shutil, subprocess, sys, tempfile, time, urllib.request
from PIL import Image

OUT = "kalam"
DEADLINE = time.time() + float(os.environ.get("MAX_MINUTES", "300")) * 60

def ids():
    s = open("index.html", encoding="utf-8").read()
    i = s.index('id="backup"'); block = s[i:s.index("</script>", i)]
    return list(dict.fromkeys(re.findall(r"drive\.google\.com/file/d/([\w-]+)", block)))

def download(fid):
    urls = [f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t",
            f"https://drive.google.com/uc?export=download&id={fid}"]
    error = None
    for attempt in range(5):
        try:
            req = urllib.request.Request(urls[attempt % 2], headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=90).read()
            if data[:5] == b"%PDF-":
                return data
            error = "PDF کے بجائے کچھ اور ملا (شیئرنگ چیک کریں)"
        except Exception as e:
            error = str(e)
        time.sleep(2 ** attempt + random.random())
    raise RuntimeError(error)

def convert(fid, data):
    with tempfile.TemporaryDirectory() as tmp:
        pdf = os.path.join(tmp, "k.pdf")
        open(pdf, "wb").write(data)
        subprocess.run(["pdftoppm", "-gray", "-png", "-scale-to-x", "800", "-scale-to-y", "-1",
                        pdf, os.path.join(tmp, "p")], check=True, timeout=180)
        pages = sorted(glob.glob(os.path.join(tmp, "p-*.png")), key=lambda f: int(f.rsplit("-", 1)[1][:-4]))
        if not pages:
            raise RuntimeError("کوئی صفحہ نہیں بنا")
        made = []
        for f in pages:
            im = Image.open(f).convert("L").point(lambda v: round(v / 17) * 17)  # 16 درجے
            b = io.BytesIO(); im.save(b, "WEBP", lossless=True, method=4)
            made.append(b.getvalue())
    d = os.path.join(OUT, fid)
    shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    for n, blob in enumerate(made, 1):
        open(os.path.join(d, f"{n}.webp"), "wb").write(blob)
    return [len(made), hashlib.sha1(b"".join(made)).hexdigest()[:8]]

def save(index, failed):
    json.dump(index, open(f"{OUT}/index.json", "w"), separators=(",", ":"), sort_keys=True)
    json.dump(failed, open(f"{OUT}/failed.json", "w"), ensure_ascii=False, indent=1, sort_keys=True)

def publish(message):
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    run = lambda *a: subprocess.run(a, check=False).returncode
    paths = [OUT] + [p for p in ["tools/refresh.txt"] if os.path.exists(p)]
    if run("git", "add", "-A", "--", *paths) != 0:
        sys.exit("git add ناکام")
    if run("git", "diff", "--cached", "--quiet") == 0:
        return
    run("git", "commit", "-qm", message)
    for _ in range(4):
        if run("git", "pull", "--rebase", "-q") == 0 and run("git", "push", "-q") == 0:
            return
        time.sleep(10)
    sys.exit("push ناکام")

def main():
    os.makedirs(OUT, exist_ok=True)
    wanted = ids()
    try: index = json.load(open(f"{OUT}/index.json"))
    except FileNotFoundError: index = {}
    refresh = []
    if os.path.exists("tools/refresh.txt"):
        refresh = open("tools/refresh.txt").read().split()
        for fid in refresh: index.pop(fid, None)
        if refresh: open("tools/refresh.txt", "w").close()
    for fid in set(index) - set(wanted):   # فہرست سے نکالے گئے کلام
        index.pop(fid); shutil.rmtree(os.path.join(OUT, fid), ignore_errors=True)
    todo = [f for f in wanted if f not in index]
    print(f"کل {len(wanted)}، بنانے ہیں {len(todo)}", flush=True)
    failed = {}
    def job(fid):
        if time.time() > DEADLINE: raise TimeoutError
        return convert(fid, download(fid))
    for start in range(0, len(todo), 200):
        batch = todo[start:start + 200]
        with cf.ThreadPoolExecutor(4) as ex:
            tasks = {ex.submit(job, f): f for f in batch}
            for t in cf.as_completed(tasks):
                try: index[tasks[t]] = t.result()
                except TimeoutError: pass
                except Exception as e: failed[tasks[t]] = str(e)[:200]
        save(index, failed)
        print(f"تیار {len(index)}، ناکام {len(failed)}", flush=True)
        publish(f"کلام آف لائن: {len(index)}/{len(wanted)}")
        if time.time() > DEADLINE or (len(failed) > 100 and not index): break
    save(index, failed)
    publish(f"کلام آف لائن: {len(index)}/{len(wanted)}")

if __name__ == "__main__":
    main()
