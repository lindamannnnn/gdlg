-- db: qing
-- 说明: 给 baolu_ratio 加两个常用查询索引（按学校查、按专业代码查），纯增量、幂等。
-- 验证: SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_baolu%';
CREATE INDEX IF NOT EXISTS idx_baolu_school ON baolu_ratio(school, ky_year);
CREATE INDEX IF NOT EXISTS idx_baolu_code   ON baolu_ratio(code, ky_year);
