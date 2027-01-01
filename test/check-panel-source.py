"""Check the vendored merge implementation against the official pinned source."""
import hashlib
import sys
import json
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parent.parent
url = "https://raw.githubusercontent.com/MHSanaei/3x-ui/v3.13.5/internal/sub/clash_service.go"
digest="e5a65b69eefa3d4d44a6b9ee80a5070371ab0bbbc5a31fa9705339beeb4b59a4"
snapshot=root/".cache"/("panel-"+digest+".go")
if snapshot.exists() and "--live" not in sys.argv:
    data=snapshot.read_bytes()
else:
    with urlopen(Request(url, headers={"User-Agent": "Next-Rules-regression"}), timeout=30) as response:
        data=response.read(2*1024*1024)
if hashlib.sha256(data).hexdigest()!=digest:
    raise ValueError("changed official source")
if not snapshot.exists():
    snapshot.parent.mkdir(exist_ok=True)
    snapshot.write_bytes(data)
source=data.decode("utf-8")
fixture = (root / "test/panel-merge.go").read_text(encoding="utf-8")
marker = "type remoteClashKeyClass int"
tail = fixture[fixture.index(marker):].strip()
if tail not in source:
    raise ValueError("Panel merge fixture no longer matches the pinned official implementation")
print(json.dumps({"upstream": url, "fixture_sha256": hashlib.sha256(tail.encode()).hexdigest(), "verified": True}))
