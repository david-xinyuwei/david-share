"""Draw the figures in images/ from the published summaries, in English and Chinese.

    python tools/make_figures.py            # charts (matplotlib) and the test-setup figure (Playwright with Microsoft Edge)
    python tools/make_figures.py charts     # charts only

Every value comes from data/storage/summary.json or data/rdma/summary.json; nothing is typed in here.
images/SOURCES.json records each file's SHA-256 and what it shows.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
IMG = ROOT / "images"
S = json.loads((ROOT / "data/storage/summary.json").read_text(encoding="utf-8"))
R = json.loads((ROOT / "data/rdma/summary.json").read_text(encoding="utf-8"))
BLUE, ORANGE, GREEN, GREY, PURPLE = "#0078d4", "#d83b01", "#107c10", "#8a8886", "#8764b8"

TXT = {
    "en": {
        "font": ["Segoe UI"],
        "s_title": "Storage test on one Standard_D96ds_v6, Sweden Central, 20 December 2026 (median of the runs in each group)",
        "a": "Big files: 256 × 1 GiB, read GB/s (higher is better)",
        "b": "Small files: 50,000 × 1 MiB in random order, files per second",
        "c": "Checkpoint: 8 × 20 GiB = 160 GiB, seconds (lower is better)",
        "d": "CPU while reading, Defender for Endpoint on:\nbusy cores of 96",
        "off": "before Defender for Endpoint (run 1)", "on": "after Defender for Endpoint (runs 2 and 3)",
        "aml": "AMLFS\nPremium-500", "bf2": "BlobFuse2\nblock cache", "bf2fc": "BlobFuse2\nfile cache", "az": "azcopy to\nlocal NVMe",
        "prov": "AMLFS provisioned: 6 GB/s",
        "save": "save", "restore": "restore", "nvme": "local NVMe", "bf2d": "BlobFuse2",
        "azc": "azcopy: upload after\nsave, download\nbefore restore",
        "sdk": "Azure C++ SDK", "cores_at": "{c} cores at {g} GB/s",
        "fc_note": "1 run",
        "r_title": "Guest RDMA between two VMs in one subnet: Standard_D96ds_v6 sends, Standard_E48ds_v6 receives (median of 3 runs)",
        "ra": "Bandwidth, Gb/s (higher is better)", "rb": "One-way latency, µs (lower is better)",
        "cap": "sender's outbound limit: 41 Gb/s",
        "tcp1": "TCP\n1 stream", "tcp8": "TCP\n8 streams", "w1": "RDMA write\n1 QP", "w8": "RDMA write\n8 QPs", "s1": "RDMA send\n1 QP",
        "nfst": "NFS over TCP\nnconnect=16", "nfsr": "NFS over\nRDMA", "failed": "mount\nfailed",
        "rdma": "RDMA (ib_write_lat)", "tcp": "TCP (qperf tcp_lat)", "b8": "8 bytes", "b4k": "4 KiB",
    },
    "zh": {
        "font": ["Microsoft YaHei"],
        "s_title": "存储测试：1 台 Standard_D96ds_v6，Sweden Central，2026 年 12 月 20 日（每组取各轮的中位数）",
        "a": "大文件：256 × 1 GiB，读取 GB/s（越高越好）",
        "b": "小文件：50,000 × 1 MiB，随机顺序，每秒文件数",
        "c": "Checkpoint：8 × 20 GiB = 160 GiB，秒（越低越好）",
        "d": "读取时 96 核中忙碌的核数\n（Defender for Endpoint 已生效）",
        "off": "Defender for Endpoint 生效前（第 1 轮）", "on": "Defender for Endpoint 生效后（第 2、3 轮）",
        "aml": "AMLFS\nPremium-500", "bf2": "BlobFuse2\n块缓存", "bf2fc": "BlobFuse2\n文件缓存", "az": "azcopy\n下载到本地 NVMe",
        "prov": "AMLFS 预配吞吐：6 GB/s",
        "save": "保存", "restore": "恢复", "nvme": "本地 NVMe", "bf2d": "BlobFuse2",
        "azc": "azcopy：保存后上传，\n恢复前下载",
        "sdk": "Azure C++ SDK", "cores_at": "{c} 核，{g} GB/s",
        "fc_note": "1 轮",
        "r_title": "同一子网两台 VM 之间的 Guest RDMA：Standard_D96ds_v6 发送，Standard_E48ds_v6 接收（3 轮中位数）",
        "ra": "带宽，Gb/s（越高越好）", "rb": "单向时延，µs（越低越好）",
        "cap": "发送端出站上限：41 Gb/s",
        "tcp1": "TCP\n1 条流", "tcp8": "TCP\n8 条流", "w1": "RDMA 写\n1 个 QP", "w8": "RDMA 写\n8 个 QP", "s1": "RDMA 发送\n1 个 QP",
        "nfst": "NFS over TCP\nnconnect=16", "nfsr": "NFS over\nRDMA", "failed": "挂载\n失败",
        "rdma": "RDMA（ib_write_lat）", "tcp": "TCP（qperf tcp_lat）", "b8": "8 字节", "b4k": "4 KiB",
    },
}


def med(key: str, metric: str):
    g = S["summary"].get(key)
    return g[metric]["median"] if g and g.get(metric) else None


def bars(ax, xs, ys, color, width, labels_fmt="{:.2f}", offset=0.0, label=None, hatch=None):
    pos = [x + offset for x in xs]
    vals = [y if y is not None else 0 for y in ys]
    b = ax.bar(pos, vals, width, color=color, label=label, hatch=hatch, edgecolor="white" if not hatch else color)
    for p, y in zip(pos, ys):
        if y is not None:
            ax.text(p, y, labels_fmt.format(y), ha="center", va="bottom", fontsize=12)
    return b


def storage(lang: str) -> Path:
    t = TXT[lang]
    plt.rcParams["font.family"] = t["font"]
    plt.rcParams["font.size"] = 12
    fig, axs = plt.subplots(2, 2, figsize=(15, 10.5), dpi=150)
    fig.suptitle(t["s_title"], fontsize=16, fontweight="bold")
    w = 0.38

    ax = axs[0][0]
    names = [("amlfs", t["aml"]), ("blobfuse2", t["bf2"]), ("azcopy_to_nvme", t["az"])]
    xs = list(range(len(names)))
    bars(ax, xs, [med(f"T1_big_seq_read|{k}@defender_off", "GBps") for k, _ in names], BLUE, w, offset=-w / 2, label=t["off"])
    bars(ax, xs, [med(f"T1_big_seq_read|{k}@defender_on", "GBps") for k, _ in names], ORANGE, w, offset=w / 2, label=t["on"])
    ax.axhline(6.0, color=GREY, ls="--", lw=1)
    ax.text(-0.45, 6.3, t["prov"], ha="left", va="bottom", fontsize=12, color=GREY)
    ax.set_xticks(xs, [n for _, n in names]); ax.set_ylim(0, 7.6); ax.set_title(t["a"], fontsize=14)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, fontsize=12, frameon=False, bbox_to_anchor=(0.5, 0.955))

    ax = axs[0][1]
    names = [("amlfs", t["aml"]), ("blobfuse2", t["bf2"]), ("blobfuse2_filecache", t["bf2fc"]), ("azcopy_to_nvme", t["az"])]
    xs = list(range(len(names)))
    bars(ax, xs, [med(f"T2_small_rand_read|{k}@defender_off", "files_per_s") for k, _ in names], BLUE, w, "{:,.0f}", -w / 2, t["off"])
    bars(ax, xs, [med(f"T2_small_rand_read|{k}@defender_on", "files_per_s") for k, _ in names], ORANGE, w, "{:,.0f}", w / 2, t["on"])
    fc = med("T2_small_rand_read|blobfuse2_filecache@defender_on", "files_per_s")
    ax.text(2 + w / 2, fc + 330, t["fc_note"], ha="center", va="bottom", fontsize=11, color=GREY)
    ax.set_xticks(xs, [n for _, n in names]); ax.set_ylim(0, 6600); ax.set_title(t["b"], fontsize=14)

    ax = axs[1][0]
    names = [("amlfs", t["aml"]), ("blob_direct_blobfuse2", t["bf2d"]), ("nvme_local", t["nvme"])]
    xs = list(range(len(names) + 1))
    save = [med(f"T3_ckpt_save|{k}", "seconds") for k, _ in names] + [med("T3_ckpt_upload|nvme_to_blob_azcopy", "seconds")]
    rest = [med(f"T4_ckpt_restore|{k}", "seconds") for k, _ in names] + [med("T4_ckpt_restore|blob_to_nvme_azcopy", "seconds")]
    bars(ax, xs, save, BLUE, w, "{:.1f}", -w / 2, t["save"])
    bars(ax, xs, rest, GREEN, w, "{:.1f}", w / 2, t["restore"])
    ax.set_xticks(xs, [n for _, n in names] + [t["azc"]]); ax.set_ylim(0, 70); ax.set_title(t["c"], fontsize=14)
    ax.legend(fontsize=12, loc="upper left")

    ax = axs[1][1]
    cpu = S["cpu_breakdown_defender_on"]
    rows = [("amlfs_read64", t["aml"].replace("\n", " "), GREEN), ("sdk_dl_2x20G", t["sdk"], BLUE),
            ("azcopy_dl_2x20G", t["az"].replace("\n", " "), ORANGE), ("bf2_read64", t["bf2"].replace("\n", " "), ORANGE)]
    ys = list(range(len(rows)))[::-1]
    for y, (k, name, col) in zip(ys, rows):
        ax.barh(y, cpu[k]["busy_cores"], color=col, height=0.55)
        ax.text(cpu[k]["busy_cores"] + 1, y, t["cores_at"].format(c=cpu[k]["busy_cores"], g=f"{cpu[k]['GBps']:.2f}"),
                va="center", fontsize=12)
    ax.set_yticks(ys, [r[1] for r in rows]); ax.set_xlim(0, 115); ax.set_title(t["d"], fontsize=14)
    for a in axs.flat:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    out = IMG / f"results-storage-{lang}.png"
    fig.savefig(out); plt.close(fig)
    return out


def rdma(lang: str) -> Path:
    t = TXT[lang]
    plt.rcParams["font.family"] = t["font"]
    plt.rcParams["font.size"] = 12
    fig, axs = plt.subplots(1, 2, figsize=(15, 5.8), dpi=150, gridspec_kw={"width_ratios": [1.7, 1]})
    fig.suptitle(t["r_title"], fontsize=15, fontweight="bold")
    m = R["summary"]
    ax = axs[0]
    names = [("tcp1", t["tcp1"], GREY), ("tcp8", t["tcp8"], GREY), ("rdmaw1", t["w1"], PURPLE), ("rdmaw8", t["w8"], PURPLE),
             ("rdmas1", t["s1"], PURPLE), ("nfs_t", t["nfst"], GREY)]
    xs = list(range(len(names) + 1))
    for x, (k, _, col) in zip(xs, names):
        v = m[k]["gbps"]["median"]
        ax.bar(x, v, 0.6, color=col)
        ax.text(x, v, f"{v:.2f}", ha="center", va="bottom", fontsize=12)
    ax.text(xs[-1], 2, t["failed"], ha="center", va="bottom", fontsize=12, color=ORANGE)
    ax.axhline(R["derived"]["sender_cap_gbps"], color=ORANGE, ls="--", lw=1)
    ax.text(xs[-1] + 0.4, R["derived"]["sender_cap_gbps"] + 1.6, t["cap"], ha="right", fontsize=12, color=ORANGE)
    ax.set_xticks(xs, [n for _, n, _ in names] + [t["nfsr"]]); ax.set_ylim(0, 48); ax.set_title(t["ra"], fontsize=14)

    ax = axs[1]
    w = 0.36
    for i, (r_key, t_key, name) in enumerate((("lat_rdma8", "lat_tcp8", t["b8"]), ("lat_rdma4k", "lat_tcp4k", t["b4k"]))):
        rv, tv = m[r_key]["avg_us"]["median"], m[t_key]["avg_us"]["median"]
        ax.bar(i - w / 2, rv, w, color=PURPLE, label=t["rdma"] if i == 0 else None)
        ax.bar(i + w / 2, tv, w, color=GREY, label=t["tcp"] if i == 0 else None)
        ax.text(i - w / 2, rv, f"{rv:.2f}", ha="center", va="bottom", fontsize=12)
        ax.text(i + w / 2, tv, f"{tv:.1f}", ha="center", va="bottom", fontsize=12)
    ax.set_xticks([0, 1], [t["b8"], t["b4k"]]); ax.set_ylim(0, 75); ax.set_title(t["rb"], fontsize=14)
    ax.legend(fontsize=12, loc="upper left")
    for a in axs:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    out = IMG / f"results-rdma-{lang}.png"
    fig.savefig(out); plt.close(fig)
    return out


CHECK = """([w, h]) => {
  const bad = [];
  document.querySelectorAll('img').forEach(i => { if (!i.complete || i.naturalWidth === 0) bad.push('icon missing: ' + i.src); });
  document.querySelectorAll('.card, .head, .pts, .title, .foot, .arrow, .lbl').forEach(e => {
    if (e.scrollHeight > e.clientHeight + 1 || e.scrollWidth > e.clientWidth + 1) bad.push('clipped: ' + e.textContent.trim().slice(0, 60));
    const r = e.getBoundingClientRect();
    if (r.left < 0 || r.top < 0 || r.right > w || r.bottom > h) bad.push('outside: ' + e.textContent.trim().slice(0, 60));
  });
  document.querySelectorAll('[data-k]').forEach(e => { if (!e.textContent.trim() || e.textContent === 'undefined') bad.push('empty: ' + e.dataset.k); });
  return bad; }"""


def topology() -> list[Path]:
    from playwright.sync_api import sync_playwright
    html = ROOT / "tools/figures/topology.html"
    outs, problems = [], {}
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(viewport={"width": 1600, "height": 800}, device_scale_factor=1.5)
        for lang in ("en", "zh"):
            page.goto(html.as_uri() + f"?lang={lang}")
            page.wait_for_load_state("load")
            page.evaluate("document.fonts.ready")
            bad = page.evaluate(CHECK, [1600, 800])
            out = IMG / f"test-topology-{lang}.png"
            page.screenshot(path=str(out))
            outs.append(out)
            if bad:
                problems[out.name] = bad
        browser.close()
    if problems:
        raise SystemExit("figure problems: " + json.dumps(problems, ensure_ascii=False, indent=1))
    return outs


def main() -> int:
    IMG.mkdir(exist_ok=True)
    made = [storage("en"), storage("zh"), rdma("en"), rdma("zh")]
    if "charts" not in sys.argv[1:]:
        made += topology()
    ledger = json.loads((ROOT / "tools/figures/icons/icons-ledger.json").read_text(encoding="utf-8"))
    what = {"results-storage": "chart of data/storage/summary.json: results 2 to 5",
            "results-rdma": "chart of data/rdma/summary.json: result 6",
            "test-topology": "test setup drawn from infra/main.json and infra/vm2.json (tools/figures/topology.html)"}
    old = json.loads((IMG / "SOURCES.json").read_text(encoding="utf-8")) if (IMG / "SOURCES.json").exists() else {"files": {}}
    files = dict(old.get("files", {}))
    for f in made:
        files[f.name] = {"sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "shows": what[f.stem.rsplit("-", 1)[0]]}
    src = {"files": dict(sorted(files.items())), "icons": {"package": ledger["package"]["name"], "page": ledger["package"]["page"],
           "used": [i["source_entry"] for i in ledger["icons"]], "not_in_package": ledger["not_in_package"]}}
    (IMG / "SOURCES.json").write_text(json.dumps(src, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("FIGURES=PASS", ", ".join(f.name for f in made))
    return 0


if __name__ == "__main__":
    sys.exit(main())
