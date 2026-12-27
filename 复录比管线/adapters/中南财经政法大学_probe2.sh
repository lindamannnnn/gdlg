#!/bin/bash
cd "g:/会计考研工作台交付包/考研工作台/复录比管线"
OUT=输出/中南财经政法大学/links2.jsonl
: > "$OUT"
URLS=(
 "马克思主义学院|https://mkszyxy.zuel.edu.cn/2026/0331/c1725a426071/page.htm"
 "哲学院|https://zxy.zuel.edu.cn/2026/0401/c4567a426138/page.htm"
 "经济学院_名单2|https://jjxy.zuel.edu.cn/2026/0408/c2744a426695/page.htm"
 "经济学院_名单3|https://jjxy.zuel.edu.cn/2026/0413/c2744a427030/page.htm"
 "经济学院_名单4|https://jjxy.zuel.edu.cn/2026/0423/c2744a427998/page.htm"
 "财政税务_名单2|https://csxy.zuel.edu.cn/2026/0407/c7103a426690/page.htm"
 "金融_非全调剂|https://finance.zuel.edu.cn/2026/0402/c1150a426259/page.htm"
 "经济贸易_名单2|https://jmxy.zuel.edu.cn/2026/0401/c17904a426201/page.htm"
 "经济贸易_名单3|https://jmxy.zuel.edu.cn/2026/0408/c17786a426693/page.htm"
 "法学院_名单2|https://law.zuel.edu.cn/2026/0408/c16281a426718/page.htm"
 "知识产权|https://ipschool.zuel.edu.cn/2026/0331/c17084a426040/page.htm"
 "法与经济|https://fyjjxy.zuel.edu.cn/2026/0401/c8081a426203/page.htm"
 "MBA名单|https://mba.zuel.edu.cn/2026/0323/c2545a425218/page.htm"
 "MBA调剂|https://mba.zuel.edu.cn/2026/0327/c2545a425779/page.htm"
 "会计_名单2补录|https://kjxy.zuel.edu.cn/2026/0409/c15661a426780/page.htm"
 "会计_非全调剂|https://kjxy.zuel.edu.cn/2026/0331/c15661a426016/page.htm"
 "公管_不含MPA|https://ggglxy.zuel.edu.cn/2026/0401/c1000a426185/page.htm"
 "MPA名单1|https://mpa.zuel.edu.cn/2026/0401/c1014a426192/page.htm"
 "外国语_非全调剂|https://wgyxy.zuel.edu.cn/2026/0401/c10336a426214/page.htm"
 "新闻_名单1|https://xwcb.zuel.edu.cn/2026/0402/c6951a426276/page.htm"
 "统数_名单1|https://tsxy.zuel.edu.cn/2026/0331/c4801a426041/page.htm"
 "统数_名单2|https://tsxy.zuel.edu.cn/2026/0408/c4801a426700/page.htm"
 "统数_名单3|https://tsxy.zuel.edu.cn/2026/0409/c4801a426808/page.htm"
 "国际法学|https://sil.zuel.edu.cn/2026/0401/c17137a426221/page.htm"
)
EVAL='JSON.stringify(Array.from(document.querySelectorAll("a")).map(a=>({t:(a.textContent||"").trim(),h:a.getAttribute("href")})).filter(x=>x.h&&/upload|local|vsb|pdf|doc|xls/i.test(x.h)&&!/tpl|css|js|favicon/i.test(x.h)))'
for item in "${URLS[@]}"; do
  name="${item%%|*}"; url="${item#*|}"
  playwright-cli goto "$url" >/dev/null 2>&1
  sleep 2
  res=$(playwright-cli eval "$EVAL" 2>/dev/null | grep -o '\[.*\]' | head -1)
  echo "{\"page\": \"$name\", \"url\": \"$url\", \"links\": ${res:-[]}}" >> "$OUT"
  echo "done $name"
done
playwright-cli close >/dev/null 2>&1
echo ALL_DONE
