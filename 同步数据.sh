#!/usr/bin/env bash
# 同步数据.sh —— 从服务器拉取最新数据快照到本地（覆盖本地 数据/ 目录）
# 用法（Git Bash 里跑）: bash 同步数据.sh
# 前提：维护者已把你的 SSH 公钥加到服务器；或你把下面 KEY 指向维护者给的私钥文件。
set -e
SERVER="root@101.133.139.175"
KEY="$HOME/.ssh/id_ed25519_ekko"   # 协作者改成自己的私钥路径
DIR="$(cd "$(dirname "$0")" && pwd)"

echo "== 1/2 从服务器打包最新数据（约 1.7G，几分钟）..."
ssh -i "$KEY" "$SERVER" "cd /opt/kaoyan && tar czf - --exclude=数据/_备份 数据 .deepseek_key" > "$DIR/_数据包_临时.tgz"

echo "== 2/2 解压覆盖本地 数据/ ..."
tar xzf "$DIR/_数据包_临时.tgz" -C "$DIR"
rm -f "$DIR/_数据包_临时.tgz"

echo "完成。本地 数据/ 已与服务器一致。"
echo "注意：包里的 数据/AI模型.js 和 .deepseek_key 含密钥，别提交进 git（.gitignore 已排除）。"
