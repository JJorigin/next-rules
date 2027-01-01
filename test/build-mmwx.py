"""Build the public V3 renderer, with no access to a running panel."""
from pathlib import Path
import hashlib
import io
import shutil
import subprocess
import tarfile
import tempfile
from urllib.request import urlopen

root = Path(__file__).resolve().parent.parent
cache = root / ".cache"
cache.mkdir(exist_ok=True)
commit = "2b1f9bd6e1944cb0c64b10b14046172a75ca45a5"
url = "https://codeload.github.com/mmwx-group/mmwX-plugins/tar.gz/" + commit
archive = cache / ("mmw-"+commit+".tar.gz")
data = archive.read_bytes() if archive.exists() else urlopen(url, timeout=60).read()
if hashlib.sha256(data).hexdigest() != "13fe19913f478e1fc23c49805f08816b3570de29e13cd6097452ff3ab650e365":
    raise ValueError("Check the pinned V3 archive before building it")
if not archive.exists():archive.write_bytes(data)
with tempfile.TemporaryDirectory(dir=cache) as directory:
    work = Path(directory)
    with tarfile.open(fileobj=io.BytesIO(data)) as bundle:
        for item in bundle:
            parts = item.name.split("/")
            if not item.isfile() or parts[1:2] != ["proxyparser"]:
                continue
            dest = work.joinpath(*parts[2:]).resolve()
            if not dest.is_relative_to(work):
                raise ValueError("Invalid archive member")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(bundle.extractfile(item).read())
    shutil.copyfile(root / "test/mmwx-render.go", work / "render.go")
    subprocess.run(["go", "build", "-mod=readonly", "-o", str(cache / "mmwx-render.exe"), "render.go"],
                   cwd=work, check=True)
