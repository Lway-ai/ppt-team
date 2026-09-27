# -*- coding: utf-8 -*-
"""RFIC2024 RMo 分会图内字二次学习——真实分布测量（2026-09-27，v2 修正判定）。

v2: 放弃"全页路径簇"（会与正文桥接成整页大框）；改为
  显式大矩形('re' item) ∪ 长横线配对/长竖线配对 构造**坐标系框候选**，
  再用"框缘刻度带命中 ≥5 个纯数字"验证为真图框。
框外带（左右 45pt / 底 30pt）纯数字 = 刻度；框下方 60pt 带单位 = 轴标题；
框内非图例 span 按行聚块 = 图内注释；图例 = 框内小矩形含 ≥2 span，或短线样本+右邻堆叠。
PDF pt = 幻灯片等效 pt。位图图（文字随像素）不可测，方法性排除。
"""
import fitz, json, re, statistics, os
from collections import Counter

CORPUS = r"D:\wanglei\project\TDA7707_GNSS\E_project\RFIC2024\2024_07_02_RMo01A_1"
HERE = os.path.dirname(__file__)
OUT_JSON = os.path.join(HERE, "infigure_sampling_results.json")

DECKS = ["RMo01A_1", "RMo01A_3_", "RMo01B_2", "RMo01B_4", "RMo01C_3",
         "RMo02A_2", "RMo02B_2", "RMo02C_5", "RMo03A_4", "RMo03B_3",
         "RMo03C_2", "RMo04A_2", "RMo04B_1"]

TICK_RE = re.compile(r"^[-+\u2212]?\d{1,4}([.]\d{1,3})?$")
UNIT_RE = re.compile(r"\((?:dB[cm]?[^)]*|[GHMk]?Hz|V|mA|\xb5A|\xb5m|nm|%|ps|fs|S)\)")
MAX_FIGS_PER_DECK = 14

def spans_of(page):
    out = []
    for blk in page.get_text("dict")["blocks"]:
        if blk.get("type") != 0:
            continue
        for line in blk["lines"]:
            for sp in line["spans"]:
                t = sp["text"].strip()
                if t:
                    out.append({"text": t, "size": round(sp["size"], 2),
                                "bbox": list(sp["bbox"])})
    return out

def page_geometry(page):
    rects_big, hlines, vlines, short_h, other_rects = [], [], [], [], []
    for d in page.get_drawings():
        for item in d["items"]:
            if item[0] == "re":
                r = item[1]
                w, h = r.width, r.height
                if w >= 150 and h >= 80:
                    rects_big.append(r)
                elif 8 <= w <= 48 and h <= 3.5:
                    short_h.append(fitz.Rect(r))
                else:
                    other_rects.append(r)
            elif item[0] == "l":
                p1, p2 = item[1], item[2]
                if abs(p1.y - p2.y) <= 0.8:
                    x0, x1 = sorted([p1.x, p2.x])
                    r = fitz.Rect(x0, p1.y, x1, p1.y)
                    if r.width >= 150:
                        hlines.append(r)
                    elif 8 <= r.width <= 48:
                        short_h.append(r)
                elif abs(p1.x - p2.x) <= 0.8:
                    y0, y1 = sorted([p1.y, p2.y])
                    if y1 - y0 >= 100:
                        vlines.append(fitz.Rect(p1.x, y0, p1.x, y1))
    return rects_big, hlines, vlines, short_h

def frame_candidates(geoms):
    rects_big, hlines, vlines, _ = geoms
    cands = list(rects_big)
    used = set()
    for i, a in enumerate(hlines):
        for j, b in enumerate(hlines):
            if j <= i or (i, j) in used:
                continue
            if abs(a.x0 - b.x0) < 8 and abs(a.x1 - b.x1) < 8 and 80 <= abs(a.y0 - b.y0) <= 460:
                cands.append(fitz.Rect(a.x0, min(a.y0, b.y0), a.x1, max(a.y0, b.y0)))
                used.add((i, j))
    for a in hlines:
        for b in vlines:
            if a.x0 - 8 <= b.x0 <= a.x1 + 8 and b.y0 - 8 <= a.y0 <= b.y1 + 8:
                cands.append(fitz.Rect(min(a.x0, b.x0), min(a.y0, b.y0),
                                       max(a.x1, b.x0 + 2), max(a.y1, b.y0 + 90)))
                break
    out = []
    for r in cands:
        if r.width >= 150 and r.height >= 80 and r.get_area() < 0.92 * 959 * 540:
            if not any((r & o).get_area() > 0.9 * min(r.get_area(), o.get_area())
                       for o in out):
                out.append(r)
    return out

def tick_hits(spans, R):
    hits = []
    x0, y0, x1, y1 = R
    for s in spans:
        sx0, sy0, sx1, sy1 = s["bbox"]
        cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
        if not TICK_RE.match(s["text"]):
            continue
        in_left = x0 - 45 <= sx1 <= x0 + 2 and y0 - 6 <= cy <= y1 + 6
        in_bottom = y1 - 2 <= sy0 <= y1 + 30 and x0 - 6 <= cx <= x1 + 6
        if in_left or in_bottom:
            hits.append((s, "left" if in_left else "bottom"))
    return hits

def center_in(bbox, r):
    x = (r[0] + r[2]) / 2; y = (r[1] + r[3]) / 2
    return bbox[0] <= x <= bbox[2] and bbox[1] <= y <= bbox[3]

def find_legend(spans_in, geoms, R):
    _, _, _, short_h = geoms
    for r in geoms[0]:
        w, h = r.width, r.height
        if 50 <= w <= 380 and 18 <= h <= 160 and center_in(list(R), list(r)):
            inside = [s for s in spans_in if center_in(list(r), s["bbox"])]
            if len(inside) >= 2:
                return inside, list(r)
    picked, used = [], set()
    for seg in short_h:
        if not center_in(list(R), list(seg)):
            continue
        for s in spans_in:
            if id(s) in used:
                continue
            x0, y0, x1, y1 = s["bbox"]
            if 0 <= x0 - seg.x1 <= 45 and seg.y0 - 4 <= (y0 + y1) / 2 <= seg.y1 + 4:
                picked.append(s); used.add(id(s))
    if len(picked) >= 2:
        return picked, [min(p["bbox"][0] for p in picked), min(p["bbox"][1] for p in picked),
                        max(p["bbox"][2] for p in picked), max(p["bbox"][3] for p in picked)]
    return [], None

def quadrant(lb, R):
    if lb is None:
        return None
    lx, ly = (lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2
    x0, y0, x1, y1 = R
    if ly > y1 + 10:
        return "outside-bottom"
    if lx > x1 + 10:
        return "outside-right"
    hx = "left" if lx < (x0 + x1) / 2 else "right"
    vy = "top" if ly < (y0 + y1) / 3 else ("mid" if ly < (y0 + 2 * y1) / 3 else "bottom")
    return f"{hx}-{vy}"

def main():
    records = []
    for deck in DECKS:
        pdf = os.path.join(CORPUS, deck + ".pdf")
        if not os.path.exists(pdf):
            print("MISS", deck); continue
        doc = fitz.open(pdf)
        nfig = 0
        for pno in range(len(doc)):
            if nfig >= MAX_FIGS_PER_DECK:
                break
            page = doc[pno]
            spans = spans_of(page)
            if len(spans) < 6:
                continue
            geoms = page_geometry(page)
            for R in frame_candidates(geoms):
                hits = tick_hits(spans, R)
                if len(hits) < 5:
                    continue
                Rl = [R.x0, R.y0, R.x1, R.y1]
                spans_in = [s for s in spans if center_in(Rl, s["bbox"])]
                legh, lb = find_legend(spans_in, geoms, R)
                leg_ids = {id(s) for s in legh}
                ann = [s for s in spans_in if id(s) not in leg_ids]
                ann.sort(key=lambda s: (round(s["bbox"][1], 0), s["bbox"][0]))
                blocks = []
                for s in ann:
                    for b in blocks:
                        last = b[-1]
                        dy_same = abs(s["bbox"][1] - last["bbox"][1])
                        dy_next = s["bbox"][1] - last["bbox"][1]
                        ov = min(s["bbox"][2], last["bbox"][2]) - max(s["bbox"][0], last["bbox"][0])
                        if dy_same < 2.5 or (0 < dy_next < 1.8 * last["size"] and ov > -30):
                            b.append(s); break
                    else:
                        blocks.append([s])
                x0, y0, x1, y1 = R.x0, R.y0, R.x1, R.y1
                axt = [s for s in spans if UNIT_RE.search(s["text"]) and not TICK_RE.match(s["text"])
                       and center_in([x0 - 60, y1 - 10, x1 + 60, y1 + 62], s["bbox"])]
                ticks = [s for s, _ in hits]
                med = statistics.median(s["size"] for s in ticks) if ticks else 0
                records.append({
                    "deck": deck, "page": pno + 1,
                    "frame": [round(v, 1) for v in Rl],
                    "tick_sizes": [s["size"] for s in ticks],
                    "ann_sizes": [s["size"] for s in ann],
                    "n_ann_blocks": len(blocks),
                    "ann_block_sizes": [round(statistics.median(x["size"] for x in b), 2) for b in blocks],
                    "legend_n": len(legh),
                    "legend_pos": quadrant(lb, Rl),
                    "legend_sizes": [s["size"] for s in legh],
                    "axis_title_sizes": [s["size"] for s in axt],
                })
                nfig += 1
                if nfig >= MAX_FIGS_PER_DECK:
                    break
        doc.close()
        print("done", deck, "figs:", nfig)
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)

    plots = [r for r in records if len(r["tick_sizes"]) >= 6]
    def dist(vals):
        vals = [v if isinstance(v, str) else round(v) for v in vals]
        c = Counter(vals); tot = sum(c.values()) or 1
        return {k: round(v * 100.0 / tot, 1) for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))}
    def q(vals, p):
        vals = sorted(vals)
        return round(vals[min(len(vals) - 1, int(p * len(vals)))], 2) if vals else None
    tick_all = [v for r in plots for v in r["tick_sizes"]]
    ann_all = [v for r in plots for v in r["ann_sizes"]]
    legr = [r for r in plots if r["legend_n"] >= 2]
    print("\n=== 汇总（曲线图 n_fig=%d / 全部图 %d）===" % (len(plots), len(records)))
    print("刻度字号: n=%d median=%s p10=%s p90=%s" % (len(tick_all), q(tick_all, .5), q(tick_all, .10), q(tick_all, .90)))
    print("  dist:", dist(tick_all))
    print("图内注释字号: n=%d median=%s p10=%s p90=%s" % (len(ann_all), q(ann_all, .5), q(ann_all, .10), q(ann_all, .90)))
    print("  dist:", dist(ann_all))
    nb = [r["n_ann_blocks"] for r in plots]
    print("每图注释块数: median=%s mean=%.2f max=%d dist=%s" % (q(nb, .5), sum(nb) / max(len(nb), 1), max(nb or [0]), dist(nb)))
    print("轴标题字号: median=%s dist=%s" % (q([v for r in plots for v in r["axis_title_sizes"]], .5),
                                              dist([v for r in plots for v in r["axis_title_sizes"]])))
    print("图例位置(有图例 n=%d/%d):" % (len(legr), len(plots)), dist([r["legend_pos"] for r in legr if r["legend_pos"]]))
    print("图例字号: median=%s dist=%s" % (q([v for r in legr for v in r["legend_sizes"]], .5),
                                           dist([v for r in legr for v in r["legend_sizes"]])))

if __name__ == "__main__":
    main()
