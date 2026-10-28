"""外部验证集第 1 步：按预注册规则从巨潮资讯网抽样 A 股公司，并下载其 2025 年年度报告 PDF

抽样规则（见 docs/EXTERNAL_VALIDATION.md）：
- 每个行业按配额抽取；只保留沪深主板、创业板、科创板（代码以 60/68/00/30 开头），排除 ST 公司；
- 同一公司若有“更正后”版本则取更正后版本；
- 每个行业按证券代码排序后等距抽取，起点由固定种子决定。

用法：
  python external/fetch_reports.py --list-only      # 只生成公司清单 data/external/companies.json（不下载）
  python external/fetch_reports.py                  # 按清单下载 PDF 到 data/external/pdf/（可断点续传）
"""
import argparse
import json
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request

QUERY_URL = "http://www.cninfo.com.cn/new/hisAnnouncement/query"
STATIC_URL = "http://static.cninfo.com.cn/"
UA = {"User-Agent": "Mozilla/5.0 (academic research; contact via repository)"}

# 行业配额（证监会门类，合计 50；金融业报表结构不同，不纳入）
QUOTAS = {
    "制造业": 10,
    "信息传输、软件和信息技术服务业": 6,
    "批发和零售业": 5,
    "建筑业": 5,
    "交通运输、仓储和邮政业": 4,
    "电力、热力、燃气及水生产和供应业": 4,
    "科学研究和技术服务业": 4,
    "采矿业": 3,
    "文化、体育和娱乐业": 3,
    "水利、环境和公共设施管理业": 3,
    "房地产业": 3,
}
SEED = 20261028
TITLE_OK = re.compile(r"2025年年度报告")
TITLE_BAD = re.compile(r"摘要|英文|取消|提示|说明|问询|更正公告|补充公告")


def post(form, retries=4):
    data = urllib.parse.urlencode(form).encode()
    for i in range(retries):
        try:
            req = urllib.request.Request(QUERY_URL, data=data, headers={
                **UA, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            print(f"  查询失败，重试：{e}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise SystemExit("巨潮资讯网查询接口连续失败，请稍后重试")


def list_industry(trade):
    """返回该行业 2026 年上半年披露的全部 2025 年年报（每家公司一条，优先更正后版本）"""
    best, page = {}, 1
    while True:
        d = post({"pageNum": page, "pageSize": 30, "column": "szse", "tabName": "fulltext",
                  "category": "category_ndbg_szsh", "trade": trade, "seDate": "2026-01-01~2026-06-30",
                  "isHLtitle": "false"})
        anns = d.get("announcements") or []
        for a in anns:
            code, name = a["secCode"], a["secName"] or ""
            title = re.sub(r"<[^>]+>", "", a["announcementTitle"] or "")
            if not TITLE_OK.search(title) or TITLE_BAD.search(title.replace("（更正后）", "")):
                continue
            if not code[:2] in ("60", "68", "00", "30") or "ST" in name.upper():
                continue
            rec = {"code": code, "name": name, "industry": trade, "title": title,
                   "url": STATIC_URL + a["adjunctUrl"], "size_kb": a.get("adjunctSize"),
                   "published": time.strftime("%Y-%m-%d", time.localtime(a["announcementTime"] / 1000))}
            prev = best.get(code)
            if prev is None or ("更正" in title and "更正" not in prev["title"]) or \
                    ("更正" in title) == ("更正" in prev["title"]) and rec["published"] > prev["published"]:
                best[code] = rec
        if page >= (d.get("totalpages") or 0) or not anns:
            break
        page += 1
        time.sleep(0.4)
    return sorted(best.values(), key=lambda r: r["code"])


def sample(pool, k, rng):
    """按代码排序后等距抽取 k 家，起点随机（固定种子）"""
    if len(pool) <= k:
        return pool
    step = len(pool) / k
    start = rng.random() * step
    return [pool[int(start + i * step)] for i in range(k)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list-only", action="store_true")
    ap.add_argument("--out", default="data/external")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    manifest_path = os.path.join(args.out, "companies.json")

    if os.path.exists(manifest_path):   # 清单一旦生成即固定（预注册），不重新抽样
        manifest = json.load(open(manifest_path, encoding="utf-8"))
        print(f"沿用已固定的公司清单：{manifest_path}（{len(manifest['companies'])} 家）")
    else:
        rng = random.Random(SEED)
        companies, pools = [], {}
        for trade, k in QUOTAS.items():
            pool = list_industry(trade)
            pools[trade] = len(pool)
            picked = sample(pool, k, rng)
            print(f"{trade}：候选 {len(pool)} 家，抽取 {len(picked)} 家")
            companies += picked
        manifest = {"seed": SEED, "quotas": QUOTAS, "pool_sizes": pools,
                    "created": time.strftime("%Y-%m-%d"), "companies": companies}
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=1)
        print(f"公司清单已保存：{manifest_path}（{len(companies)} 家）")
    if args.list_only:
        return

    pdf_dir = os.path.join(args.out, "pdf")
    os.makedirs(pdf_dir, exist_ok=True)
    for i, c in enumerate(manifest["companies"], 1):
        path = os.path.join(pdf_dir, f"{c['code']}.pdf")
        if os.path.exists(path) and os.path.getsize(path) > 10_000:
            continue
        for attempt in range(4):
            try:
                req = urllib.request.Request(c["url"], headers=UA)
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = r.read()
                if not data.startswith(b"%PDF"):
                    raise ValueError("返回内容不是 PDF")
                with open(path + ".part", "wb") as f:
                    f.write(data)
                os.replace(path + ".part", path)
                print(f"[{i}/{len(manifest['companies'])}] {c['code']} {c['name']}：{len(data) // 1024} KB")
                break
            except Exception as e:
                print(f"  {c['code']} 下载失败，重试：{e}", file=sys.stderr)
                time.sleep(3 * (attempt + 1))
        else:
            print(f"  {c['code']} {c['name']} 下载失败，跳过（重新运行可续传）", file=sys.stderr)
        time.sleep(1.0)
    n = sum(os.path.exists(os.path.join(pdf_dir, f"{c['code']}.pdf")) for c in manifest["companies"])
    print(f"完成：{n}/{len(manifest['companies'])} 份年报位于 {pdf_dir}")


if __name__ == "__main__":
    main()
