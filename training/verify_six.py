"""离线复核 ArkCoach Six 第 213 轮原始包。只读，不执行其中的模型。"""
import argparse
import hashlib
import io
import json
import pickletools
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "ArkCoach-Six-results-20261228-2100-JST.zip"
DIGEST = "fa77c54169cd020f367a4aef6d7dd8d0d2fb16576614db1da9a4f6d7f507f68b"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_state(data):
    # 仅查看 PyTorch 容器的元数据，不反序列化 pickle。
    with zipfile.ZipFile(io.BytesIO(data)) as files:
        require(files.testzip() is None, "检查点 CRC 异常")
        raw = files.read(next(n for n in files.namelist() if n.endswith("/data.pkl")))
        ops = list(pickletools.genops(raw))
        key = next(i for i, (_, arg, _) in enumerate(ops) if arg == "iter")
        require(ops[key + 2][1] == 212, "检查点不是第 213 轮（索引从 0 开始）")


def verify(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    require(h.hexdigest() == DIGEST, "SHA-256 不一致，请下载原始附件")
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "ZIP 校验失败")
        require(z.read("arkcoach.json") == (ROOT / "models/round-213.json").read_bytes()
                .replace(b"\r\n", b"\n"), "元数据不一致")
        info = json.loads(z.read("arkcoach.json"))
        for band in info["updates"]:
            check_state(z.read(f"coop/{band}/state.pt"))
            require(z.getinfo(f"coop/{band}_cur").file_size > 0, "推理权重缺失")
            json.loads(z.read(f"coop/{band}_cur.json"))
        rows = [json.loads(s) for s in z.read("coop/duo.jsonl").splitlines()]
    require(len(rows) == info["iteration"] == 213, "日志轮数异常")
    updates = Counter()
    for i, row in enumerate(rows):
        require(row["it"] == i and len(row["roll"]) == 4, f"第 {i+1} 轮不完整")
        require(row["teacher_hash"] == rows[0]["teacher_hash"], "教师网络发生变化")
        require(len(set(row["updated"])) == 2, "更新数异常")
        if i:
            changed = {b for b, value in row["student_hash"].items()
                       if rows[i-1]["student_hash"][b] != value}
            require(changed == set(row["updated"]), "更新记录不一致")
        updates.update(row["updated"])
    require(len(updates) == 6 and dict(updates) == info["updates"], "各网络更新数异常")
    games = [g for r in rows for g in r["roll"]]
    special = [g for g in games if "uses" in g]
    require(len(games) == info["training_matches"] == 852, "局数异常")
    require(len(special) == 284 and all("band_bonus" in g["alpha_bands"] for g in special),
            "新增组合与复奏配对异常")
    # 普通交叉评估与昆图斯独立对照使用不同样本。
    window = [g for r in rows for g in r.get("eval", [])][-48:]
    rate = lambda k: sum(g[k] for g in window) / len(window)
    stats = dict(pairs=len(window)//2, ratio=round(rate("ark")/rate("alpha"), 5),
                 r14=rate("win"), hidden=rate("clear"))
    require(stats == info["last_cross"], "交叉评估与快照不一致")
    print("验证通过，213 轮 / 852 局 / 6 份检查点，新增组合 284 局")
    print("普通交叉评估", stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", default=ROOT / "models" / NAME)
    verify(parser.parse_args().archive)
