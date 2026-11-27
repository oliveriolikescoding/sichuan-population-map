# -*- coding: utf-8 -*-
"""
四川省各市州常住人口分级设色图（第七次全国人口普查，2020）。

版式按 RV-16 排：图内不放主标题与图号块；图号＋题名居中置图下，图注置其下。
字体中文宋体、西文 Times New Roman；图内文字无特别着重不加粗。

用法：
    python map.py            # 读取 四川省.geojson 与 四川人口.csv，输出 四川人口图3.png
"""
import math

import numpy as np
import geopandas as gpd
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Rectangle, Polygon

from _caption import add_caption

BOUNDARY_FILE = "四川省.geojson"
POP_FILE = "四川人口.csv"
NAME_FIELD = "name"
OUT_FILE = "四川人口图3.png"

CMAP = "OrRd"
K = 6
DPI = 300

plt.rcParams["font.family"] = ["Times New Roman", "SimSun"]
plt.rcParams["axes.unicode_minus"] = False

SHORT = {
    "阿坝藏族羌族自治州": "阿坝州",
    "甘孜藏族自治州": "甘孜州",
    "凉山彝族自治州": "凉山州",
}


def short_name(n: str) -> str:
    return SHORT.get(n, n.replace("市", ""))


def jenks(values, k: int) -> list[float]:
    """一维 Fisher-Jenks 自然间断：返回 k 个上界（升序）。"""
    v = np.sort(np.asarray(values, dtype=float))
    n = len(v)
    k = min(k, n)
    dp = np.full((k + 1, n + 1), np.inf)
    prev = np.zeros((k + 1, n + 1), dtype=int)
    dp[0, 0] = 0.0
    for j in range(1, k + 1):
        for i in range(j, n + 1):
            best, arg = np.inf, j
            for t in range(j, i + 1):
                seg = v[t - 1:i]
                cost = ((seg - seg.mean()) ** 2).sum()
                cand = dp[j - 1, t - 1] + cost
                if cand < best:
                    best, arg = cand, t
            dp[j, i] = best
            prev[j, i] = arg
    upper, i = [], n
    for j in range(k, 0, -1):
        upper.append(v[i - 1])
        i = prev[j, i] - 1
    return sorted(upper)[:-1]


def nice_step(span: float) -> float:
    for step in (0.5, 1.0, 2.0, 3.0):
        if span / step <= 7:
            return step
    return 5.0


# ---------- 1. 数据 ----------
gdf = gpd.read_file(BOUNDARY_FILE)
if NAME_FIELD not in gdf.columns:
    raise SystemExit(f"边界里没有字段「{NAME_FIELD}」")

pop = pd.read_csv(POP_FILE, encoding="utf-8").rename(columns={"市州": "name"})
pop["人口"] = pd.to_numeric(pop["人口"], errors="coerce")
merged = gdf.merge(pop, on="name", how="left")
plot_gdf = merged.dropna(subset=["人口"]).copy()
if plot_gdf.empty:
    raise SystemExit("没有匹配到任何人口数据")

vals = plot_gdf["人口"].astype(float).to_numpy()
vmin, vmax = float(vals.min()), float(vals.max())

# ---------- 2. 分档 ----------
bins = jenks(vals, K)
cmap = ListedColormap(plt.get_cmap(CMAP)(np.linspace(0.15, 0.95, K)))
norm = BoundaryNorm([vmin] + bins + [vmax + 1e-6], cmap.N)
lows = [vmin] + bins
uppers = bins + [vmax]
labels = [f"{l:,.0f}–{h:,.0f}" for l, h in zip(lows, uppers)]

# ---------- 3. 出图 ----------
fig = plt.figure(figsize=(11.69, 8.27), facecolor="white")
ax = fig.add_axes([0.055, 0.235, 0.60, 0.63])
ax.set_facecolor("white")
ax.axis("off")

plot_gdf.plot(column="人口", cmap=cmap, norm=norm, ax=ax,
              edgecolor="#FFFFFF", linewidth=0.6, legend=False)

minx, miny, maxx, maxy = plot_gdf.total_bounds
mid_lat = (miny + maxy) / 2
ax.set_aspect(1 / np.cos(np.radians(mid_lat)))
pad = 0.03
ax.set_xlim(minx - (maxx - minx) * pad, maxx + (maxx - minx) * pad)
ax.set_ylim(miny - (maxy - miny) * pad, maxy + (maxy - miny) * pad)

pe = [patheffects.withStroke(linewidth=2.2, foreground="white")]
for _, row in merged.iterrows():
    if row.geometry is None or row.geometry.is_empty:
        continue
    p = row.geometry.representative_point()
    ax.annotate(short_name(row["name"]), xy=(p.x, p.y), ha="center", va="center",
                fontsize=8.0, color="#1a1a1a", path_effects=pe)

# 图廓（双线）
for inset, lw in ((0.0, 0.9), (0.007, 0.35)):
    ax.add_patch(Rectangle((inset, inset), 1 - 2 * inset, 1 - 2 * inset,
                           transform=ax.transAxes, fill=False, edgecolor="#9AA6B2",
                           linewidth=lw, zorder=6, clip_on=False))

# 经纬度注记
x0, x1 = ax.get_xlim()
y0, y1 = ax.get_ylim()
W, H = x1 - x0, y1 - y0
sx, sy = nice_step(W), nice_step(H)
for v in np.arange(np.ceil(x0 / sx) * sx, x1, sx):
    ax.text(v, y0 - H * 0.012, f"{v:.0f}°", ha="center", va="top",
            fontsize=6.4, color="#4A5A6A", clip_on=False)
for v in np.arange(np.ceil(y0 / sy) * sy, y1, sy):
    ax.text(x0 - W * 0.010, v, f"{v:.0f}°", ha="right", va="center",
            fontsize=6.4, color="#4A5A6A", clip_on=False)

# 指北针（图廓内右上，贴顶边）
nx, ny = 0.955, 0.955
ax.add_patch(Polygon([[nx, ny - 0.028], [nx - 0.010, ny - 0.082],
                      [nx, ny - 0.066], [nx + 0.010, ny - 0.082]],
                     closed=True, transform=ax.transAxes, facecolor="#243447",
                     edgecolor="none", zorder=7))
ax.text(nx, ny - 0.019, "N", transform=ax.transAxes, ha="center", va="top",
        fontsize=7.6, color="#243447", zorder=7)

# 比例尺（按中心纬度换算，四段黑白分段）
km_per_deg = 111.32 * math.cos(math.radians(mid_lat))
bar_km = 200.0
bar_deg = bar_km / km_per_deg
bx, by = x0 + W * 0.030, y0 + H * 0.030
bh = H * 0.008
for i in range(4):
    ax.add_patch(Rectangle((bx + i * bar_deg / 4, by), bar_deg / 4, bh,
                           facecolor="#243447" if i % 2 == 0 else "#FFFFFF",
                           edgecolor="#243447", linewidth=0.5, zorder=7))
for frac, txt, ha in ((0, "0", "center"), (0.5, f"{bar_km / 2:g}", "center"),
                      (1, f"{bar_km:g} km", "right")):
    ax.text(bx + bar_deg * frac, by + bh * 2.6, txt, ha=ha, va="bottom",
            fontsize=6.6, color="#243447", zorder=7)

# 图例（区间式，图外右侧栏）
handles = [Rectangle((0, 0), 1, 1, facecolor=cmap(i / max(K - 1e-9, 1)))
           for i in range(K)]
leg_ax = fig.add_axes([0.66, 0.42, 0.30, 0.34])
leg_ax.axis("off")
leg = leg_ax.legend(handles, labels, title="常住人口（万人）", loc="upper left",
                    frameon=True, fontsize=8.0, title_fontsize=8.4,
                    borderpad=0.7, labelspacing=0.55, handlelength=1.5,
                    handleheight=1.0, handletextpad=0.6)
leg.get_frame().set_facecolor("white")
leg.get_frame().set_edgecolor("#C6D0DA")
leg.get_frame().set_linewidth(0.5)

caption_title = "四川省各市州常住人口（第七次全国人口普查，2020）"
notes = [
    f"共 {len(plot_gdf)} 个市州，单位万人，按 {K} 档自然间断分级，实测取值 {vmin:,.0f}—{vmax:,.0f}",
    "数据来源：国家统计局第七次全国人口普查分市州常住人口",
    "行政界线来自 DataV.GeoAtlas，仅作空间参照，非法定界线",
    f"投影为地理坐标，比例尺按中心纬度 {mid_lat:.1f}° 换算，1° 经差约 {km_per_deg:.0f} km",
    "市州名称取简称，标注点为面要素内部点",
    "本图为示意性专题图，无审图号，非标准地图",
]
add_caption(fig, 1, caption_title, notes, lb=0.055, rb=0.945, pad=0.45, gap=0.10)

plt.savefig(OUT_FILE, dpi=DPI, facecolor="white")
plt.close(fig)
print(f"✅ 完成：{OUT_FILE}（{DPI} dpi，{CMAP}，自然间断 {K} 档）")

