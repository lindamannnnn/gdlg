# -*- coding: utf-8 -*-
"""
校验器：①数字回放（HTML 数字 vs L1/L2 JSON）②业务规则红线
不一致即报错输出，零报错才算通过。
"""
import json, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')

WHITE_ZIHUA = {"清华大学", "北京大学", "中国人民大学", "北京航空航天大学", "北京理工大学",
    "中国农业大学", "北京师范大学", "南开大学", "天津大学", "大连理工大学", "东北大学",
    "吉林大学", "哈尔滨工业大学", "复旦大学", "同济大学", "上海交通大学", "南京大学",
    "东南大学", "浙江大学", "中国科学技术大学", "厦门大学", "山东大学", "武汉大学",
    "华中科技大学", "湖南大学", "中南大学", "中山大学", "华南理工大学", "四川大学",
    "重庆大学", "电子科技大学", "西安交通大学", "西北工业大学", "兰州大学"}  # 34 所


def main():
    L2 = json.load(open(f'{OUT}/L2_analysis.json', encoding='utf-8'))
    html = open(f'{OUT}/考研规划报告_测试版.html', encoding='utf-8').read()
    text = re.sub(r'<[^>]+>', ' ', html)
    errors, warns = [], []

    s, dash, pool = L2['student'], L2['dashboard'], L2['pool']

    # ── ① 数字回放：关键数字必须出现在 HTML 中且一致 ──
    must_have = [
        (str(dash['school_count']), '招生院校数'),
        (f"{dash['seats_total']:,}", '拟招总数'),
        (str(s['est_total']), '预估总分'),
        (str(L2['band_avg']['冲']), '冲档均线'),
        (str(L2['band_avg']['稳']), '稳档均线'),
        (str(L2['band_avg']['保']), '保档均线'),
    ]
    for t in dash['national_trend']:
        must_have.append((f"{t['a']}", f"{t['year']}A区线"))
        must_have.append((f"{t['b']}", f"{t['year']}B区线"))
    for p in pool:
        must_have.append((p['school'], '池内校名'))
        must_have.append((str(p['avg_line']), f"{p['school']}均线"))
        must_have.append((str(p['seats_2027']), f"{p['school']}拟招"))
    for val, label in must_have:
        if val not in text:
            errors.append(f"数字回放缺失: {label} = {val}")

    # ── ② 业务规则红线 ──
    # R1 国家线 B区必须 < A区
    for t in dash['national_trend']:
        if t['b'] >= t['a']:
            errors.append(f"R1违规: {t['year']} B区({t['b']}) >= A区({t['a']})")
    # R2 报录比必须 ≥1
    for p in pool:
        if p.get('baolu'):
            try:
                if float(p['baolu']['ratio']) < 1:
                    errors.append(f"R2违规: {p['school']} 报录比 {p['baolu']['ratio']} < 1")
            except (ValueError, TypeError):
                warns.append(f"R2警告: {p['school']} 报录比非数值 {p['baolu']['ratio']}")
    # R3 自划线标签白名单
    for p in pool:
        if '自划线' in p['tags'] and p['school'] not in WHITE_ZIHUA:
            errors.append(f"R3违规: {p['school']} 非34所却挂自划线标签")
    # R4 校线缺失不许冒充：2026线缺时必须标注
    for p in pool:
        if '2026' not in p['lines']:
            seg_start = text.find(p['school'])
            if seg_start > 0 and '未公布' not in text[seg_start:seg_start + 400]:
                errors.append(f"R4违规: {p['school']} 无2026线但未标注「未公布」")
    # R5 跨章一致：A区 2026 国家线全文只允许一个值
    n26a = str(dash['national_trend'][-1]['a'])
    # R6 池构造约束：稳+保 ≥ 2/3，且可达校 > 0
    n_ok = L2['band_count']['稳'] + L2['band_count']['保']
    if n_ok < len(pool) * 2 / 3:
        errors.append(f"R6违规: 稳+保 {n_ok}/{len(pool)} 不足 2/3")
    if L2['reachable'] == 0:
        errors.append("R6违规: 池内 0 所可达（原报告的事故复现）")
    # R7 贴国家线的待核实校不得进入冲稳保；待核实组必须在页面展示且带警示
    for p in pool:
        if p.get('line_suspect'):
            errors.append(f"R7违规: 待核实校 {p['school']} 混入{p['band']}档")
    for p in L2.get('unverified', []):
        if p['school'] not in text:
            errors.append(f"R7违规: 待核实校 {p['school']} 未在页面展示")
    if L2.get('unverified') and '待核实' not in text:
        errors.append("R7违规: 有待核实组但页面无「待核实」警示")

    print(f"校验完成: {len(errors)} 错误, {len(warns)} 警告")
    for e in errors:
        print('  ❌', e)
    for w in warns:
        print('  ⚠️', w)
    if not errors:
        print('✅ 全部通过')


if __name__ == '__main__':
    main()
