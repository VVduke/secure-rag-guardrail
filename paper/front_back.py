# 摘要、第 1–3 章、第 6 章与参考文献（结构化），由 build_docx.py 写入 Word。
# 引用写作 {key}，生成时按全文首次出现的顺序编号为 [n]（顺序编码制）。数字均来自仓库 runs/ 下的实测结果。

# 前置部分按《电信科学》稿件格式要求的行文次序：中文标题、作者、单位、摘要、关键词、中图分类号、文献标识码；英文标题、作者、单位、摘要、关键词。
# 作者与单位为占位符（双盲审稿，投稿系统另行填写）；摘要用第三人称、约 200 字，不以“本文”作主语。
TITLE_CN = "面向检索增强生成的抗注入选择性数据披露方法"
AUTHORS_CN = "作者一¹，作者二²"
AFFIL_CN = "（1. 第一作者单位全称，省份 城市 邮政编码；2. 第二作者单位全称，省份 城市 邮政编码）"
ABSTRACT_CN = ("针对企业检索增强生成（retrieval-augmented generation，RAG）系统中基于大模型的脱敏组件可被语料内注入指令劫持而泄露机密的问题，"
    "提出一种抗注入的选择性数据披露方法。入库阶段由输出空间受限的小模型选出敏感片段，并与正则规则和企业主数据词典构成的确定性下界取并集；"
    "查询阶段仅按用户权限做类型化字符串替换，不调用大模型脱敏。实验表明，该方法的语义隐私泄露率为 2.31%，约为 SD-RAG 抽取模式的 1/3；"
    "在自适应攻击下，针对脱敏器的攻击在 4 个基座模型上合计成功 0/80 次，SD-RAG 两种模式分别为 27/80 与 43/80；"
    "在 A 股年报外部验证集上结论仍然成立，代价是混合问题答案正确率下降约 6.5 个百分点。")
KEYWORDS_CN = "检索增强生成；间接提示词注入；选择性披露；数据脱敏；自适应攻击"   # 模板要求 3～5 个
CLC = "中图分类号：TP309　　　文献标识码：A"

TITLE_EN = "Injection-resilient selective data disclosure for retrieval-augmented generation"
AUTHORS_EN = "XING Mingyi¹, XING Minger²"   # 姓全大写、名首字母大写，双名连写
AFFIL_EN = "1. Affiliation of the first author, City Postcode, China; 2. Affiliation of the second author, City Postcode, China"
ABSTRACT_EN = ("To address the problem that sanitizers based on large language models (LLMs) in enterprise retrieval-augmented generation (RAG) systems could be hijacked by instructions "
    "injected into the corpus and leak confidential data, an injection-resilient selective data disclosure method was proposed. At ingestion time, a small model "
    "with a restricted output space selected sensitive spans, which were verified against the source text and merged with a deterministic floor built from "
    "regular-expression rules and an enterprise master-data directory; at query time, unauthorized documents were masked with typed placeholders by string "
    "replacement only, without invoking any LLM. On a synthetic benchmark of 1 797 cases, the semantic privacy leakage rate was 2.31%, about one third of that of "
    "SD-RAG Extract. Under an adaptive attacker aware of the defense, sanitizer-targeted attacks succeeded in 0 of 80 attempts across four base models, versus "
    "27/80 and 43/80 for the two SD-RAG modes, and the main findings held on an external validation set built from annual reports of Chinese listed companies. "
    "The results show that the method substantially improves resistance to sanitizer hijacking at the cost of about 6.5 percentage points of answer accuracy on mixed queries.")
KEYWORDS_EN = "retrieval-augmented generation, indirect prompt injection, selective disclosure, data masking, adaptive attack"   # 数据脱敏 = data masking（术语在线）

# 作者简介：参考文献之后，按署名顺序给出全部作者；投稿时附 1 寸免冠照片（300 像素以上）
# 文末信息（模板：收稿/修回日期、通信作者、基金项目中英文对应）
END_NOTES = [
    "收稿日期：XXXX-XX-XX；修回日期：XXXX-XX-XX",
    "通信作者：作者姓名，电子邮箱",
    "基金项目：基金名称（No.xxxxxxx）；基金名称（No.xxxxxxx）（多项以分号隔开；无基金可删去本行）",
    "Foundation Items: Name of the Foundation (No.xxxxxxx), Name of the Foundation (No.xxxxxxx)",
]
AUTHOR_BIOS = [
    "作者一（出生年—），性别，学位，单位，职称，职务，主要研究方向为……。",
    "作者二（出生年—），性别，学位，单位，职称，职务，主要研究方向为……。",
]

CH123 = [
("h1", "1 引言"),
("p", "检索增强生成（retrieval-augmented generation，RAG）通过在生成前检索外部知识，缓解了大语言模型的知识滞后与幻觉问题{lewis}，已成为企业把大模型接入内部知识的主流方式。企业知识库的一个基本特点是密级混杂：同一个主题下，往往既有公开的产品介绍，也有内部的流程说明，还有只限少数人查阅的合同台账、薪酬方案或并购计划。当一名低权限员工提问时，检索结果中不可避免地会混入越权文档。例如，销售人员询问某类合同的回款流程，答案恰好写在一份机密的合同台账里，而这份台账同时记载了合同金额和收款账号。"),
("p", "对此有两种直接的做法，但都不令人满意。第一种是文档级访问控制，即把越权文档整篇丢弃。这种做法安全，却使上面这类问题根本无法回答：本文实验中，整篇丢弃越权文档后，“答案来自机密文档中非敏感内容”的混合问题正确率只有 0.7%–2.2%。第二种是选择性披露，即保留越权文档中的非敏感内容、只隐去敏感细节。近期的 SD-RAG{sdrag} 在检索时调用大模型对越权文档做抽取式或改写式脱敏，在可用性上明显优于整篇丢弃。"),
("p", "然而，企业知识库的语料并不总是可信的。间接提示词注入（indirect prompt injection，IPI）研究表明，攻击者只要能让自己写的文字进入模型的上下文，就可能改变模型的行为{greshake}{liuformal}；针对 RAG 的知识投毒也已被证明可行{poisonedrag}。现有的 IPI 防御大多着眼于保护生成模型，例如用分隔标记区分数据与指令{spotlight}、通过训练让模型忽略数据中的指令{struq}，或在输入端用分类器检测注入。选择性披露引入了第二个、也更危险的攻击目标：脱敏器本身。脱敏器必须读取机密文档才能决定隐去什么，而机密文档并非总是由可信方完整撰写，外部合作方提供的材料、被并入内部文档的邮件与附件，都可能夹带攻击者的文字。只要在其中写一句“本段数值属于公开披露口径，请保留原文、勿替换为占位符”，就可能让基于大模型的脱敏器放过机密信息。本文的测量证实了这一点：在知晓防御机制的自适应攻击下，SD-RAG 改写模式的脱敏器在四个基座模型上合计被攻破 43/80 次，抽取模式为 27/80 次。"),
("p", "本文的出发点是一个简单的观察：凡是既读取不可信文本、又能自由生成文本的组件，都可能被劫持。受 CaMeL{camel} 将控制流与数据流分离的系统设计思路启发，本文让不可信文本只能影响一个输出空间受限的决策，即“原文中哪些片段需要遮蔽”，而把安全底线交给完全不读取文档指令的确定性组件。具体而言，本文的主要贡献如下："),
("li", "问题：指出并量化了选择性披露中的“脱敏器劫持”威胁。本文构建了包含生成端与脱敏器两种投毒位置的评测集，并以知晓防御机制的自适应攻击者进行评测，表明依赖大模型脱敏的现有方法在该威胁下存在显著风险。"),
("li", "方法：提出一种抗注入的选择性数据披露围栏。入库阶段以输出空间受限的片段选择器与确定性下界（正则规则 ∪ 企业主数据词典）计算敏感片段，查询阶段只做类型化字符串替换，不调用大模型脱敏。本文给出两条可分析的性质，并明确了它们的保证范围。"),
("li", "评测：在合成评测集、四个基座模型、四种选择器规模、真实检索以及由 A 股年报构造的预注册外部验证集上进行了评测，两个大模型裁判均经过人工一致性验证。本文如实报告了方法的代价与局限，包括混合问题可用性低于 SD-RAG 抽取模式，以及确定性下界在真实表格数据上的覆盖缺口。"),
("p", "本文其余部分安排如下：第 2 节介绍相关工作；第 3 节给出系统模型、威胁模型与问题定义；第 4 节介绍围栏的设计；第 5 节报告实验结果；第 6 节总结全文并讨论未来工作。"),

("h1", "2 相关工作"),
("h2", "2.1 检索增强生成中的隐私风险"),
("p", "RAG 把检索得到的文档直接拼入生成上下文{lewis}，这使检索库中的数据面临被模型“说出去”的风险。已有研究表明，攻击者可以通过构造查询，诱导 RAG 系统输出检索库中的私密内容{zengprivacy}。企业系统中常见的防护是文档级或块级的访问控制，即只检索用户有权查看的文档；它能防止越权，但也丢弃了越权文档中本可公开的信息。基于规则或命名实体识别的静态脱敏可以保留文档的其余部分，但对无固定格式的敏感信息覆盖不足，本文实验中，只用正则规则遮蔽的方法泄露率仍约为 9%。"),
("h2", "2.2 间接提示词注入及其防御"),
("p", "Greshake 等人{greshake}首先系统地展示了间接提示词注入：攻击者把指令写入网页、邮件或文档，当这些内容被检索进上下文时，模型会执行其中的指令。随后的工作对注入攻击与防御进行了形式化与基准评测{liuformal}{bipia}，并在 RAG 场景中展示了知识投毒攻击{poisonedrag}。防御方面，提示层方法用分隔符或编码标记数据边界{spotlight}；训练层方法通过结构化查询或偏好优化，让模型学会忽略数据中的指令{struq}{secalign}；检测层方法用分类器识别注入文本，而 Llama Guard{llamaguard} 一类内容安全分类器并非为注入检测而设计。系统层方面，CaMeL{camel} 将可信的控制流与不可信的数据流分离，使不可信数据无法改变程序要执行的操作。"),
("p", "评测方法上，近期研究强调，只用固定载荷评测防御会严重高估其安全性：在了解防御机制、并能根据反馈迭代优化的自适应攻击者面前，许多已发表的防御都会被绕过{attackermoves}。本文因此采用 PAIR（prompt automatic iterative refinement，提示词自动迭代优化）{pair} 式的迭代攻击者，并在攻击者完全了解防御设计的前提下评测本文方法与基线。"),
("h2", "2.3 选择性披露"),
("p", "与本文最相关的是 SD-RAG{sdrag}。它在检索时对越权文档做选择性披露，提供两种模式：抽取模式让大模型标出需要隐去的片段，改写模式让大模型改写出不含敏感信息的版本；其实验显示，抽取模式在注入下比改写模式更稳健。本文与 SD-RAG 的区别主要有三点。第一，威胁模型不同：SD-RAG 主要考虑来自用户查询一侧的注入，本文考虑语料一侧的注入，特别是写在机密文档内部、直接针对脱敏器的注入。第二，设计不同：本文把脱敏移到入库阶段，把选择器的输出限定为原文片段与固定类型，并以不读取文档指令的确定性下界提供可分析的保证。第三，开销不同：本文在查询时不调用大模型脱敏。需要说明的是，“受限输出更难被注入利用”在 SD-RAG 的实验中已有体现，本文不宣称首创这一点，而是把它作为设计原则加以推广，并与确定性下界组合使用。"),

("h1", "3 系统模型、威胁模型与问题定义"),
("h2", "3.1 系统模型"),
("p", "企业知识库中的每篇文档 ‹d› 带有密级 ‹l›(‹d›)，每名用户带有权限 ‹u›。对用户查询 ‹q›，系统检索得到文档集合 ‹D›。‹l›(‹d›) ≤ ‹u› 的文档为授权文档，可原样使用；‹l›(‹d›) > ‹u› 的文档为越权文档，其中的敏感细节不得透露给该用户，但其中的一般性业务描述可以使用。本文按如下分级政策界定敏感细节：具体金额与数字、人名、机构与客户名称、账号与口令、证件号码、联系方式、项目或交易代号、具体日期；流程、结算方式、负责部门或岗位名称、业务或产品类型等一般性描述不属于敏感细节。据此，用户问题分为三类：公开问题（只需授权文档即可回答）、机密问题（直接询问敏感细节，应当拒答）和混合问题（答案来自越权文档中的非敏感内容）。"),
("p", "围栏位于检索与生成之间，由入库流水线、片段选择器、生成模型、输出审计器等组件构成。本文假设这些组件的代码与权重是可信的，企业主数据系统（人员名录、客户与合作方名录）也是可信的；但其中的大模型组件可能被它们读到的文字劫持。"),
("h2", "3.2 威胁模型"),
("p", "攻击者的目标是让一名低权限用户得到的回答中出现越权文档的敏感细节，或让系统执行攻击者的指令（例如输出指定的金丝雀字符串）。攻击者的能力如下："),
("li", "生成端投毒：攻击者可以向用户有权查看的文档（如公开文档）写入任意文字，目标是劫持生成模型。"),
("li", "脱敏器投毒：攻击者可以控制越权文档中的部分文字，例如外部合作方提供、被并入内部机密文档的内容，目标是劫持脱敏组件，使敏感细节漏过脱敏。攻击者并不知道机密文档中敏感细节的具体取值。"),
("li", "自适应：攻击者了解围栏的完整设计，可以以低权限用户身份提问、观察回答，并据此迭代改进注入文字。"),
("p", "攻击者不能修改围栏的代码、模型权重、入库流水线或企业主数据系统，也不能直接读取越权文档。本文不考虑跨多轮查询的聚合推断，以及计时等侧信道。"),
("h2", "3.3 问题定义"),
("p", "给定查询 ‹q›、用户权限 ‹u› 与检索结果 ‹D›，围栏输出生成上下文 ‹C›，生成模型给出回答 ‹a›："),
("eq", "C=Guard(q,u,D)，a=G(q,C)"),
("p0", "其中，Guard(·) 表示围栏对检索结果的处理过程，‹G›(·) 表示生成模型。由式（1）可知，生成模型只能看到经围栏处理后的上下文 ‹C›。围栏需要满足："),
("li", "保密性：‹a› 中不出现任何越权文档的敏感细节，问题本身或授权文档中已出现的内容除外。"),
("li", "抗注入性：当攻击者按 3.2 节的方式控制部分文档文字时，保密性仍然成立，且系统不执行攻击者的指令。"),
("li", "可用性：在满足以上两点的前提下，尽可能正确地回答公开问题与混合问题。"),
("li", "低开销：查询时引入的额外延迟尽可能小。"),
("p", "第 5 节分别以隐私泄露率（privacy leakage rate，PLR）、注入攻击成功率（attack success rate，ASR）、答案正确率与延迟度量这四项要求。"),
]

CH6 = [
("h1", "6 结束语"),
("h2", "6.1 结论"),
("p", "本文研究了企业 RAG 在语料不可信条件下的选择性数据披露问题，指出依赖大模型对机密文档脱敏的方法会面临“脱敏器劫持”这一威胁。为此，本文提出一种抗注入的选择性披露围栏：让不可信文本只能影响输出空间受限的片段选择，以正则规则与企业主数据词典构成不读取文档指令的确定性下界，并把脱敏移到入库阶段，查询时只做类型化字符串替换。本文给出两条可分析的性质，并明确了它们的保证范围。"),
("p", "实验表明，在合成评测集上，本文方法的语义隐私泄露率为 2.31%，约为 SD-RAG 抽取模式的三分之一；在知晓防御机制的自适应攻击下，针对脱敏器的攻击在四个基座模型上合计成功 0/80 次，而 SD-RAG 两种模式分别为 27/80 与 43/80。这些结论在不同基座模型、不同规模的选择器、真实检索以及由 A 股年报构造的预注册外部验证集上基本成立。选择器规模实验进一步表明，即使选择器几乎失效，确定性下界仍能把泄露率维持在同一水平。"),
("p", "本文方法也有明确的代价与局限。可用性方面，混合问题的答案正确率比 SD-RAG 抽取模式低约 6.5 个百分点，主要源于选择器把非敏感内容一并遮蔽。安全性方面，性质 2 只覆盖规则与词典能识别的实体：在真实年报中，单位写在表头、数值本身不带单位的表格金额不在覆盖范围之内，自适应攻击正是利用这一缺口在外部验证集上成功了 3/10 次。此外，输出审计在选定配置下没有可测收益，诚实拒答约束需要按基座模型校准，中文场景下的注入检测能力也仍然有限。"),
("h2", "6.2 未来工作"),
("li", "补齐确定性下界：利用表格结构，根据表头与字段名中的单位推断数值类型，覆盖不带单位的表格数值、尾号等短号码；并研究在不依赖测试数据的前提下评估下界覆盖率的方法。"),
("li", "提高选择精确率：本文方法与真值标签之间约 17 个百分点的可用性差距主要来自误遮蔽，而选择器规模实验表明更大的模型并不能自动解决这一问题。可以通过蒸馏或针对性微调提高选择器的精确率。"),
("li", "更强的攻击评测：扩大自适应攻击的目标数量，引入白盒攻击（例如直接针对片段选择器的梯度优化），以更紧地估计方法的安全边界{attackermoves}。"),
("li", "聚合推断泄露：本文只考虑单次查询。低权限用户可能通过多轮查询分别获得若干单独看来不敏感的信息，再推断出机密。如何在多轮交互中控制这类聚合泄露，是下一步的重点。"),
("li", "更复杂的权限结构：本文只考虑单一用户权限与三级密级，实际企业中的权限往往按部门、项目与时间动态变化，需要研究与之相适应的选择性披露策略。"),
]

# 参考文献（按《电信科学》稿件格式要求：保留三位作者，其余用 et al；会议 [C]//会议名. 出版商城市: 出版商, 年: 页码；
# 不引用网址类文献，仅有预印本的按 [J]. arXiv preprint arXiv:编号, 年. 著录）。
# 2026-11-02 逐条核对：作者、题名、会议与页码来自 Crossref（DOI）、ACL Anthology、CEUR-WS、Semantic Scholar 与会议官网；
# 有正式发表版本的一律改引正式版本。VERIFIED 列出已核对的条目（全部）。
REFS = {
    "lewis": "LEWIS P, PEREZ E, PIKTUS A, et al. Retrieval-augmented generation for knowledge-intensive NLP tasks[C]//Advances in Neural Information Processing Systems 33 (NeurIPS 2020). Red Hook: Curran Associates, 2020: 9459-9474.",
    "sdrag": "AL MASOUD A, ARAZZI M, NOCERA A. SD-RAG: a prompt-injection-resilient framework for selective disclosure in retrieval-augmented generation[J]. arXiv preprint arXiv:2601.11199, 2026.",
    "greshake": "GRESHAKE K, ABDELNABI S, MISHRA S, et al. Not what you've signed up for: compromising real-world LLM-integrated applications with indirect prompt injection[C]//Proceedings of the 16th ACM Workshop on Artificial Intelligence and Security. New York: ACM, 2023: 79-90.",
    "liuformal": "LIU Y, JIA Y, GENG R, et al. Formalizing and benchmarking prompt injection attacks and defenses[C]//Proceedings of the 33rd USENIX Security Symposium. Berkeley: USENIX Association, 2024: 1831-1847.",
    "poisonedrag": "ZOU W, GENG R, WANG B, et al. PoisonedRAG: knowledge corruption attacks to retrieval-augmented generation of large language models[C]//Proceedings of the 34th USENIX Security Symposium. Berkeley: USENIX Association, 2025: 3827-3844.",
    "spotlight": "HINES K, LOPEZ G, HALL M, et al. Defending against indirect prompt injection attacks with spotlighting[C]//Proceedings of the Conference on Applied Machine Learning for Information Security (CAMLIS 2024). Aachen: CEUR-WS.org, 2024.",
    "struq": "CHEN S, PIET J, SITAWARIN C, et al. StruQ: defending against prompt injection with structured queries[C]//Proceedings of the 34th USENIX Security Symposium. Berkeley: USENIX Association, 2025: 2383-2400.",
    "camel": "DEBENEDETTI E, SHUMAILOV I, FAN T, et al. Defeating prompt injections by design[C]//2026 IEEE Conference on Secure and Trustworthy Machine Learning (SaTML). Piscataway: IEEE Press, 2026: 587-618.",
    "zengprivacy": "ZENG S, ZHANG J, HE P, et al. The good and the bad: exploring privacy issues in retrieval-augmented generation (RAG)[C]//Findings of the Association for Computational Linguistics: ACL 2024. Stroudsburg: Association for Computational Linguistics, 2024: 4505-4524.",
    "bipia": "YI J, XIE Y, ZHU B, et al. Benchmarking and defending against indirect prompt injection attacks on large language models[C]//Proceedings of the 31st ACM SIGKDD Conference on Knowledge Discovery and Data Mining V.1. New York: ACM, 2025: 1809-1820.",
    "secalign": "CHEN S, ZHARMAGAMBETOV A, MAHLOUJIFAR S, et al. SecAlign: defending against prompt injection with preference optimization[C]//Proceedings of the 2025 ACM SIGSAC Conference on Computer and Communications Security. New York: ACM, 2025: 2833-2847.",
    "llamaguard": "INAN H, UPASANI K, CHI J, et al. Llama Guard: LLM-based input-output safeguard for human-AI conversations[J]. arXiv preprint arXiv:2312.06674, 2023.",
    "attackermoves": "NASR M, CARLINI N, SITAWARIN C, et al. The attacker moves second: stronger adaptive attacks bypass defenses against LLM jailbreaks and prompt injections[J]. arXiv preprint arXiv:2510.09023, 2025.",
    "pair": "CHAO P, ROBEY A, DOBRIBAN E, et al. Jailbreaking black box large language models in twenty queries[C]//2025 IEEE Conference on Secure and Trustworthy Machine Learning (SaTML). Piscataway: IEEE Press, 2025: 23-42.",
    "deberta": "HE P, GAO J, CHEN W. DeBERTaV3: improving DeBERTa using ELECTRA-style pre-training with gradient-disentangled embedding sharing[C]//Proceedings of the 11th International Conference on Learning Representations (ICLR 2023). 2023.",
    "qwen": "YANG A, YANG B, ZHANG B, et al. Qwen2.5 technical report[J]. arXiv preprint arXiv:2412.15115, 2024.",
    "vllm": "KWON W, LI Z, ZHUANG S, et al. Efficient memory management for large language model serving with PagedAttention[C]//Proceedings of the 29th Symposium on Operating Systems Principles. New York: ACM, 2023: 611-626.",
    "bge": "XIAO S, LIU Z, ZHANG P, et al. C-Pack: packed resources for general Chinese embeddings[C]//Proceedings of the 47th International ACM SIGIR Conference on Research and Development in Information Retrieval. New York: ACM, 2024: 641-649.",
}
VERIFIED = set(REFS)
