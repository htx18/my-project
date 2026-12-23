import zipfile
import xml.etree.ElementTree as ET
import glob
import os
import re

def extract_text_from_pptx(pptx_path):
    ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
    text_runs = []
    try:
        with zipfile.ZipFile(pptx_path) as z:
            # find all slide xml files
            slide_paths = [name for name in z.namelist() if name.startswith('ppt/slides/slide') and name.endswith('.xml')]
            
            # extract slide numbers to sort them
            def get_slide_number(path):
                match = re.search(r'slide(\d+)\.xml', path)
                return int(match.group(1)) if match else 0
                
            slide_paths = sorted(slide_paths, key=get_slide_number)
            
            for path in slide_paths:
                xml_content = z.read(path)
                root = ET.fromstring(xml_content)
                slide_text = []
                for node in root.findall('.//a:t', ns):
                    if node.text:
                        slide_text.append(node.text)
                if slide_text:
                    text_runs.append(f"--- Slide {get_slide_number(path)} ---")
                    text_runs.append('\n'.join(slide_text))
                    
    except Exception as e:
        return f"Error reading pptx: {e}"
        
    return '\n'.join(text_runs)

if __name__ == "__main__":
    pptx_file = r"d:\资料-重整\学习资料\重整再生器\重整再生器.pptx"
    text = extract_text_from_pptx(pptx_file)
    with open("extracted_ppt.txt", "w", encoding="utf-8") as f:
        f.write(text)
