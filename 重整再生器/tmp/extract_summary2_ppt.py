import zipfile
import xml.etree.ElementTree as ET
import re

def extract_slides_text(pptx_path, out_txt):
    ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
    with zipfile.ZipFile(pptx_path) as z:
        slide_paths = [name for name in z.namelist() if name.startswith('ppt/slides/slide') and name.endswith('.xml')]
        
        def get_slide_number(path):
            match = re.search(r'slide(\d+)\.xml', path)
            return int(match.group(1)) if match else 0
            
        slide_paths = sorted(slide_paths, key=get_slide_number)
        
        with open(out_txt, 'w', encoding='utf-8') as out_f:
            for path in slide_paths:
                s_num = get_slide_number(path)
                if 18 <= s_num <= 25:
                    xml_content = z.read(path)
                    root = ET.fromstring(xml_content)
                    slide_text = []
                    for node in root.findall('.//a:t', ns):
                        if node.text and node.text.strip():
                            slide_text.append(node.text.strip())
                    out_f.write(f"\n==================== Slide {s_num} ====================\n")
                    out_f.write('\n'.join(slide_text) + '\n')

if __name__ == "__main__":
    pptx_file = r"d:\资料-重整\学习资料\重整再生器\重整再生器_总结2.pptx"
    out_file = r"C:\tmp\ppt_slides_19_25.txt"
    extract_slides_text(pptx_file, out_file)
    print("Extracted successfully to", out_file)
