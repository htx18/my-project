import os

input_file = r'd:\资料-重整\学习资料\重整再生器\user_queries_summary.txt'
output_file = r'd:\资料-重整\学习资料\重整再生器\Meeting_Minutes_Extracted.md'

try:
    with open(input_file, 'r', encoding='utf-8') as f:
        content = f.read()
except UnicodeDecodeError:
    with open(input_file, 'r', encoding='gbk', errors='ignore') as f:
        content = f.read()

turns = content.split('====== Turn')
extracted_turns = []

# Keywords that indicate meeting minutes or discussions
keywords = ['会议', '纪要', '吴老师', '吴永文', '黄工', '黄天孝', '元宝会议助手', '总结']

for turn in turns:
    if turn.strip() == '':
        continue
    turn_text = '====== Turn' + turn
    
    # Check if any keyword is in this turn
    if any(kw in turn_text for kw in keywords):
        extracted_turns.append(turn_text.strip())

with open(output_file, 'w', encoding='utf-8') as f:
    f.write("# 组会纪要与讨论记录提取\n\n")
    f.write("> 本文档自动提取自 user_queries_summary.txt 中包含会议、纪要、吴老师、黄天孝等关键字的所有历史对话条目，用于后续机理建模和标定参数的方法论重构。\n\n---\n\n")
    for et in extracted_turns:
        f.write(et + "\n\n---\n\n")

print(f"Extracted {len(extracted_turns)} turns containing meeting minutes.")
