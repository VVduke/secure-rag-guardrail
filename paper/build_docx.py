"""按《电信科学》稿件格式要求生成投稿稿：沿用原论文 docx 的样式，替换前置部分、正文、参考文献并追加作者简介；原稿不改动。
文本标记：‹x› 为斜体变量，_{x} 为下标（正体）；τ、κ 自动斜体；{key} 为引用，按全文首次出现顺序编号为 [n]。
("eq", 表达式) 生成 Word 公式（OMML），单字母变量斜体、多字母函数名与下标正体，右侧全角括号编号。
用法：python paper/build_docx.py <解包目录>"""
import os
import re
import shutil
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ch45 import CH4, CH5  # noqa: E402
import front_back as F  # noqa: E402

FIGS = os.path.join(HERE, "figs")
IMAGES = []   # (rId, 文件名)
ORDER = []    # 引用的首次出现顺序
_bm = [9000]
_eqno = [0]


# ---------------------------------------------------------------- 文本与行内格式
def cite(text):
    def num(m):
        key = m.group(1)
        if key not in F.REFS:
            raise KeyError(f"未定义的引用：{key}")
        if key not in ORDER:
            ORDER.append(key)
        return f"[{ORDER.index(key) + 1}]"
    return re.sub(r"\]\[", ",", re.sub(r"(?<!_)\{([a-z]\w*)\}", num, text))


def run(text, bold=False, size=None, italic=False, vert=None):
    size = size or 21   # 未指定字号时显式写五号，避免依赖文档默认值
    rpr = ('<w:b w:val="1"/><w:bCs w:val="1"/>' if bold else "") + ('<w:i w:val="1"/><w:iCs w:val="1"/>' if italic else "")
    rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else ""
    rpr += f'<w:vertAlign w:val="{vert}"/>' if vert else ""
    return f'<w:r><w:rPr>{rpr}<w:rtl w:val="0"/></w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


TOKEN = re.compile(r"‹([^›]+)›|_\{((?:[^{}]|‹[^›]*›)+)\}|([τκ])")


def runs(text, bold=False, size=None):
    """把带标记的文本切成若干 w:r：‹x› 斜体、_{x} 下标、τ/κ 斜体；下标内允许 ‹x›"""
    out, pos = [], 0
    for m in TOKEN.finditer(text):
        if m.start() > pos:
            out.append(run(text[pos:m.start()], bold, size))
        ital, sub, greek = m.groups()
        if ital or greek:
            out.append(run(ital or greek, bold, size, italic=True))
        else:
            for part in re.split(r"(‹[^›]+›)", sub):
                if part:
                    out.append(run(part.strip("‹›"), bold, size, italic=part.startswith("‹"), vert="subscript"))
        pos = m.end()
    if pos < len(text):
        out.append(run(text[pos:], bold, size))
    return "".join(out)


BODY = '<w:ind w:firstLine="420"/><w:jc w:val="both"/>'   # 模板：正文两端对齐、首行缩进 2 字符


def fig_refs(text):
    """模板写法：图1、表1（编号前不空格）"""
    return re.sub(r"([图表]) (\d)", r"\1\2", text)


def para(text, ppr=BODY, bold=False, size=None):
    return f"<w:p><w:pPr>{ppr}<w:rPr/></w:pPr>{runs(fig_refs(cite(text)), bold, size)}</w:p>"


def caption(text):
    """图题、表题：“图1　题名”，编号后接全角空格，五号居中"""
    text = re.sub(r"^([图表]) ?(\d+)\s+", r"\1\2　", text)
    return para(text, '<w:keepNext/><w:spacing w:before="60" w:after="120"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/>', size=21)


def labeled(label, text, sep="：", size=None):
    return (f'<w:p><w:pPr><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="both"/><w:rPr/></w:pPr>'
            f'{run(label, True, size)}{run(sep, True, size)}{runs(text, size=size)}</w:p>')


def centered(text, bold=False, size=None, style=None):
    ps = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f'<w:p><w:pPr>{ps}<w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/><w:rPr/></w:pPr>{runs(text, bold, size)}</w:p>'


def heading(level, text):
    _bm[0] += 1
    bm = f'<w:bookmarkStart w:colFirst="0" w:colLast="0" w:name="_rw_{_bm[0]}" w:id="{_bm[0]}"/><w:bookmarkEnd w:id="{_bm[0]}"/>'
    text = re.sub(r"^([\d.]+) +", r"\1  ", text)
    return (f'<w:p><w:pPr><w:pStyle w:val="Heading{level}"/><w:rPr/></w:pPr>{bm}'
            f'{runs(text, bold=True, size=28 if level == 1 else 21)}</w:p>')


# ---------------------------------------------------------------- 公式（OMML）
def m_run(text, upright=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if upright else ""
    return (f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>'
            f'<m:t xml:space="preserve">{escape(text)}</m:t></m:r>')


def omml(expr):
    out = []
    for m in re.finditer(r"([A-Za-z])_([A-Za-z]+)|([A-Za-z]{2,})|([A-Za-z])|(\s+)|(.)", expr):
        base, sub, word, var, _space, sym = m.groups()
        if base:
            out.append(f"<m:sSub><m:e>{m_run(base)}</m:e><m:sub>{m_run(sub, upright=True)}</m:sub></m:sSub>")
        elif word:
            out.append(m_run(word, upright=True))
        elif var:
            out.append(m_run(var))
        elif sym:
            out.append(m_run({"，": ",   "}.get(sym, sym), upright=True))
    return "<m:oMath>" + "".join(out) + "</m:oMath>"


def equation(expr):
    _eqno[0] += 1
    tabs = '<w:tabs><w:tab w:val="center" w:pos="4680"/><w:tab w:val="right" w:pos="9360"/></w:tabs>'
    return (f'<w:p><w:pPr>{tabs}<w:spacing w:before="60" w:after="60"/><w:ind w:left="0" w:firstLine="0"/><w:rPr/></w:pPr>'
            f'<w:r><w:tab/></w:r>{omml(expr)}<w:r><w:tab/></w:r>{run(f"（{_eqno[0]}）")}</w:p>')


# ---------------------------------------------------------------- 三线表（无竖线，表头下一条细线）
def cell(text, width, header=False):
    borders = '<w:tcBorders><w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/></w:tcBorders>' if header else ""
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{borders}</w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="20" w:after="20"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="center"/><w:rPr/></w:pPr>'
            f'{runs(text, bold=header, size=18)}</w:p></w:tc>')


def table(head, rows, total=9000):
    first = 2600 if len(head) <= 6 else 1700
    rest = (total - first) // (len(head) - 1)
    widths = [first] + [rest] * (len(head) - 1)
    widths[-1] += total - sum(widths)
    thick = '<w:{0} w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
    none = '<w:{0} w:val="nil"/>'
    borders = (thick.format("top") + none.format("left") + thick.format("bottom") + none.format("right")
               + none.format("insideH") + none.format("insideV"))
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    trs = "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(cell(h, w, True) for h, w in zip(head, widths)) + "</w:tr>"
    for r in rows:
        trs += "<w:tr>" + "".join(cell(c, w) for c, w in zip(r, widths)) + "</w:tr>"
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>{borders}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>'
            f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{trs}</w:tbl>')


# ---------------------------------------------------------------- 图
def image(name, width_cm, cap_text):
    from PIL import Image
    w, h = Image.open(os.path.join(FIGS, f"{name}.png")).size
    cx = int(width_cm * 360000)
    cy = int(cx * h / w)
    n = len(IMAGES) + 1
    rid = f"rIdFig{n}"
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
    return pic + caption(cap_text)


def add_media(unpacked):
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


# ---------------------------------------------------------------- 组装
LI = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr><w:ind w:left="720" w:hanging="360"/>'
BLANK = '<w:p><w:pPr><w:rPr/></w:pPr></w:p>'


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
        elif kind == "eq":
            out.append(equation(it[1]))
        elif kind == "img":
            out.append(image(it[1], it[2], it[3]))
        elif kind == "cap":
            out.append(caption(it[1]))
        elif kind == "table":
            out.append(table(it[1], it[2]))
        elif kind == "note":
            out.append(para(it[1], '<w:spacing w:before="60" w:after="120"/><w:ind w:left="0" w:firstLine="0"/>', size=18))
    return "".join(out)


def front_matter():
    left = '<w:ind w:left="0" w:firstLine="0"/>'
    return "".join([
        centered(F.TITLE_CN, bold=True, size=28, style="Title"),
        centered(F.AUTHORS_CN, size=21),
        centered(F.AFFIL_CN, size=21),
        labeled("摘  要", F.ABSTRACT_CN, size=21),
        labeled("关键词", F.KEYWORDS_CN, size=21),
        f'<w:p><w:pPr>{left}<w:rPr/></w:pPr>{run(F.CLC, True, 21)}</w:p>',
        BLANK,
        centered(F.TITLE_EN, bold=True, size=28),
        centered(F.AUTHORS_EN, size=21),
        centered(F.AFFIL_EN, size=21),
        labeled("Abstract", F.ABSTRACT_EN, sep=": ", size=21),
        labeled("Key words", F.KEYWORDS_EN, sep=":  ", size=21),
        BLANK,
    ])


def back_matter():
    left = '<w:spacing w:before="0" w:after="40"/><w:ind w:left="0" w:firstLine="0"/><w:jc w:val="both"/>'
    out = [heading(1, "参考文献")]
    for i, key in enumerate(ORDER, 1):
        out.append(para(f"[{i}] {F.REFS[key]}", '<w:spacing w:before="0" w:after="40"/><w:ind w:left="420" w:hanging="420"/><w:jc w:val="both"/>', size=21))
    out.append(f'<w:p><w:pPr><w:spacing w:before="240" w:after="60"/><w:ind w:left="0" w:firstLine="0"/><w:rPr/></w:pPr>{run("[作者简介]", True, 21)}</w:p>')
    out += [para(b, left, size=21) for b in F.AUTHOR_BIOS]
    out.append(para("（附所有作者免冠照片：1 寸证件照电子件，300 像素以上。）", left, size=21))
    out.append(BLANK)
    out += [para(n, left, size=18) for n in F.END_NOTES]
    return "".join(out)


def patch_styles(unpacked):
    """把原稿继承的字体、颜色与行距改为模板要求：宋体 + Times New Roman，黑色，五号正文，单倍行距"""
    path = f"{unpacked}/word/styles.xml"
    x = open(path, encoding="utf-8").read()
    fonts = '<w:rFonts w:ascii="Times New Roman" w:cs="Times New Roman" w:eastAsia="宋体" w:hAnsi="Times New Roman"/>'
    x = re.sub(r'<w:rFonts [^>]*/>', fonts, x)
    x = re.sub(r'<w:color w:val="[0-9a-fA-F]{6}"/>', '<w:color w:val="000000"/>', x)
    x = x.replace('<w:spacing w:line="335.99999999999994" w:lineRule="auto"/>', '<w:spacing w:line="240" w:lineRule="auto"/>')
    spacing = {"Title": (240, 120, 28), "Heading1": (240, 120, 28), "Heading2": (120, 60, 21), "Heading3": (60, 60, 21)}
    for sid, (before, after, sz) in spacing.items():
        m = re.search(r'<w:style [^>]*w:styleId="' + sid + r'".*?</w:style>', x, re.S)
        st = re.sub(r'<w:spacing [^>]*/>', f'<w:spacing w:before="{before}" w:after="{after}" w:line="240" w:lineRule="auto"/>', m.group(0))
        st = re.sub(r'<w:sz w:val="\d+"/><w:szCs w:val="\d+"/>', f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>', st)
        x = x.replace(m.group(0), st)
    open(path, "w", encoding="utf-8").write(x)


def a4(x):
    """A4 纸，上下 2.54 cm、左右 3.17 cm（模板页边距）"""
    return re.sub(r'<w:pgSz [^>]*/><w:pgMar [^>]*/>',
                  '<w:pgSz w:w="11906" w:h="16838" w:orient="portrait"/><w:pgMar w:top="1440" w:right="1800" w:bottom="1440" w:left="1800" w:header="851" w:footer="992" w:gutter="0"/>', x)


def main(unpacked):
    path = f"{unpacked}/word/document.xml"
    x = open(path, encoding="utf-8").read()
    paras = list(re.finditer(r"<w:p[ >].*?</w:p>", x, re.S))
    text = lambda m: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m.group(0)))
    first = paras[0]                       # 原稿标题段：前置部分整体替换
    ch1 = next(m for m in paras if text(m).startswith("1. 引言"))
    body_end = x.index("<w:sectPr", ch1.start())
    body = render(F.CH123) + render(CH4 + CH5) + render(F.CH6)   # 正文先渲染，保证引用按首次出现编号
    new = x[:first.start()] + front_matter() + body + back_matter() + a4(x[body_end:])
    open(path, "w", encoding="utf-8").write(new)
    add_media(unpacked)
    patch_styles(unpacked)
    unverified = [i + 1 for i, k in enumerate(ORDER) if k not in F.VERIFIED]
    print(f"已写入；公式 {_eqno[0]} 个，图 {len(IMAGES)} 张，参考文献 {len(ORDER)} 条，未在线核对的编号：{unverified}；"
          f"未被引用的条目：{sorted(set(F.REFS) - set(ORDER))}")


if __name__ == "__main__":
    main(sys.argv[1])
