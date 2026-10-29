"""把第 4、5 章写入原论文的 document.xml：替换从“4. …”标题到“6. 结论…”标题之前的全部段落，沿用原文的样式。
用法：python build_docx.py <解包目录>"""
import re
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, __import__("os").path.dirname(__file__))
from ch45 import CH4, CH5  # noqa: E402

R = '<w:r><w:rPr>{rpr}<w:rtl w:val="0"/></w:rPr><w:t xml:space="preserve">{t}</w:t></w:r>'
_id = [9000]


def run(text, bold=False, size=None):
    rpr = ('<w:b w:val="1"/><w:bCs w:val="1"/>' if bold else "") + (f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else "")
    return R.format(rpr=rpr, t=escape(text))


def para(text, ppr="", bold=False, size=None):
    return f"<w:p><w:pPr>{ppr}<w:rPr/></w:pPr>{run(text, bold, size)}</w:p>"


def heading(level, text):
    _id[0] += 1
    style = f"Heading{level}"
    bm = f'<w:bookmarkStart w:colFirst="0" w:colLast="0" w:name="_ch45_{_id[0]}" w:id="{_id[0]}"/><w:bookmarkEnd w:id="{_id[0]}"/>'
    r = run(text, bold=level < 3, size=24 if level == 1 else None)
    return f'<w:p><w:pPr><w:pStyle w:val="{style}"/><w:rPr/></w:pPr>{bm}{r}</w:p>'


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


def render(items):
    out = []
    for it in items:
        kind = it[0]
        if kind in ("h1", "h2", "h3"):
            out.append(heading(int(kind[1]), it[1]))
        elif kind == "p":
            out.append(para(it[1]))
        elif kind == "li":
            out.append(para(it[1], '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:ind w:left="720" w:hanging="360"/>'))
        elif kind == "fig":
            out.append(para(it[1], '<w:jc w:val="center"/>'))
        elif kind == "cap":
            out.append(para(it[1], '<w:keepNext/><w:spacing w:before="120" w:after="60"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/>', bold=True, size=20))
        elif kind == "table":
            out.append(table(it[1], it[2]))
        elif kind == "note":
            out.append(para(it[1], '<w:spacing w:before="60" w:after="120"/><w:ind w:left="0" w:firstLine="0"/>', size=18))
    return "".join(out)


def main(unpacked):
    path = f"{unpacked}/word/document.xml"
    x = open(path, encoding="utf-8").read()
    paras = list(re.finditer(r"<w:p[ >].*?</w:p>", x, re.S))
    text = lambda m: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(0)))
    start = next(m for m in paras if text(m).startswith("4. 抗注入"))
    end = next(m for m in paras if text(m).startswith("6. 结论"))
    new = x[:start.start()] + render(CH4 + CH5) + x[end.start():]
    open(path, "w", encoding="utf-8").write(new)
    print(f"替换了 {sum(1 for m in paras if start.start() <= m.start() < end.start())} 个原段落")


if __name__ == "__main__":
    main(sys.argv[1])
