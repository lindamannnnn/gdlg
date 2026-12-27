#!/bin/bash
# 中南财经政法大学：逐学院公示页 playwright 提取附件链接
cd "g:/会计考研工作台交付包/考研工作台/复录比管线"
OUT=输出/中南财经政法大学/links.jsonl
mkdir -p 输出/中南财经政法大学
: > "$OUT"
declare -A PAGES=(
 [法学院]="https://law.zuel.edu.cn/2026/0401/c17048a426238/page.htm"
 [公管学硕]="https://ggglxy.zuel.edu.cn/2026/0401/c11203a426243/page.htm"
 [公管MPA补录]="https://mpa.zuel.edu.cn/2026/0409/c1014a426810/page.htm"
 [工商管理]="https://gsxy.zuel.edu.cn/2026/0401/c8384a426204/page.htm"
 [MBA非全]="https://mba.zuel.edu.cn/2026/0323/c7966a425218/page.htm"
 [信息工程]="https://xagx.zuel.edu.cn/2026/0331/c3402a426031/page.htm"
 [经济学院]="https://jjxy.zuel.edu.cn/2026/0331/c2744a426053/page.htm"
 [经济贸易]="http://jmxy.zuel.edu.cn/2026/0401/c17904a426150/page.htm"
 [会计学院]="https://kjxy.zuel.edu.cn/2026/0331/c15661a426061/page.htm"
 [会计补录]="https://kjxy.zuel.edu.cn/2026/0409/c15661a426780/page.htm"
 [刑事司法]="https://cjs.zuel.edu.cn/2026/0401/c17544a426226/page.htm"
 [文澜学院]="https://wls.zuel.edu.cn/2026/0401/c3770a426229/page.htm"
 [外国语]="https://wgyxy.zuel.edu.cn/_t783/2026/0331/c10336a426089/page.htm"
 [外国语调剂]="https://wgyxy.zuel.edu.cn/_t783/2026/0410/c10336a426886/pagem.htm"
 [国际法学]="https://sil.zuel.edu.cn/2026/0401/c17137a426221/page.htm"
 [纪检监察]="https://jjjcxy.zuel.edu.cn/2026/0402/c13954a426326/page.htm"
 [财政税务拟录取]="https://csxy.zuel.edu.cn/2026/0330/c7103a425948/page.htm"
 [财政税务细则]="https://csxy.zuel.edu.cn/2026/0320/c7103a425021/page.htm"
 [统数补录三]="https://tsxy.zuel.edu.cn/_t409/2026/0420/c4801a427660/page.htm"
 [新闻补录]="https://xwcb.zuel.edu.cn/2026/0408/c6951a426716/page.htm"
)
EVAL='JSON.stringify(Array.from(document.querySelectorAll("a")).map(a=>({t:(a.textContent||"").trim(),h:a.href})).filter(x=>x.h&&/pdf|xls|doc/i.test(x.h)))'
for name in "${!PAGES[@]}"; do
  url="${PAGES[$name]}"
  playwright-cli goto "$url" >/dev/null 2>&1
  sleep 2
  res=$(playwright-cli eval "$EVAL" 2>/dev/null | sed -n 's/^### Result$//;{/^\s*$/d;p}' | grep -o '\[.*\]' | head -1)
  echo "{\"page\": \"$name\", \"url\": \"$url\", \"links\": ${res:-[]}}" >> "$OUT"
  echo "done $name"
done
playwright-cli close >/dev/null 2>&1
echo ALL_DONE
