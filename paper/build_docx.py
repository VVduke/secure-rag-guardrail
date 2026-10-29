"""把改写后的摘要、第 1–6 章与参考文献写入原论文的 document.xml，沿用原文样式；原稿不改动。
引用写作 {key}，按全文首次出现的顺序编号为 [n]，并据此生成参考文献列表。
用法：python paper/build_docx.py <解包目录>"""
import os
import re
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ch45 import CH4, CH5  # noqa: E402
from front_back import (ABSTRACT_CN, ABSTRACT_EN, CH6, CH123, KEYWORDS_CN, KEYWORDS_EN,  # noqa: E402
                        REFS, VERIFIED)

R = '<w:r><w:rPr>{rpr}<w:rtl w:val="0"/></w:rPr><w:t xml:space="preserve">{t}</w:t></w:r>'
FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figs")
IMAGES = []   # (rId, 文件名)
_id = [9000]
ORDER = []   # 引用的首次出现顺序


def cite(text):
    def num(m):
        key = m.group(1)
        if key not in REFS:
            raise KeyError(f"未定义的引用：{key}")
        if key not in ORDER:
            ORDER.append(key)
        return f"[{ORDER.index(key) + 1}]"
    text = re.sub(r"\{(\w+)\}", num, text)
    return re.sub(r"\]\[", ",", text)   # 相邻引用合并为 [1,2]


def run(text, bold=False, size=None):
    rpr = ('<w:b w:val="1"/><w:bCs w:val="1"/>' if bold else "") + (f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else "")
    return R.format(rpr=rpr, t=escape(text))


def para(text, ppr="", bold=False, size=None):
    return f"<w:p><w:pPr>{ppr}<w:rPr/></w:pPr>{run(cite(text), bold, size)}</w:p>"


def labeled(label, sep, text, label_size=None):
    return f"<w:p><w:pPr><w:rPr/></w:pPr>{run(label, True, label_size)}{run(sep, bool(label_size))}{run(text)}</w:p>"


def heading(level, text):
    _id[0] += 1
    bm = f'<w:bookmarkStart w:colFirst="0" w:colLast="0" w:name="_rw_{_id[0]}" w:id="{_id[0]}"/><w:bookmarkEnd w:id="{_id[0]}"/>'
    r = run(text, bold=level < 3, size=24 if level == 1 else None)
    return f'<w:p><w:pPr><w:pStyle w:val="Heading{level}"/><w:rPr/></w:pPr>{bm}{r}</w:p>'


def cell(text, width, header=False):
    shade = '<w:shd w:val="clear" w:color="auto" w:fill="DDEBF7"/>' if header else ""
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shade}</w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/><w:rPr/></w:pPr>'
            f'{run(text, bold=header, size=18)}</w:p></w:tc>')


def table(head, rows, total=9000):
    first = 2600 if len(head) <= 6 else 1700
    rest = (total - first) // (len(head) - 1)
    widths = [first] + [rest] * (len(head) - 1)
    widths[-1] += total - sum(widths)
    b = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
    borders = "".join(b.format(x) for x in ("top", "left", "bottom", "right", "insideH", "insideV"))
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    trs = "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(cell(h, w, True) for h, w in zip(head, widths)) + "</w:tr>"
    for r in rows:
        trs += "<w:tr>" + "".join(cell(c, w) for c, w in zip(r, widths)) + "</w:tr>"
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{borders}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
            f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{trs}</w:tbl>')


def image(name, width_cm, caption):
    from PIL import Image
    w, h = Image.open(os.path.join(FIGS, f"{name}.png")).size
    cx = int(width_cm * 360000)
    cy = int(cx * h / w)
    rid, n = f"rIdFig{len(IMAGES) + 1}", len(IMAGES) + 1
    IMAGES.append((rid, f"{name}.png"))
    drawing = (f'<w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
               f'<wp:docPr id="{900 + n}" name="{name}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
               f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
               f'<pic:nvPicPr><pic:cNvPr id="{900 + n}" name="{name}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
               f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
               f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing>')
    pic = (f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="120" w:after="0"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/><w:rPr/></w:pPr>'
           f'<w:r>{drawing}</w:r></w:p>')
    cap = para(caption, '<w:spacing w:before="60" w:after="160"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/>', size=18)
    return pic + cap


def add_media(unpacked):
    import shutil
    os.makedirs(f"{unpacked}/word/media", exist_ok=True)
    rels_path = f"{unpacked}/word/_rels/document.xml.rels"
    rels = open(rels_path, encoding="utf-8").read()
    for rid, fn in IMAGES:
        shutil.copy(os.path.join(FIGS, fn), f"{unpacked}/word/media/{fn}")
        if f'Id="{rid}"' not in rels:
            rels = rels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{fn}"/></Relationships>')
    open(rels_path, "w", encoding="utf-8").write(rels)
    ct_path = f"{unpacked}/[Content_Types].xml"
    ct = open(ct_path, encoding="utf-8").read()
    if 'Extension="png"' not in ct:
        ct = ct.replace("<Default ", '<Default ContentType="image/png" Extension="png"/><Default ', 1)
    open(ct_path, "w", encoding="utf-8").write(ct)


LI = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:ind w:left="720" w:hanging="360"/>'


def render(items):
    out = []
    for it in items:
        kind = it[0]
        if kind in ("h1", "h2", "h3"):
            out.append(heading(int(kind[1]), it[1]))
        elif kind == "p":
            out.append(para(it[1]))
        elif kind == "li":
            out.append(para(it[1], LI))
        elif kind == "fig":
            out.append(para(it[1], '<w:jc w:val="center"/>'))
        elif kind == "img":
            out.append(image(it[1], it[2], it[3]))
        elif kind == "cap":
            out.append(para(it[1], '<w:keepNext/><w:spacing w:before="120" w:after="60"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/>', bold=True, size=20))
        elif kind == "table":
            out.append(table(it[1], it[2]))
        elif kind == "note":
            out.append(para(it[1], '<w:spacing w:before="60" w:after="120"/><w:ind w:left="0" w:firstLine="0"/>', size=18))
    return "".join(out)


def references():
    out = [heading(1, "参考文献")]
    for i, key in enumerate(ORDER, 1):
        out.append(para(f"[{i}] {REFS[key]}", '<w:spacing w:before="0" w:after="60"/><w:ind w:left="420" w:hanging="420"/>', size=20))
    return "".join(out)


def main(unpacked):
    path = f"{unpacked}/word/document.xml"
    x = open(path, encoding="utf-8").read()
    paras = list(re.finditer(r"<w:p[ >].*?</w:p>", x, re.S))
    text = lambda m: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(0)))
    find = lambda prefix: next(m for m in paras if text(m).startswith(prefix))
    abs_cn, kw_cn, abs_en, kw_en = find("摘要"), find("关键词"), find("Abstract"), find("Keywords")
    ch1, ch4, ch6 = find("1. 引言"), find("4. 抗注入"), find("6. 结论")
    body_end = x.index("<w:sectPr", ch6.start())

    # 正文按章节顺序渲染，保证引用编号按首次出现排序（摘要不含引用）
    main_body = render(CH123) + render(CH4 + CH5) + render(CH6) + references()
    pieces = [
        (abs_cn.start(), abs_cn.end(), labeled("摘要", "：", ABSTRACT_CN)),
        (kw_cn.start(), kw_cn.end(), labeled("关键词", "：", KEYWORDS_CN)),
        (abs_en.start(), abs_en.end(), labeled("Abstract", ": ", ABSTRACT_EN, label_size=28)),
        (kw_en.start(), kw_en.end(), labeled("Keywords", ": ", KEYWORDS_EN)),
        (ch1.start(), body_end, main_body),
    ]
    out, pos = [], 0
    for s, e, new in pieces:
        out += [x[pos:s], new]
        pos = e
    out.append(x[pos:])
    open(path, "w", encoding="utf-8").write("".join(out))
    add_media(unpacked)
    unverified = [i + 1 for i, k in enumerate(ORDER) if k not in VERIFIED]
    print(f"已写入；参考文献 {len(ORDER)} 条，未在线核对的编号：{unverified}；未被引用的条目：{sorted(set(REFS) - set(ORDER))}")


if __name__ == "__main__":
    main(sys.argv[1])
