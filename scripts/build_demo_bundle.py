"""Build a source demo ZIP, never a standalone installer or a secret backup."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
DIRECTORIES={'assets','components','core','docs','screens','scripts','server','tests'}
ROOT_FILES={'main.py','requirements.txt','README.md','.env.example','DESIGN.md'}
SUFFIXES={'.py','.txt','.md','.png','.jpg','.jpeg','.webp','.svg','.ico','.ttf','.otf','.sql','.json','.example'}
EXCLUDED={'.git','.venv','venv','__pycache__','node_modules','data','server-data','reports','dist','build','.codex','.agents'}


def build_bundle(root=ROOT, output=None):
    root=Path(root).resolve()
    output=Path(output) if output else root/'dist/Doumar-demo-source.zip'
    output.parent.mkdir(parents=True,exist_ok=True)
    manifest={}
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob('*')):
            if not path.is_file() or path.is_symlink(): continue
            rel=path.relative_to(root)
            if any(part in EXCLUDED for part in rel.parts): continue
            if rel.parts[0] not in DIRECTORIES and str(rel) not in ROOT_FILES: continue
            if path.name.startswith('.env') and path.name!='.env.example': continue
            if path.suffix.lower() not in SUFFIXES and path.name not in ROOT_FILES: continue
            data=path.read_bytes()
            name=rel.as_posix()
            archive.writestr('Doumar/'+name,data)
            manifest[name]=hashlib.sha256(data).hexdigest()
        archive.writestr('Doumar/DEMO_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None: raise ValueError('ZIP integrity check failed')
    return output


if __name__=='__main__':
    path=build_bundle()
    print('Source demo bundle: '+str(path))
    print('SHA256: '+hashlib.sha256(path.read_bytes()).hexdigest())
