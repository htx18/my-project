import re
import os

md_file = r"d:\资料-重整\学习资料\重整再生器\chat.md"
out_file = r"d:\资料-重整\学习资料\重整再生器\index_codes.txt"

try:
    with open(md_file, "r", encoding="utf-8") as f:
        content = f.read()

    blocks = re.finditer(r"```(python|matlab)?(.*?)```", content, re.DOTALL)
    
    with open(out_file, "w", encoding="utf-8") as out:
        count = 0
        for b in blocks:
            code = b.group(2).strip().split("\n")
            if len(code) < 5:
                continue
            count += 1
            out.write(f"\n--- Block {count} --- ({len(code)} lines)\n")
            for i in range(min(15, len(code))):
                out.write(code[i][:150] + "\n")
            
    print(f"Extracted {count} code blocks.")
except Exception as e:
    print(f"Error: {e}")
