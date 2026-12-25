# -*- coding: utf-8 -*-
"""迁移执行器：按编号顺序执行 migrations/ 里未跑过的脚本。
用法: python3 迁移_应用.py          # 执行所有未跑的迁移
     python3 迁移_应用.py --dry    # 只列出将执行哪些，不真跑
行为: ① 执行前自动备份 数据/*.sqlite 到 数据/_备份/<时间戳>/
     ② .sql 按第一行 `-- db: xxx` 找目标库执行；.py 用 python 子进程跑（cwd=项目根）
     ③ 已执行记录存 migrations/_applied.json（本地文件，不进 git）
"""
import json, os, re, shutil, sqlite3, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))
MIG = os.path.join(ROOT, "migrations")
DATA = os.path.join(ROOT, "数据")
APPLIED = os.path.join(MIG, "_applied.json")
DRY = "--dry" in sys.argv

def load_applied():
    if os.path.exists(APPLIED):
        return set(json.load(open(APPLIED, encoding="utf-8")))
    return set()

def save_applied(s):
    json.dump(sorted(s), open(APPLIED, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def backup():
    ts = time.strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(DATA, "_备份", ts)
    os.makedirs(dst, exist_ok=True)
    n = 0
    for f in os.listdir(DATA):
        if f.endswith(".sqlite"):
            shutil.copy2(os.path.join(DATA, f), os.path.join(dst, f)); n += 1
    print(f"[备份] {n} 个 sqlite → 数据/_备份/{ts}/")

def run_sql(path):
    txt = open(path, encoding="utf-8").read()
    m = re.match(r"\s*--\s*db:\s*(\w+)", txt)
    if not m:
        raise RuntimeError("第一行必须写 -- db: <库名>")
    db = os.path.join(DATA, m.group(1) + ".sqlite")
    if not os.path.exists(db):
        raise RuntimeError(f"目标库不存在: {db}")
    con = sqlite3.connect(db)
    try:
        con.executescript(txt); con.commit()
    finally:
        con.close()

def main():
    scripts = sorted(f for f in os.listdir(MIG)
                     if re.match(r"\d{4}_.+\.(sql|py)$", f))
    applied = load_applied()
    todo = [f for f in scripts if f not in applied]
    if not todo:
        print("没有待执行的迁移。"); return
    print("待执行:", *todo, sep="\n  ")
    if DRY:
        print("--dry 模式，未执行。"); return
    backup()
    for f in todo:
        p = os.path.join(MIG, f)
        print(f"[执行] {f} ...", flush=True)
        if f.endswith(".sql"):
            run_sql(p)
        else:
            subprocess.run([sys.executable, p], cwd=ROOT, check=True)
        applied.add(f); save_applied(applied)
        print(f"[完成] {f}")
    print(f"全部完成，本次执行 {len(todo)} 个。")

if __name__ == "__main__":
    main()
