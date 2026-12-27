"""Run from the repo root with Python 3.12. Commit the generated release.json together with src, then publish a matching GitHub Release."""
import sys,json
from pathlib import Path
sys.path.insert(0,'src')
from updates import FILES,REPO,sha,number
v=sys.argv[1]
number(v)
files={}
for n in sorted(FILES):
    b=Path('src',n).read_bytes()
    if n.endswith('.py'):compile(b,n,'exec')
    files[n]=dict(bytes=len(b),sha256=sha(b))
Path('src/release.json').write_bytes(json.dumps(dict(format=1,version=v,repo=REPO,files=files),indent=2).encode())
