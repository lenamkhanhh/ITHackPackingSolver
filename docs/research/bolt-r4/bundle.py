"""Build the private algorithm handoff in the parent folder."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED
import re, fitz
from urllib.parse import urlsplit, unquote

base = Path(__file__).resolve().parent
files = sorted(p for p in base.iterdir() if p.is_file() and p.suffix in {'.md','.py','.csv','.json'})
pdf = base/'output/pdf/BOLT_THUAT_TOAN.pdf'
files += [base/'figures/geometry.png', base/'figures/efficiency.png', pdf]
with fitz.open(pdf) as doc:
    assert len(doc)==5
    for p in doc:
        assert len(p.get_text())>300
        for w in p.get_text('words'):
            assert p.rect.contains(fitz.Rect(*w[:4])), w
links=0
for p in files:
    if p.suffix!='.md':continue
    for u in re.findall(r'\]\(([^)]+)\)',p.read_text('utf8')):
        link=urlsplit(u)
        if link.scheme or not link.path:continue
        assert (p.parent/unquote(link.path)).resolve() in files, (p,u)
        links+=1
manifest=base/'MANIFEST.sha256'
manifest.write_text(''.join(sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(base).as_posix()+'\n' for p in files),encoding='ascii')
target=base.parent/'BOLT_ALGORITHM_TEAM.zip'
prefix='BOLT_ALGORITHM/'
with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=8) as z:
    for p in files+[manifest]:
        z.write(p,prefix+p.relative_to(base).as_posix())
with ZipFile(target) as z:
    assert z.testzip() is None
    for s in z.read(prefix+manifest.name).decode().splitlines():
        digest,path=s.split('  ',1)
        assert sha256(z.read(prefix+path)).hexdigest()==digest
    print('Verified',len(z.namelist()),'files,',links,'local links, 5 pages, CRC and SHA256 OK.',target.stat().st_size,'bytes')
