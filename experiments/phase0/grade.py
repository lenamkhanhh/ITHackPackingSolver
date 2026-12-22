import json
from pathlib import Path
import sys
sys.path[:0]=[str(Path.cwd()/"checker"),str(Path.cwd()/"solver")]
from checker import check_files
from safety import margin_audit
inp,out=sys.argv[1:]
v=check_files(inp,out)
if v["valid"]:
    v.update(margin_audit(json.loads(Path(inp).read_bytes()),json.loads(Path(out).read_bytes())))
else:
    v["margin_ok"]=False
print(json.dumps(v,allow_nan=False))
