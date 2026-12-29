"""离线复核 ArkCoach Focus 第 262 轮原始包。只读，不执行其中的模型。"""
import argparse
import hashlib
import io
import json
import pickletools
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "ArkCoach-Focus-262.zip"
DIGEST = "50d4911d3782485efe7d0b672acab0c7411e707c4db2333d3ade5d495eb77504"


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
        require(ops[key + 2][1] == 261, "检查点不是第 262 轮（索引从 0 开始）")


def verify(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    require(h.hexdigest() == DIGEST, "SHA-256 不一致，请下载原始附件")
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "ZIP 校验失败")
        require(z.read("arkcoach.json") == (ROOT / "models/round-262.json").read_bytes()
                .replace(b"\r\n", b"\n"), "元数据不一致")
        info = json.loads(z.read("arkcoach.json"))
        for band in info["updates"]:
            check_state(z.read(f"coop/{band}/state.pt"))
            require(z.getinfo(f"coop/{band}_cur").file_size > 0, "推理权重缺失")
            json.loads(z.read(f"coop/{band}_cur.json"))
        rows = [json.loads(s) for s in z.read("coop/duo.jsonl").splitlines()]
    require(len(rows) == info["iteration"] == 262, "日志轮数异常")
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
    require(len(games) == info["training_matches"] == 1048, "局数异常")
    require(len(special) == 480 and all("band_bonus" in g["alpha_bands"] for g in special),
            "新增组合与复奏配对异常")
    import csv
    with zipfile.ZipFile(path) as z:
        table = list(csv.DictReader(io.StringIO(z.read("stacks.csv").decode("utf-8-sig"))))
    require(len(table) == info["focus_games"] == 196, "专项局数不符")
    seats = {"band_mess":"昆图斯", "band_protect":"献身护卫"}
    for j, line in enumerate(table):
        i, k = divmod(j, 4)
        rec = rows[213+i]
        g = rec["roll"][k]
        require(set(rec["updated"]) == set(seats), "训练席位错误")
        require(int(line["轮次"]) == i+214 and int(line["种子"]) == g["seed"]
                == 84130000+10000*i+k, "种子或轮次不一致")
        require(g["clear"] and g["win"] and line["已更新模型"] == "1", "战果异常")
        for b, label in seats.items():
            st = g["stacks"][b]
            require(st["total"] == sum(t[2] for t in st["bonds"]) == int(line[label+"终局总层数"]), "层数不符")
            for r in range(1,16):
                saved = line[f"{label}R{r}备战总层数"]
                require((int(saved) if saved else None) == st["by_round"].get(str(r)), "逐回合记录不符")
    print("验证通过，262 轮 / 1048 局 / 6 份检查点。专项 196 局均为旧奖励。")
    for label in seats.values():
        layers = [int(r[label+"终局总层数"]) for r in table]
        print(label, "均层", round(sum(layers)/len(layers),2), "最高", max(layers))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, nargs="?", default=ROOT / "models" / NAME)
    verify(parser.parse_args().archive)
