import os

def search_file(filepath, keywords):
    print(f"--- Searching in {filepath} ---")
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(filepath, 'r', encoding='gbk') as f:
            lines = f.readlines()
            
    found = False
    for i, line in enumerate(lines):
        for kw in keywords:
            if kw in line:
                print(f"Line {i+1}: {line.strip()[:200]}")
                found = True
                break
    if not found:
        print("No matches found.")

keywords = ['吴老师', '黄工', '纪要', '会议', '总结']
search_file(r'd:\资料-重整\学习资料\重整再生器\user_queries_summary.txt', keywords)
search_file(r'd:\资料-重整\学习资料\重整再生器\chat.md', keywords)
search_file(r'd:\资料-重整\学习资料\重整再生器\extracted_ppt.txt', keywords)
