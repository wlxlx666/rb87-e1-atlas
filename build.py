"""Rebuild the static website with Python 3 and no external dependencies."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT/'src/data.json').read_text(encoding='utf-8'))
assert len(data['levels']) == 88 and len(data['transitions']) == 681
html = (ROOT/'src/atlas_template.html').read_text(encoding='utf-8')
html = html.replace('/* ATLAS_DATA */', 'const DATA = '+json.dumps(data,ensure_ascii=False,allow_nan=False).replace('</','<\\/')+';')
html = html.replace('/* ATLAS_SCRIPT */', (ROOT/'src/atlas.js').read_text(encoding='utf-8'))
(ROOT/'index.html').write_text(html,encoding='utf-8')
shutil.copytree(ROOT/'src/assets', ROOT/'assets', dirs_exist_ok=True)
print('Built index.html: 88 levels, 681 transitions')
