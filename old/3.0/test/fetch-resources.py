"""Pinned Windows test executables and databases. --live tests the current database separately."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT/".cache/resources"
DEST.mkdir(parents=True,exist_ok=True)
lock = json.loads((ROOT/"test/resources-lock.json").read_bytes())
live = "--live" in sys.argv
meta = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url):
    if not url.startswith(("https://github.com/",meta,"https://api.github.com/repos/MetaCubeX/meta-rules-dat/")):
        raise ValueError("unapproved resource URL")
    for attempt in range(3):
        try:
            headers = {"User-Agent":"Next-Rules-test/3"}
            request=Request(url,headers=headers)
            token=os.environ.get("NEXT_RULES_GITHUB_TOKEN")
            if token and url.startswith("https://api.github.com/repos/MetaCubeX/"):
                request.add_unredirected_header("Authorization","Bearer "+token)
            with urlopen(request,timeout=100) as response:
                if not response.url.startswith("https://") or response.status!=200:
                    raise ValueError("invalid response")
                data=response.read(128*1024**2)
                if not 0<len(data)<128*1024**2:
                    raise ValueError("invalid data size")
                return data
        except OSError:
            if attempt==2:
                raise
            time.sleep(2**attempt)


def verified(url, path, digest):
    if path.is_file() and sha(path.read_bytes())==digest:
        return
    data=fetch(url)
    if sha(data)!=digest:
        raise ValueError("unexpected digest: "+str(path.name))
    path.write_bytes(data)


def core(pair):
    key, item=pair
    binary=DEST/item["file"]
    archive=DEST/item["url"].split("/")[-1]
    if binary.is_file() and sha(binary.read_bytes())==item["sha256"] and key!="flclash":
        return
    verified(item["url"],archive,item["archive_sha256"])
    if key=="verge260":
        seven=shutil.which("7z") or r"C:\Program Files\7-Zip\7z.exe"
        subprocess.run([seven,"e","-o"+str(DEST),str(archive),"-y","-r",binary.name],check=True,stdout=subprocess.DEVNULL)
    else:
        with zipfile.ZipFile(archive) as z:
            suffix = ".exe" if key[0].isdigit() else "FlClashCore.exe"
            names=[n for n in z.namelist() if n.split("/")[-1].endswith(suffix)]
            if len(names)!=1:
                raise ValueError("unexpected archive layout")
            binary.write_bytes(z.read(names[0]))
    if sha(binary.read_bytes())!=item["sha256"]:
        raise ValueError("unexpected Windows core digest")


def database(pair):
    name,item=pair
    dest=DEST/name
    if name!="netflix-fixture.json":
        verified(item["url"],dest,item["sha256"])
        return
    if dest.exists() and sha(dest.read_bytes())==item["sha256"]:
        return
    body=(ROOT/"test/fixtures/netflix-fixture.json").read_bytes()
    if sha(body)!=item["sha256"]:
        raise ValueError("unexpected address fixture")
    dest.write_bytes(body)


verified("https://github.com/boa-dev/boa/releases/download/v0.22/boa-x86_64-pc-windows-msvc.exe",
         ROOT/".cache/boa.exe", "aa2ad32bc334827a7d956a52b261e185323863ac7f4093c62af27378a7b79c79")
if live:
    release=json.loads(fetch("https://api.github.com/repos/MetaCubeX/meta-rules-dat/releases/tags/latest"))
    assets={a["name"]:a for a in release["assets"]}
    for name,entry in lock["files"].items():
        if name=="netflix-fixture.json":
            continue
        a=assets[entry["url"].split("/")[-1]]
        entry.update(url=a["browser_download_url"],sha256=a["digest"].removeprefix("sha256:"))
with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(core,lock["cores"].items()))
    list(pool.map(database,lock["files"].items()))
(DEST/"manifest.json").write_bytes((json.dumps(lock,indent=2)+"\n").encode())
print(json.dumps({"live":live,"cores":list(lock["cores"]),"databases":list(lock["files"])}))
