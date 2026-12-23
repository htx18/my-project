import pptx

prs = pptx.Presentation(r'd:\资料-重整\学习资料\重整再生器\重整再生器_总结2.pptx')
print(f'Total slides: {len(prs.slides)}')

for i in range(len(prs.slides)):
    slide = prs.slides[i]
    slide_num = i + 1
    texts = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            for p in shape.text_frame.paragraphs:
                t = p.text.strip()
                if t:
                    texts.append(t)
    if slide_num >= 19 and slide_num <= 25:
        print(f"\n==================== Slide {slide_num} ====================")
        for t in texts:
            print(t)
