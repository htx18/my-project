import re

with open(r'd:\资料-重整\学习资料\重整再生器\chat.md', 'r', encoding='utf-8') as f:
    text = f.read()

# find all Python blocks
blocks = re.findall(r'```python\n(.*?)\n```', text, re.DOTALL)
with open('extracted_python_blocks.txt', 'w', encoding='utf-8') as f:
    for idx, b in enumerate(blocks):
        f.write(f'# BLOCK {idx}\n')
        f.write(b)
        f.write('\n\n')
print(f'Done, extracted {len(blocks)} blocks')
