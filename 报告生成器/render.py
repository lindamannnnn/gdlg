# -*- coding: utf-8 -*-
"""
L4 渲染层（模板引擎，零 AI）
奶油便签风（小红书咨询报告审美）：奶油底 #F7F1E8 · 焦糖 #B07D4B · 深咖 #3B322A · 大圆角卡片 · 柔和棕影
字号加大版（正文 14.5px 起，紧凑留白）
输入：L2_analysis.json + L3_copy.json；输出：out/考研规划报告_测试版.html（14 页 A4 单文件）
"""
import json, os, re, sys

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font-family:"PingFang SC","Microsoft YaHei",sans-serif;background:#E7DECE;color:#3B322A}
.serif{font-family:"Noto Serif SC","Songti SC","SimSun",serif}
.page{width:210mm;min-height:297mm;margin:12px auto;background:#F7F1E8;padding:14mm 15mm 13mm;
 page-break-after:always;position:relative;overflow:hidden;border-radius:6px;box-shadow:0 8px 24px rgba(107,79,58,.18)}
.page:last-child{page-break-after:auto}
@page{size:A4;margin:0}
@media print{body{background:#fff}.page{margin:0;box-shadow:none;border-radius:0}}
.phead{position:absolute;top:6mm;left:15mm;right:15mm;display:flex;justify-content:space-between;
 font-size:10.5px;color:#B09B85;letter-spacing:1px;border-bottom:1px solid #E3D6C0;padding-bottom:4px}
.pfoot{position:absolute;bottom:6mm;left:15mm;right:15mm;display:flex;justify-content:space-between;
 font-size:10.5px;color:#B09B85;border-top:1px solid #E3D6C0;padding-top:4px}
.chap{margin:4mm 0 3mm}
.chap-no{display:inline-block;background:#E8DCCB;color:#6B4F3A;font-size:12px;padding:4px 14px;letter-spacing:2px;border-radius:99px}
.chap-title{font-size:28px;color:#3B322A;font-weight:800;margin-top:10px;letter-spacing:1px}
.chap-title::after{content:"";display:block;width:56px;height:4px;background:#B07D4B;border-radius:2px;margin-top:8px}
.chap-sub{font-size:12.5px;color:#B07D4B;margin-top:6px;letter-spacing:1px}
.sec-title{font-size:17px;color:#3B322A;font-weight:800;margin:12px 0 8px;padding:2px 0 2px 12px;border-left:4px solid #B07D4B}
.para{font-size:14.5px;line-height:1.85;margin-bottom:10px;text-align:justify}
.muted{color:#B09B85}
.cover{display:flex;flex-direction:column;justify-content:center}
.cover .t1{font-size:16px;letter-spacing:7px;color:#B07D4B}
.cover .t2{font-size:52px;font-weight:800;margin:18px 0;letter-spacing:4px;color:#3B322A}
.cover .t2::after{content:"";display:block;width:88px;height:6px;background:#B07D4B;border-radius:3px;margin-top:16px}
.cover .t3{font-size:16px;color:#6B4F3A;line-height:2.1}
.dash-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:10px 0}
.dash-card{background:#FFFDF8;border-radius:16px;padding:14px 8px;text-align:center;box-shadow:0 6px 18px rgba(107,79,58,.12)}
.dash-card .v{font-size:27px;font-weight:800;color:#B07D4B;font-family:"Noto Serif SC","Songti SC",serif}
.dash-card .l{font-size:12.5px;color:#3B322A;font-weight:700;margin-top:4px}
.dash-card .s{font-size:11px;color:#B09B85;margin-top:3px}
table.tb{width:100%;border-collapse:collapse;font-size:13.5px;margin:8px 0;background:#FFFDF8;border-radius:12px;overflow:hidden;box-shadow:0 4px 14px rgba(107,79,58,.10)}
table.tb th{background:#E8DCCB;color:#6B4F3A;padding:9px 10px;text-align:left;font-weight:700}
table.tb td{padding:8px 10px;border-bottom:1px solid #EFE5D3}
table.tb tr:nth-child(even) td{background:#FBF6EC}
.tier-h{font-size:15px;font-weight:800;margin:10px 0 8px;padding:6px 14px;color:#FFFDF8;border-radius:10px}
.tier-sprint .tier-h{background:#C08457}.tier-stable .tier-h{background:#B07D4B}.tier-safe .tier-h{background:#8C9A6B}
.pool-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.pool-card{background:#FFFDF8;border-radius:16px;padding:12px 14px;position:relative;box-shadow:0 6px 18px rgba(107,79,58,.12)}
.tier-sprint .pool-card{border-top:4px solid #C08457}
.tier-stable .pool-card{border-top:4px solid #B07D4B}
.tier-safe .pool-card{border-top:4px solid #8C9A6B}
.pool-card .po{font-size:16px;font-weight:800;color:#3B322A}
.pool-card .pn{font-size:12px;color:#8A7A66;margin-top:3px;line-height:1.6}
.pool-card .pm{display:flex;flex-wrap:wrap;gap:5px;margin:7px 0}
.pt{font-size:11px;background:#F3E9DD;color:#6B4F3A;padding:3px 9px;border-radius:99px}
.pt.hot{background:#F7E3D3;color:#C08457;font-weight:700}
.pt.lab{background:#EDEFE2;color:#7C8F5A;font-weight:700}
.pr{font-size:12.5px;color:#6B4F3A;background:#F3E9DD;border-radius:10px;padding:7px 11px;line-height:1.7;margin-top:6px}
.pool-card.uv{border-top:4px dashed #B09B85;background:#FBF6EC;box-shadow:none}
.pool-card.uv .po{color:#8A7A66}
.note{font-size:13px;color:#6B4F3A;background:#F3E9DD;border-radius:12px;padding:9px 13px;line-height:1.8;margin:10px 0}
.warn{font-size:13px;color:#9A4B33;background:#F9E4DC;border-radius:12px;padding:9px 13px;line-height:1.8;margin:10px 0}
.tl-row{display:flex;gap:12px;margin:7px 0;align-items:baseline;background:#FFFDF8;border-radius:10px;padding:8px 12px;box-shadow:0 3px 10px rgba(107,79,58,.08)}
.tl-d{flex:0 0 132px;font-size:13px;font-weight:800;color:#B07D4B}
.tl-t{font-size:13.5px;color:#3B322A;line-height:1.7}
.info-table{width:100%;border-collapse:separate;border-spacing:0;font-size:14px;background:#FFFDF8;border-radius:12px;overflow:hidden;box-shadow:0 4px 14px rgba(107,79,58,.10)}
.info-table td{padding:9px 12px;border-bottom:1px solid #EFE5D3}
.info-table td.k{background:#E8DCCB;color:#6B4F3A;font-weight:700;width:26%}
.toc{font-size:14px;line-height:2.2;column-count:2}
.toc b{color:#B07D4B}
"""


def esc(x):
    return str(x if x is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def para(text):
    """AI 文案 → HTML 段落；①②③ 分行"""
    t = esc(text)
    t = re.sub(r'(①|②|③|④|⑤)', r'<br>\1', t)
    return f'<div class="para">{t}</div>'


def page(no, total, title, body, sub=''):
    return f'''<div class="page">
  <div class="phead"><span>考研全程规划报告</span><span>DATA × AI 生成 · 测试版</span></div>
  <div class="chap"><span class="chap-no">{esc(no)}</span>
    <div class="chap-title serif">{esc(title)}</div>
    <div class="chap-sub">{esc(sub)}</div></div>
  {body}
  <div class="pfoot"><span>数据来自研招网 2027 官方目录 / 教育部国家线 / 历年校线，报考请以院校官方最新公告为准</span>
  <span>第 {total} 页</span></div></div>'''


def parse_school_comments(text):
    """校名@@点评 逐行解析"""
    m = {}
    for line in text.splitlines():
        if '@@' in line:
            k, v = line.split('@@', 1)
            m[k.strip().strip('0123456789.、 ')] = v.strip()
    return m


def main():
    L2 = json.load(open(f'{OUT}/L2_analysis.json', encoding='utf-8'))
    C = json.load(open(f'{OUT}/L3_copy.json', encoding='utf-8'))
    s, dash, pool = L2['student'], L2['dashboard'], L2['pool']
    pos, single, tl = L2['positioning'], L2['single_check'], L2['timeline']
    n26 = dash['national_trend'][-1]
    # 专硕/学硕标签：复用国家线 code_map（专硕 4 位前缀表），不另维护清单
    import examstruct
    _nat = json.load(open(os.path.join(BASE, '..', '数据', '国家线.json'), encoding='utf-8'))
    deg_label = '专硕' if examstruct.is_zs(_nat, s['target_code']) else '学硕'
    comments = {}
    for band in ('冲', '稳', '保'):
        comments.update(parse_school_comments(C['c4'][band]))

    pages = []

    # ── P1 封面 ──
    pages.append(f'''<div class="page cover">
  <div style="padding:0 20mm">
    <div class="t1 serif">KAOYAN PLANNING REPORT</div>
    <div class="t2 serif">考研全程规划报告</div>
    <div class="t3 serif">{esc(s['ug_school'])} · {esc(s['ug_major'])}<br>
      目标：{esc(s['target_name'])}（{s['target_code']}）<br>
      预估总分 {s['est_total']} · 备考周期 {s['period_months']} 个月<br>
      锚定 {tl['exam_label']} 初试 · {tl['exam_year']} 级入学</div>
    <div style="margin-top:22mm;font-size:12.5px;color:#B09B85">测试版 · 仅供产品验证 · 数据截至 2026-12</div>
  </div></div>''')

    # ── P2 信息卡 + 目录 ──
    info_rows = [('姓名', s['name']), ('年级', s['grade']), ('本科院校', f"{s['ug_school']}（{pos['ug_level']}）"),
                 ('本科专业', s['ug_major']), ('目标专业', f"{s['target_name']} {s['target_code']}"),
                 ('目标地区', s['region_pref']),
                 ('目标院校', s.get('target_school') or '留空由 AI 推荐'),
                 ('学硕/专硕倾向', s.get('deg_pref') or '不限'),
                 ('A/B 区偏好', s.get('region_ab') or '不限'),
                 ('基础画像', s['profile']),
                 ('预估总分', '%d（%s）' % (s['est_total'], ' / '.join(
                     '%s %s' % (x['name'].split('/')[-1], x.get('est') if x.get('est') is not None else '—')
                     for x in single['items']) or '—')),
                 ('备考周期', f"{s['period_months']} 个月")]
    toc = ''.join(f'<div><b>{n}</b>　{t}</div>' for n, t in [
        ('第壹章', '考情总览仪表盘'), ('第贰章', '个人定位分析'), ('第叁章', '分数差距分析'),
        ('第肆章', '院校推荐池 · 冲稳保'), ('第伍章', '复试与竞争难度'), ('第陆章', '专业录取全景'),
        ('第柒章', '初试科目全攻略'), ('第捌章', '专业课攻略'), ('第玖章', '全年备考时间轴'),
        ('第拾章', '复试攻略与调剂预案'), ('第拾壹章', '推免可行性评估'), ('第拾贰章', '风险预案'),
        ('第拾叁章', '备考资源推荐'), ('第拾肆章', '结语')])
    pages.append(f'''<div class="page">
  <div class="phead"><span>考研全程规划报告</span><span>学生信息卡</span></div>
  <div class="chap"><span class="chap-no">INFO</span><div class="chap-title serif">学生信息卡</div></div>
  <table class="info-table">{''.join(f'<tr><td class="k">{k}</td><td>{esc(v)}</td></tr>' for k, v in info_rows)}</table>
  <div class="sec-title">报告目录</div><div class="toc">{toc}</div>
  <div class="pfoot"><span>本报告所有数字来自数据库实时计算，AI 仅负责文字转述</span><span>第 2 页</span></div></div>''')

    # ── P3 壹·考情总览 ──
    trend_rows = ''.join(
        f"<tr><td>{t['year']}</td><td>{t['a']}</td><td>{t['a_100']} / {t['a_150']}</td>"
        f"<td>{t['b']}</td><td>{t['b_100']} / {t['b_150']}</td></tr>" for t in dash['national_trend'])
    top5_rows = ''.join(
        f"<tr><td>{i+1}</td><td>{esc(t['school'])}</td><td>{t['seats']} 人</td></tr>"
        for i, t in enumerate(dash['top5']))
    pages.append(page('第壹章', 3, '考情总览仪表盘',
        f'''<div class="dash-grid">
          <div class="dash-card"><div class="v">{dash['school_count']}</div><div class="l">全国招生院校（所）</div><div class="s">2027 研招网目录</div></div>
          <div class="dash-card"><div class="v">{dash['seats_total']:,}</div><div class="l">2027 拟招总数（人）</div><div class="s">专业级口径·不含推免</div></div>
          <div class="dash-card"><div class="v">{n26['a']}</div><div class="l">{n26['year']} 国家线 · A区</div><div class="s">单科 {n26['a_100']}/{n26['a_150']}</div></div>
          <div class="dash-card"><div class="v">{len(dash['exam_subjects'])}</div><div class="l">初试科目（门）</div><div class="s">{' · '.join(esc(x) for x in dash['exam_subjects'])}</div></div>
        </div>
        <div class="sec-title">近年国家线趋势（{esc(s['target_name'])} · {deg_label}）</div>
        <table class="tb"><tr><th>年份</th><th>A区总分</th><th>A区单科(100/150)</th><th>B区总分</th><th>B区单科(100/150)</th></tr>{trend_rows}</table>
        <div class="sec-title">2027 拟招人数 TOP5</div>
        <table class="tb"><tr><th>#</th><th>院校</th><th>拟招人数</th></tr>{top5_rows}</table>
        {para(C['c1'])}''',
        '国家线 2021-2026 / 招生计划 2027 官方目录'))

    # ── P4 贰·个人定位 ──
    pages.append(page('第贰章', 4, '个人定位分析',
        f'''<div class="dash-grid">
          <div class="dash-card"><div class="v" style="font-size:18px">{pos['ug_level']}</div><div class="l">本科层次</div><div class="s">{esc(s['ug_school'])}</div></div>
          <div class="dash-card"><div class="v" style="font-size:18px">{pos['major_match']}</div><div class="l">专业匹配</div><div class="s">{esc(s['ug_major'])} → {esc(s['target_name'])}</div></div>
          <div class="dash-card"><div class="v">+{pos['over_national']}</div><div class="l">超 {n26['year']} 国家线（分）</div><div class="s">预估 {s['est_total']} vs {n26['a']}</div></div>
          <div class="dash-card"><div class="v" style="font-size:18px">{pos['difficulty']}</div><div class="l">难度评级</div><div class="s">综合三维判定</div></div>
        </div>{para(C['c2'])}''',
        '本科层次 × 专业匹配 × 目标难度'))

    # ── P5 叁·分数差距 ──
    gap_rows = ''.join([
        f"<tr><td>{n26['year']} 国家线 · A区</td><td>{n26['a']}</td><td>+{s['est_total']-n26['a']}</td></tr>"]
        + [f"<tr><td>{b}档院校均线（{L2['band_count'][b]} 所）</td><td>{L2['band_avg'][b]}</td>"
           f"<td>{s['est_total']-L2['band_avg'][b]:+.1f}</td></tr>"
           for b in ('保', '稳', '冲') if L2['band_avg'][b] is not None])
    single_rows = ''.join(
        '<tr><td>%s（满分 %d）</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
            esc(it['name']), it['full'],
            it['est'] if it['est'] is not None else '—', it['line'],
            '未填' if it['pass'] is None else (
                '通过' if it['pass'] else '<b style="color:#C08457">贴线风险</b>'))
        for it in single['items'])
    pages.append(page('第叁章', 5, '分数差距分析',
        f'''<div class="sec-title">预估总分 {s['est_total']} 与各参照线对比</div>
        <table class="tb"><tr><th>参照线</th><th>分数</th><th>差距</th></tr>{gap_rows}</table>
        <div class="sec-title">单科过线检测（{n26['year']} A区单科线）</div>
        <table class="tb"><tr><th>科目</th><th>预估</th><th>单科线</th><th>判定</th></tr>{single_rows}</table>
        {para(C['c3'])}
        <div class="note">📌 分数线随试题难度与报考热度逐年波动，建议目标分高出参照线 10-15 分以留安全边际。</div>''',
        'GAP ANALYSIS · 把差距拆解到每一科'))

    # ── P6-7 肆·院校推荐池 ──
    def pool_card(p):
        tags = ''.join(f'<span class="pt">{esc(t)}</span>' for t in p['tags'])
        if p.get('pinned'):
            tags += '<span class="pt hot">🎯 目标院校</span>'
        if p['eval_rate']:
            tags += f'<span class="pt lab">学科评估 {esc(p["eval_rate"])}</span>'
        if p.get('baolu'):
            tags += f'<span class="pt hot">报录比 {esc(p["baolu"]["ratio"])}</span>'
        line26 = p['lines'].get('2026')
        if line26 and 2026 in p.get('suspect_years', []):
            line26s = f'{line26}（与国家线一致·待核实）'
        elif line26:
            line26s = str(line26)
        else:
            line26s = '未公布（执行国家线或未公示）'
        comment = comments.get(p['school'], '')
        c_html = f'<div class="pr">💡 {esc(comment)}</div>' if comment else ''
        # G19 核验附加信息：拟录取最低分 / 复录人数（第三方核验真值年才有）
        g19_line = ''
        g19 = p.get('g19') or {}
        for y in sorted(g19, reverse=True):
            info = g19[y]
            if info.get('admit_min'):
                extra = f" ｜ 复录 {info['retest_cnt']}/{info['admit_cnt']} 人" \
                    if info.get('retest_cnt') and info.get('admit_cnt') else ''
                g19_line = (f'<div class="pn">✅ {y} 已核验：拟录取最低 '
                            f'<b>{info["admit_min"]}</b>{extra}</div>')
                break
        return f'''<div class="pool-card"><div class="po">{esc(p['school'])}</div>
          <div class="pn">{esc(p['prov'])} · {p['region_ab']} · {esc(p['xxfs'])}</div>
          <div class="pm">{tags}</div>
          <div class="pn">近3年均线 <b>{p['avg_line']}</b> ｜ 2026 线 {line26s} ｜ 2027 拟招 {p['seats_2027']} 人</div>
          {g19_line}
          <div class="pn">与你的分差 <b>{p['diff']:+.1f}</b> ｜ 学费 {esc(p['fee_brief']) or '见院校公告'}</div>
          {c_html}</div>'''

    tier_meta = [('冲', 'tier-sprint', '冲 · SPRINT —— 复试线高于你的舒适区，需全力冲刺'),
                 ('稳', 'tier-stable', '稳 · STABLE —— 与你的水平相当，正常发挥即可'),
                 ('保', 'tier-safe', '保 · SAFE —— 你的分数明显高过线，兜底用')]
    tier_html = []
    for band, cls, label in tier_meta:
        cards = ''.join(pool_card(p) for p in pool if p['band'] == band)
        tier_html.append(f'<div class="{cls}"><div class="tier-h">{label}（{L2["band_count"][band]} 所）</div>'
                         f'<div class="pool-grid">{cards}</div></div>')
    half = len(tier_html)  # 三章内容分两页：冲+稳一页，保一页
    pages.append(page('第肆章', 6, '院校推荐池 · 冲稳保三档',
        tier_html[0] + tier_html[1],
        '基于 2023-2026 真实复试线与 2027 招生计划'))
    # 待核实组：数据源记录线与当年国家线完全一致，无法确认真实院线，隔离展示、不作保底依据
    uv = L2.get('unverified', [])
    uv_html = ''
    if uv:
        uv_cards = ''
        for p in uv:
            tags = ''.join(f'<span class="pt">{esc(t)}</span>' for t in p['tags'])
            if p['eval_rate']:
                tags += f'<span class="pt lab">学科评估 {esc(p["eval_rate"])}</span>'
            uv_cards += f'''<div class="pool-card uv"><div class="po">{esc(p['school'])}</div>
              <div class="pn">{esc(p['prov'])} · {p['region_ab']} · {esc(p['xxfs'])}</div>
              <div class="pm">{tags}</div>
              <div class="pn">数据源记录线 <b>{p['avg_line']}</b>（各年与当年国家线完全一致，真实性待核实）</div>
              <div class="pn">2027 拟招 {p['seats_2027']} 人 ｜ 学费 {esc(p['fee_brief']) or '见院校公告'}</div></div>'''
        uv_html = (f'<div class="tier-h" style="background:#B09B85">⚠️ 待核实组 —— 记录线贴国家线，未纳入冲稳保分档'
                   f'（共 {L2["unverified_total"]} 所，展示 {len(uv)} 所）</div>'
                   f'<div class="pool-grid">{uv_cards}</div>')
    filter_bits = []
    if L2.get('region_ab') in ('A区', 'B区'):
        filter_bits.append(f"推荐池已按 {L2['region_ab']} 偏好过滤（目标院校置顶不受此限）")
    if L2.get('deg_note'):
        filter_bits.append(L2['deg_note'])
    filter_html = f'<div class="note">🔎 {"；".join(filter_bits)}</div>' if filter_bits else ''
    pages.append(page('第肆章 · 续', 7, '保档院校与使用说明',
        tier_html[2] + uv_html + filter_html +
        f'''<div class="note">📌 选池规则：按你的预估分 {s['est_total']} 居中取样，稳+保共 {L2['band_count']['稳']+L2['band_count']['保']} 所（占 2/3 以上），
        其中预估分可达 {L2['reachable']} 所；广东院校优先排列。报录比仅部分院校公示，未公示的不做虚构。</div>'''
        '''<div class="warn">⚠️ 待核实组说明：数据源对部分院校只记录了「执行国家线」，无法确认其真实院线——
        热门院校的实际院线往往远高于国家线（已核实案例：华南师范大学 2025 年真实院线 223 分，数据源记录为 194 分国家线）。
        该组院校核实前不作为保底依据，报考请务必以其研招网官方复试公告为准。</div>''',
        '保档兜底 + 选池规则 + 待核实组说明'))

    # ── P8 伍·复试与竞争难度 ──
    bl_rows = ''.join(
        f"<tr><td>{esc(p['school'])}</td><td>{p['baolu']['ratio']}</td><td>{p['baolu']['apply']}</td>"
        f"<td>{p['baolu']['admit']}</td><td>{p['baolu']['year']}</td></tr>"
        for p in pool if p.get('baolu'))
    bl_table = (f'<table class="tb"><tr><th>院校</th><th>报录比</th><th>报考人数</th><th>录取人数</th><th>数据年份</th></tr>{bl_rows}</table>'
                if bl_rows else '')
    pages.append(page('第伍章', 8, '复试与竞争难度分析',
        (f'<div class="sec-title">池内院校报录比（仅列有官方公示的）</div>{bl_table}' if bl_table else '') +
        para(C['c5']) +
        '<div class="warn">⚠️ 复录比（复试人数 ÷ 录取人数）多数院校未公开，本报告只展示有官方公示来源的数据；'
        '未公示院校请以其研招网复试细则为准。</div>',
        'RETEST · 只展示有官方公示来源的数据'))

    # ── P9 陆·专业全景 ──
    lines_all = [p['avg_line'] for p in pool]
    pages.append(page('第陆章', 9, f"{s['target_name']} · 录取全景",
        f'''<div class="dash-grid">
          <div class="dash-card"><div class="v">{dash['school_count']}</div><div class="l">招生院校（所）</div><div class="s">2027 目录</div></div>
          <div class="dash-card"><div class="v">{dash['seats_total']:,}</div><div class="l">拟招总数（人）</div><div class="s">不含推免</div></div>
          <div class="dash-card"><div class="v">{min(lines_all):.0f}~{max(lines_all):.0f}</div><div class="l">池内均线区间（分）</div><div class="s">冲稳保 18 所</div></div>
          <div class="dash-card"><div class="v">{L2['elig_count']}</div><div class="l">有历年线的院校（所）</div><div class="s">可参与分档</div></div>
        </div>{para(C['c6'])}''',
        'MAJOR LANDSCAPE · 门槛差异与规模分布'))

    # ── P10 柒+捌 ──
    subj_title = ' + '.join(esc(x) for x in dash['exam_subjects']) or '见院校目录'
    subj_foot = ' · '.join('%s %d 分' % (x['name'], x['full']) for x in dash['exam_struct']['subjects'])
    pages.append(page('第柒章 · 第捌章', 10, '初试科目与专业课攻略',
        f'<div class="sec-title">初试科目全攻略（{subj_title}）</div>{para(C["c7"])}'
        f'<div class="sec-title">专业课攻略</div>{para(C["c8"])}',
        f'{subj_foot} · 满分 {dash["exam_struct"]["full_total"]}'))

    # ── P11 玖·时间轴 ──
    prep_rows = ''.join(f'<div class="tl-row"><div class="tl-d">{esc(a)}</div><div class="tl-t">{esc(b)}</div></div>'
                        for a, b in tl['prep'])
    anchor_rows = ''.join(f'<div class="tl-row"><div class="tl-d">{esc(a)}</div><div class="tl-t">{esc(b)}</div></div>'
                          for a, b in tl['anchor'])
    pages.append(page('第玖章', 11, '全年备考时间轴',
        f'<div class="sec-title">备考阶段（{s["period_months"]} 个月）</div>{prep_rows}'
        f'<div class="sec-title">关键节点日历（{tl["exam_year"]} 级入学）</div>{anchor_rows}{para(C["c9"])}',
        f'锚定 {tl["exam_label"]} 初试'))

    # ── P12 拾+拾壹 ──
    pages.append(page('第拾章 · 第拾壹章', 12, '复试攻略 · 调剂预案 · 推免评估',
        f'<div class="sec-title">复试攻略与调剂预案</div>{para(C["c10"])}'
        f'<div class="sec-title">推免可行性评估</div>{para(C["c11"])}',
        '复试四模块 + 调剂时间窗 + 推免资格判定'))

    # ── P13 拾贰+拾叁 ──
    pages.append(page('第拾贰章 · 第拾叁章', 13, '风险预案与备考资源',
        f'<div class="sec-title">风险预案 · 双轨规划</div>{para(C["c12"])}'
        f'<div class="sec-title">备考资源推荐（官方渠道）</div>{para(C["c13"])}',
        '单科风险对冲 + 双轨兜底 + 合规资源清单'))

    # ── P14 结语 ──
    pages.append(page('第拾肆章', 14, '结语',
        f'<div style="margin-top:20mm">{para(C["c14"])}</div>'
        f'<div style="margin-top:24mm;font-size:12px;color:#B09B85;line-height:2">'
        '本报告为产品测试版：数字来自研招网 2027 官方目录、教育部历年国家线、历年院校复试线数据库；'
        '文字由 AI 在数字约束下生成，并经数字回放校验。报考请以院校官方最新公告为准。</div>',
        '规划师寄语'))

    html = f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>考研全程规划报告 · {esc(s["name"])} · 测试版</title><style>{CSS}</style></head>
<body>{''.join(pages)}</body></html>'''
    out = f'{OUT}/考研规划报告_测试版.html'
    open(out, 'w', encoding='utf-8').write(html)
    print(f'已生成: {out} ({len(html)//1024}KB, {len(pages)} 页)')


if __name__ == '__main__':
    main()
