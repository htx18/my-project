import sys, os, glob, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

print('===== FILE SIZES (md/txt/pptx/m) =====')
for pat in ('*.md', '*.txt', '*.pptx', '*.m'):
    for f in glob.glob(pat):
        print(f'{os.path.getsize(f):>12,}  {f}')

print()
print('===== PY FILES BY MTIME =====')
for f in sorted(glob.glob('*.py'), key=os.path.getmtime):
    t = datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime('%Y-%m-%d %H:%M')
    print(f'{t}  {os.path.getsize(f):>10,}  {f}')

print()
print('===== MISC COUNTS =====')
for pat in ('*.csv', '*.mph', '*.png'):
    print(pat, len(glob.glob(pat)))

# dump pptx text
try:
    from pptx import Presentation
    target = [f for f in glob.glob('*.pptx') if f.endswith('2.pptx')]
    print()
    print('PPTX target:', target)
    if target:
        prs = Presentation(target[0])
        out = [f'# Text dump of {target[0]} ({len(prs.slides)} slides)', '']
        def walk(shapes, out):
            for sh in shapes:
                try:
                    if sh.shape_type == 6:
                        walk(sh.shapes, out)
                        continue
                except Exception:
                    pass
                try:
                    if sh.has_text_frame:
                        t = sh.text_frame.text.strip()
                        if t:
                            out.append(t)
                except Exception:
                    pass
                try:
                    if sh.has_table:
                        for row in sh.table.rows:
                            out.append(' | '.join(c.text.strip() for c in row.cells))
                except Exception:
                    pass
        for i, slide in enumerate(prs.slides, 1):
            out.append(f'===== Slide {i} =====')
            walk(slide.shapes, out)
            try:
                if slide.has_notes_slide:
                    nt = slide.notes_slide.notes_text_frame.text.strip()
                    if nt:
                        out.append('[NOTES] ' + nt)
            except Exception:
                pass
            out.append('')
        with open('_pptx_dump.txt', 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(out))
        print('dumped to _pptx_dump.txt, total chars:', sum(len(x) for x in out))
except Exception as e:
    print('pptx dump failed:', repr(e))
