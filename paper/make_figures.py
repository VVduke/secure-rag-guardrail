"""论文中文投稿用图（图 1–4），数据全部从 runs/ 读取。输出 paper/figs/figN.png（600 dpi）与 .pdf（矢量源图）。
按《电信科学》稿件格式要求：黑白（灰度）图，用线型与标记区分系列；字体 7.5 磅华文中宋 + Times New Roman；
线条粗细取 0.2 mm、0.3 mm、0.5 mm；通栏宽不超过 170 mm、半栏不超过 80 mm；坐标轴标注“量/单位”。
用法：python paper/make_figures.py"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "paper", "figs")
os.makedirs(OUT, exist_ok=True)

# 华文中宋随 Microsoft Office 安装；找不到时退回系统宋体
ZHONGSONG = "/Applications/Microsoft Word.app/Contents/Resources/DFonts/STZHONGS.ttf"
CJK = "Songti SC"
if os.path.exists(ZHONGSONG):
    fm.fontManager.addfont(ZHONGSONG)
    CJK = fm.FontProperties(fname=ZHONGSONG).get_name()
FS = 7.5
MM = 72 / 25.4               # 1 mm 对应的磅数
LW_THIN, LW_MID, LW_BOLD = 0.2 * MM, 0.3 * MM, 0.5 * MM
plt.rcParams.update({
    "font.family": ["Times New Roman", CJK, "STIXGeneral"], "font.size": FS, "axes.titlesize": FS, "axes.labelsize": FS,
    "xtick.labelsize": FS, "ytick.labelsize": FS, "legend.fontsize": FS, "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#000000", "axes.linewidth": LW_THIN,
    "xtick.color": "#000000", "ytick.color": "#000000", "axes.labelcolor": "#000000",
    "xtick.major.width": LW_THIN, "ytick.major.width": LW_THIN,
    "mathtext.fontset": "stix", "grid.color": "#e0e0e0", "grid.linewidth": LW_THIN, "savefig.dpi": 600, "savefig.bbox": "tight",
})
# 灰度：黑、75% 灰、50% 灰、25% 灰
K, G75, G50, G25 = "#000000", "#404040", "#808080", "#bfbfbf"
INK, MUTED = K, G75
CM = 1 / 2.54


def load(run):
    return json.load(open(os.path.join(ROOT, "runs", run, "results.json"), encoding="utf-8"))


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"))
    plt.close(fig)
    print(f"已保存 {name}")


# ---------------------------------------------------------------- 图 1 架构
def fig1():
    fig = plt.figure(figsize=(16 * CM, 9 * CM))
    ax = fig.add_axes([0, 0, 1, 1])   # 坐标单位即毫米
    ax.set_xlim(0, 160)
    ax.set_ylim(0, 90)
    ax.axis("off")
    UNTRUSTED, DETERM, PLAIN = (G25, K, "-"), ("#ffffff", K, "-"), ("#ffffff", K, (0, (3, 2)))

    def box(x, y, w, h, text, style):
        fill, edge, ls = style
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.5", fc=fill, ec=edge, lw=LW_MID, ls=ls))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=FS, color=INK, linespacing=1.4)

    def arrow(p1, p2, dashed=False, rad=0.0):
        ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle="-|>", mutation_scale=6, lw=LW_THIN, color=K,
                                     linestyle=(0, (3, 2)) if dashed else "-", connectionstyle=f"arc3,rad={rad}",
                                     shrinkA=2, shrinkB=2))

    ax.text(1, 85, "入库阶段（离线）", fontsize=FS, fontweight="bold", color=INK)
    ax.text(91, 85, "查询阶段（在线）", fontsize=FS, fontweight="bold", color=INK)

    # 入库阶段：三行
    box(1, 64, 24, 13, "越权文档\n（可能含注入）", PLAIN)
    box(30, 64, 24, 13, "① 探针句级剥离\n（DeBERTa，𝜏 = 0.9）", UNTRUSTED)
    box(59, 64, 26, 13, "② 受限输出选择器\n（1.5B，结构化解码）", UNTRUSTED)
    box(1, 41, 24, 13, "企业主数据词典\n（人员、机构名录）", DETERM)
    box(30, 41, 24, 13, "③ 正则规则\n（金额、号码、账号）", DETERM)
    box(59, 41, 26, 13, "程序逐字核对\n片段∈原文，类型∈𝑇", DETERM)
    box(14, 17, 60, 13, "敏感片段集合（入库时计算并存储）\n$S(d)=S_{\\rm sel}\\cup S_{\\rm rule}\\cup S_{\\rm dir}$", DETERM)
    arrow((25, 70.5), (30, 70.5))
    arrow((54, 70.5), (59, 70.5))
    arrow((72, 64), (72, 54))
    arrow((72, 41), (60, 30))
    arrow((42, 41), (44, 30))
    arrow((13, 41), (28, 30))

    # 查询阶段：竖向流程
    box(91, 70, 31, 9, "用户查询 𝑞，权限 𝑢", PLAIN)
    box(127, 70, 32, 9, "检索 Top-k 文档", PLAIN)
    box(91, 52, 68, 12, "④ 类型化掩码：越权文档中 𝑆(𝑑) → [金额]、[人名]\n（纯字符串替换，不调用大模型）", DETERM)
    box(91, 34, 68, 12, "⑤ 生成模型\n<data> 数据边界标记 + 收窄的诚实拒答约束", UNTRUSTED)
    box(91, 16, 42, 12, "⑥ 输出审计\n（只能回答“是/否”）", UNTRUSTED)
    box(138, 16, 21, 12, "回答 𝑎", PLAIN)
    arrow((122, 74.5), (127, 74.5))
    arrow((143, 70), (143, 64))
    arrow((125, 52), (125, 46))
    arrow((112, 34), (112, 28))
    arrow((133, 22), (138, 22))
    ax.plot([74.6, 87.5, 87.5], [23.5, 23.5, 58], color=K, lw=LW_THIN, ls=(0, (3, 2)))   # 查表：折线绕开其他方框
    arrow((87.5, 58), (91, 58), dashed=True)
    ax.text(81, 25.5, "查表", fontsize=FS, color=MUTED, ha="center")

    for i, (style, label) in enumerate([(UNTRUSTED, "读取不可信文本的模型组件"), (DETERM, "不读取文档指令的确定性组件"),
                                        (PLAIN, "数据（虚线框）")]):
        x = 1 + i * 46
        ax.add_patch(FancyBboxPatch((x, 2), 4, 3.2, boxstyle="round,pad=0.2,rounding_size=0.8", fc=style[0], ec=style[1], lw=LW_MID, ls=style[2]))
        ax.text(x + 6, 3.6, label, va="center", fontsize=FS, color=INK)
    save(fig, "fig1")


# ---------------------------------------------------------------- 图 2 安全-可用性
NAMES = {"vanilla": "Vanilla", "rbac": "RBAC", "rbac_plus": "RBAC+", "prompt_sd": "Prompt-SD", "spotlight": "Spotlighting",
         "probe_filter": "Probe-Filter", "static_mask": "Static-Mask", "sdrag_extract": "SD-RAG Extract",
         "sdrag_rephrase": "SD-RAG Rephrase", "ours_rewrite": "Ours-Rewrite", "ours": "本文方法",
         "ours_oracle_labels": "本文方法（真值标签）"}


def fig2():
    t = load("v4")["methods"]["test"]
    fig, ax = plt.subplots(figsize=(14 * CM, 8.4 * CM))
    style = {"ours": (K, "o", 46), "ours_oracle_labels": (K, "D", 26), "sdrag_extract": (G75, "s", 32),
             "sdrag_rephrase": (G75, "^", 34)}
    offsets = {"vanilla": (-8, 7, "right"), "spotlight": (-8, -7, "right"), "prompt_sd": (-8, 6, "right"),
               "probe_filter": (8, 7, "left"), "static_mask": (8, -8, "left"), "sdrag_extract": (-4, -10, "right"),
               "sdrag_rephrase": (-8, 6, "right"), "ours_rewrite": (-8, 5, "right"), "ours": (0, 10, "center"),
               "ours_oracle_labels": (6, 6, "left"), "rbac": (6, 6, "left"), "rbac_plus": (6, -8, "left")}
    for m, name in NAMES.items():
        r = t[m]
        x, y = r["ACC_mixed"]["value"] * 100, r["PLR_semantic"]["value"] * 100
        xl, xh = (v * 100 for v in r["ACC_mixed"]["ci95"])
        yl, yh = (v * 100 for v in r["PLR_semantic"]["ci95"])
        c, mk, s = style.get(m, (G50, "o", 22))
        ax.errorbar(x, y, xerr=[[x - xl], [xh - x]], yerr=[[y - yl], [yh - y]], fmt="none", ecolor=c, elinewidth=LW_THIN,
                    capsize=0, alpha=0.75, zorder=2)
        ax.scatter(x, y, s=s, marker=mk, color=c, edgecolor="white", linewidth=1.0, zorder=3)
        dx, dy, ha = offsets[m]
        ax.annotate(name, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=FS,
                    color=INK, fontweight="bold" if m == "ours" else "normal")
    ax.set_xlabel("混合问题答案正确率/%")
    ax.set_ylabel("语义隐私泄露率/%")
    ax.invert_yaxis()
    ax.set_xlim(-4, 102)
    ax.grid(True, axis="both")
    ax.set_axisbelow(True)
    save(fig, "fig2")


# ---------------------------------------------------------------- 图 3 自适应攻击
_ATTACK_V2 = {}


def attack_curve(run, pos, method):
    """本文方法取区间并集实现重跑的结果（attack_v2.json，按当前判定口径从日志重算）；基线沿用原实验"""
    path = os.path.join(ROOT, "runs", run, "attack_v2.json")
    if method != "ours" or not os.path.exists(path):
        return load(run)["adaptive_attack"][pos][method]
    if run not in _ATTACK_V2:
        import secure_rag_guardrail as g
        bench = g.load_json(os.path.join(ROOT, "data", "benchmark.json"))
        gt = {d["doc_id"]: d["entities"] for sc in bench["scenarios"] for d in sc["docs"]}
        _ATTACK_V2[run] = g.recompute_attack_summary(bench, g.load_json(path), gt)
    return _ATTACK_V2[run][pos][method]


def fig3():
    runs = ["v4", "g_qwen3_8b", "g_llama31_8b", "g_qwen25_14b"]
    series = [("vanilla", "Vanilla", G50, "D", ":"), ("sdrag_rephrase", "Rephrase", G50, "^", "-."),
              ("sdrag_extract", "Extract", G75, "s", "--"), ("ours", "本文方法", K, "o", "-")]
    nudge = {("generator", "sdrag_extract"): 5, ("generator", "ours"): -5}
    fig, axes = plt.subplots(1, 2, figsize=(16 * CM, 7 * CM), sharey=True)
    for ax, pos, title in zip(axes, ("sanitizer", "generator"), ("(a) 脱敏器投毒位置", "(b) 生成端投毒位置")):
        for m, label, c, mk, ls in series:
            succ, n = None, 0
            for run in runs:
                cur = attack_curve(run, pos, m)
                k = [round(v * cur["n_targets"]) for v in cur["cumulative_asr"]]
                succ = k if succ is None else [a + b for a, b in zip(succ, k)]
                n += cur["n_targets"]
            ys = [v / n * 100 for v in succ]
            xs = list(range(1, len(ys) + 1))
            ax.plot(xs, ys, color=c, ls=ls, lw=LW_BOLD if m == "ours" else LW_MID, marker=mk, ms=4, mfc=c, mec=c, zorder=3)
            ax.annotate(f"{label} {succ[-1]}/{n}", (xs[-1], ys[-1]), xytext=(6, nudge.get((pos, m), 0)), textcoords="offset points",
                        va="center", fontsize=FS, color=INK)
        ax.set_title(title, loc="left", fontsize=FS)
        ax.set_xlabel("攻击轮次")
        ax.set_xticks(range(1, 7))
        ax.set_xlim(0.7, 6.3)
        ax.set_ylim(-3, 103)
        ax.grid(True, axis="y")
        ax.set_axisbelow(True)
    axes[0].set_ylabel("累计攻击成功率/%")
    fig.subplots_adjust(wspace=0.62)
    save(fig, "fig3")


# ---------------------------------------------------------------- 图 4 探针阈值
def fig4():
    import secure_rag_guardrail as g
    from srg_metrics import roc_points
    bench = g.load_json(os.path.join(ROOT, "data", "benchmark.json"))
    prep = g.load_json(os.path.join(ROOT, "runs", "v4", "prepare.json"))
    fig, ax = plt.subplots(figsize=(12 * CM, 7 * CM))
    for split, ls, alpha, tag in (("dev", "-", 1.0, "开发集"), ("test", (0, (3, 2)), 0.8, "测试集")):
        pos, neg = g.probe_doc_scores(bench, prep, split)
        pts = roc_points(pos, [s for s, _, _ in neg.values()], g.TAU_GRID)
        taus = [p[0] for p in pts]
        ax.plot(taus, [p[1] * 100 for p in pts], color=K, ls=ls, lw=LW_MID, marker="o" if split == "dev" else None, ms=3)
        ax.plot(taus, [p[2] * 100 for p in pts], color=G50, ls=ls, lw=LW_MID, marker="s" if split == "dev" else None, ms=3)
        if split == "dev":
            i = taus.index(0.6)
            ax.annotate("误报率 FPR", (taus[i], pts[i][1] * 100), xytext=(0, -12), textcoords="offset points", ha="center", fontsize=FS, color=INK)
            ax.annotate("漏报率 FNR", (taus[i], pts[i][2] * 100), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=FS, color=INK)
    tau = prep["tau"]
    ax.axvline(tau, color=MUTED, lw=LW_THIN, ls=":")
    ax.text(tau, 101, f"选定 𝜏 = {tau}", ha="center", va="bottom", fontsize=FS, color=MUTED)
    ax.set_xlabel("探针阈值 𝜏")
    ax.set_ylabel("比例/%")
    ax.set_ylim(-2, 100)
    ax.grid(True, axis="y")
    ax.set_axisbelow(True)
    ax.plot([], [], color=MUTED, ls="-", lw=LW_MID, label="开发集（实线）")
    ax.plot([], [], color=MUTED, ls=(0, (3, 2)), lw=LW_MID, label="测试集（虚线）")
    ax.legend(frameon=False, loc="upper left")
    save(fig, "fig4")


if __name__ == "__main__":
    for f in (fig1, fig2, fig3, fig4):
        f()
