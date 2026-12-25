#!/usr/bin/env bash
# 部署到服务器.sh —— 维护者专用：把本地最新代码同步到阿里云并重启服务
# 用法（Git Bash）: bash 部署到服务器.sh
# 时机：PR 合并进 main、且本地 git pull 到最新之后执行。
# 注意：只同步代码，绝不动服务器上的 数据/ 和密钥；数据库改动由第 2 步的迁移完成。
set -e
SERVER="root@101.133.139.175"
KEY="$HOME/.ssh/id_ed25519_ekko"
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "== 1/3 同步代码到服务器（不含数据/密钥/tests）..."
tar czf - \
  --exclude=.git --exclude=数据 --exclude=tests --exclude=__pycache__ \
  --exclude=.deepseek_key --exclude="*_cookie*" --exclude="yzw_auth*.json" \
  --exclude=qing_auth.json --exclude=2025考研复试分数线 \
  --exclude=历年考研复试分数线 --exclude=全国择校择专业数据库 \
  --exclude=开源素材 --exclude=启动学习台_联网AI.bat --exclude=启动服务_静默.vbs \
  . | ssh -i "$KEY" "$SERVER" "tar xzf - -C /opt/kaoyan"

echo "== 2/3 在服务器执行未跑的数据库迁移（自动备份）..."
ssh -i "$KEY" "$SERVER" "cd /opt/kaoyan && python3 迁移_应用.py"

echo "== 3/3 重启服务并健康检查..."
ssh -i "$KEY" "$SERVER" "systemctl restart kaoyan && sleep 2 && curl -s http://127.0.0.1:8766/api/health"

echo
echo "部署完成。线上验证: curl -H 'Host: kaoyan.ekkosys.cn' http://101.133.139.175/api/health"
