## 改了什么
（一句话：类型 + 内容，例如「新增: 报告第伍章展示报录比列」）

## 怎么验证的
- [ ] `python AI代理.py` 起服务，`/api/health` 返回 ok:true
- [ ] 涉及接口改动：`/api/yzw/meta`、`/api/fenshu/meta` 正常
- [ ] 涉及 AI代理.py / 报告生成器/：`python tests/round12/regression_round12.py` 通过
- [ ] 涉及页面：浏览器实际打开点过（贴截图）

## 是否涉及数据库改动
- [ ] 否
- [ ] 是 → 迁移脚本编号 `migrations/____`，本地已 `--dry` + 真跑 + SQL 验证（贴结果）

## 影响面
（改了这个模块，会影响哪些页面/接口/人）
