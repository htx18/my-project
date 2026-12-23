import zipfile
import xml.etree.ElementTree as ET
import glob
import os
import re
import datetime
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

print('===== PPTX FILES BY MTIME =====')
for f in sorted(glob.glob('*.pptx'), key=os.path.getmtime):
    t = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d %H:%M')
    print(f'{t}  {os.path.getsize(f):>12,}  {f}')

ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}

def slide_num(path):
    m = re.search(r'(\d+)\.xml$', path)
    return int(m.group(1)) if m else 0

target = [f for f in glob.glob('*.pptx') if f.endswith('2.pptx')][0]
out = [f'# Text dump of {target}', '']
with zipfile.ZipFile(target) as z:
    slides = sorted([n for n in z.namelist() if re.match(r'ppt/slides/slide\d+\.xml$', n)], key=slide_num)
    notes = {slide_num(n): n for n in z.namelist() if re.match(r'ppt/notesSlides/notesSlide\d+\.xml$', n)}
    for path in slides:
        num = slide_num(path)
        root = ET.fromstring(z.read(path))
        texts = [node.text for node in root.findall('.//a:t', ns) if node.text]
        out.append(f'===== Slide {num} =====')
        if texts:
            out.append('\n'.join(texts))
        if num in notes:
            nroot = ET.fromstring(z.read(notes[num]))
            ntexts = [node.text for node in nroot.findall('.//a:t', ns) if node.text]
            ntexts = [t for t in ntexts if not t.isdigit()]
            if ntexts:
                out.append('[NOTES] ' + ' '.join(ntexts))
        out.append('')

with open('_pptx_dump.txt', 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(out))
print(f'dumped {len(slides)} slides to _pptx_dump.txt, chars:', sum(len(x) for x in out))
