# -*- coding: utf-8 -*-
"""
L3 文案层（DeepSeek）
输入：L2_analysis.json；输出：out/L3_copy.json（每章一段文字）
铁律写进每条提示词：禁止编造任何数字，只能引用输入 JSON 里的数字；
合规红线：不出现「保过/押中率/命题组/官方合作」；资源推荐只指路官方渠道。
"""
import json, os, ssl, sys, time, urllib.request

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
KEY = open(os.path.join(BASE, '..', '.deepseek_key'), encoding='utf-8').read().strip()
CTX = ssl.create_default_context()

SYS = (
    "你是考研规划师，正在为一位学生撰写《考研全程规划报告》的章节内容。"
    "【铁律】你输出的每一个数字都必须来自我给你的 JSON 数据，绝对禁止编造、推测、四舍五入任何数字；"
    "JSON 里没有的数据就不许提数字，只能用定性描述。"
    "【合规】禁止出现「保过」「押中」「命题组」「内部」等违规词；推荐资源只指向官方渠道。"
    "【风格】专业、克制、直接，像给学生的书面建议；中文输出；不要标题、不要 markdown 符号，"
    "直接给段落正文；需要分点时用「①②③」。"
)


def ask(user, retry=3):
    payload = {"model": "deepseek-chat", "messages": [
        {"role": "system", "content": SYS},
        {"role": "user", "content": user}], "temperature": 0.4, "max_tokens": 1200}
    for i in range(retry):
        try:
            req = urllib.request.Request(
                "https://api.deepseek.com/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
            d = json.loads(urllib.request.urlopen(req, context=CTX, timeout=90).read().decode())
            return d["choices"][0]["message"]["content"].strip()
        except Exception as e:
            if i == retry - 1:
                return f"[文案生成失败: {e}]"
            time.sleep(3 * (i + 1))


def main():
    L2 = json.load(open(f'{OUT}/L2_analysis.json', encoding='utf-8'))
    s, dash, pool = L2['student'], L2['dashboard'], L2['pool']
    pos, single, tl = L2['positioning'], L2['single_check'], L2['timeline']
    copy = {}

    # 单科结构与贴线科目（全专业通用，替代原管综硬编码）
    nlast = dash['national_trend'][-1]
    single_brief = [{'科目': it['name'], '满分': it['full'], '预估': it['est'],
                     '单科线': it['line'], '判定': '过线' if it['pass'] else '贴线风险'}
                    for it in single['items']]
    subj_brief = [{'科目': x['name'], '满分': x['full']} for x in dash['exam_struct']['subjects']]

    # 壹·考情总览
    copy['c1'] = ask(f"""写「考情总览」章的综合点评（150-200字）。
数据：{json.dumps({
        '专业': s['target_name'], '全国招生院校': dash['school_count'],
        '2027拟招总数': dash['seats_total'],
        '国家线趋势_A区': [(t['year'], t['a']) for t in dash['national_trend']],
        '最近一年单科线': f"满分100科目{nlast['a_100']}分/满分大于100科目{nlast['a_150']}分",
        '2027拟招TOP5': dash['top5'], '初试科目': dash['exam_subjects']}, ensure_ascii=False)}
要点：体量大选择面宽但头部集中；国家线近三年波动非单边下行；报考以院校官方最新公告为准。""")

    # 贰·个人定位
    copy['c2'] = ask(f"""写「个人定位分析」章（200字内）。
数据：{json.dumps({'本科院校': s['ug_school'], '本科层次': pos['ug_level'], '本科专业': s['ug_major'],
        '目标专业': s['target_name'], '专业匹配': pos['major_match'], '预估总分': s['est_total'],
        '2026国家线A区': dash['national_trend'][-1]['a'], '超国家线': pos['over_national'],
        '难度评级': pos['difficulty'], '基础画像': s['profile'],
        '学硕/专硕倾向': s.get('deg_pref') or '不限',
        'A/B区偏好': s.get('region_ab') or '不限',
        '目标院校': s.get('target_school') or '未指定'}, ensure_ascii=False)}
要点：先给评级结论，再分①层次②匹配③分数三段说依据，最后一句给出总体策略方向。
若指定了目标院校，需提及该校已在院校库中置顶标记，并依据其历年线给出一句针对性策略。""")

    # 叁·分数差距
    copy['c3'] = ask(f"""写「分数差距分析」章（300字内，含提分拆解）。
数据：{json.dumps({'预估总分': s['est_total'], '最近一年国家线A区': dash['national_trend'][-1]['a'],
        '冲档均线': L2['band_avg']['冲'], '稳档均线': L2['band_avg']['稳'], '保档均线': L2['band_avg']['保'],
        '单科检测': single_brief,
        '目标分数': L2['score_target']}, ensure_ascii=False)}
要点：①先说总分与各档均线的差距和含义；②单科跛脚检测结论（哪科贴线、风险多大）；
③提分任务拆到科目：每科从多少提到多少、怎么提（给出可执行动作）；
④建议以目标分备考留出安全垫。""")

    # 肆·推荐池逐校点评（按档分 3 次调用）
    copy['c4'] = {}
    for band in ('冲', '稳', '保'):
        schools = [{'校名': p['school'], '省份': p['prov'], '区域': p['region_ab'],
                    '标签': p['tags'], '近3年均线': p['avg_line'],
                    '2026线': (f"{p['lines']['2026']}（与国家线一致，待核实，点评时须提示学生以官方公告为准）"
                               if '2026' in p['lines'] and 2026 in p.get('suspect_years', [])
                               else p['lines'].get('2026', '未公布')),
                    '2027拟招': p['seats_2027'], '学科评估': p['eval_rate'] or '未参评',
                    '与预估分差值': p['diff'], '学费': p['fee_brief'] or '见院校公告',
                    '报录比': (p['baolu'] or {}).get('ratio', '未公示')}
                   for p in pool if p['band'] == band]
        copy['c4'][band] = ask(f"""为「院校推荐池」{band}档的每所学校写一句点评（每校 50-70 字，逐校输出，格式：校名@@点评）。
档位含义：{'复试线高于学生舒适区需全力冲刺' if band=='冲' else '与学生水平相当正常发挥即可' if band=='稳' else '学生分数明显高过线兜底用'}。
学生预估总分 {s['est_total']}。学校数据：{json.dumps(schools, ensure_ascii=False)}
要点：点评要结合该校数字（均线/拟招人数/评估等级/报录比），说出这一所的具体风险或机会，禁止套话。""")

    # 伍·复试难度（报录比稀缺，降级策略）
    bl_have = [{'校名': p['school'], '报录比': p['baolu']['ratio'], '年份': p['baolu']['year'],
                '来源': p['baolu']['url']} for p in pool if p.get('baolu')]
    copy['c5'] = ask(f"""写「复试与竞争难度」章（200字内）。
数据：{json.dumps({'池内院校数': len(pool), '有报录比公示的院校': bl_have,
        '说明': '复录比（复试人数/录取人数）多数院校未公开'}, ensure_ascii=False)}
要点：①有报录比的学校逐一点评竞争烈度；②明确告诉学生哪些学校数据未公示、无法评估，建议去院校研招网查复试细则；
③给复试准备的通用建议（专业课+英语口语）。不许虚构任何复录比数字。""")

    # 陆·专业全景
    copy['c6'] = ask(f"""写「专业录取全景」章（150字内）。
数据：{json.dumps({'全国招生院校': dash['school_count'], '2027拟招总数': dash['seats_total'],
        '有历年线的院校': L2['elig_count'], '池内18校均线区间': [min(p['avg_line'] for p in pool), max(p['avg_line'] for p in pool)]},
        ensure_ascii=False)}
要点：院校间门槛差异大、择校对分数定位影响不亚于初试本身；招生规模头部集中。""")

    # 柒·初试科目攻略（科目与满分全部来自目录数据，全专业通用）
    copy['c7'] = ask(f"""写「初试科目全攻略」章（400字内）。该专业（{s['target_name']}）初试科目与满分：{json.dumps(subj_brief, ensure_ascii=False)}。
每科给出：考查结构一句话、全年三轮复习法（基础/强化/冲刺各做什么）、考场时间分配建议。只用上述给定科目与满分，其他不许编数字。""")

    # 捌·专业课说明
    copy['c8'] = ask(f"""写「专业课攻略」章（150字内）。事实：{s['target_name']}（{s['target_code']}）初试科目为{json.dumps(dash['exam_subjects'], ensure_ascii=False)}；复试阶段的专业课考核各校自定。
要点：告诉学生初试各科的精力分配原则，复试专业课从初试结束后启动，以目标院校复试大纲为准。""")

    # 玖·备考时间轴
    copy['c9'] = ask(f"""写「全年备考时间轴」章（250字内）。
数据：{json.dumps({'备考周期月数': s['period_months'], '初试时间': tl['exam_label'], '阶段划分': tl['prep'],
        '关键节点': tl['anchor']}, ensure_ascii=False)}
要点：按阶段逐段写该阶段目标和验收标准；节点只引用给定日期。""")

    # 拾·复试攻略与调剂
    copy['c10'] = ask(f"""写「复试攻略与调剂预案」章（250字内），面向{s['target_name']}考生。
要点：①复试通用构成（专业课笔试/综合面试/英语口语，各校比例以官方公告为准）；②初试结束后立即启动复试准备；
③调剂预案：3 月国家线后对照过线情况，调剂系统开放后按「同专业优先、B区兜底」填报；④材料清单（简历/成绩单/证书）。""")

    # 拾壹·推免评估
    copy['c11'] = ask(f"""写「推免可行性评估」章（120字内）。
数据：{json.dumps({'本科院校': s['ug_school'], '是否具备推免资格': pos['has_tuimian']}, ensure_ascii=False)}
要点：若不具备资格，明确说明统招是唯一路径，不展开安慰性内容；若具备，给行动建议。""")

    # 拾贰·风险预案
    copy['c12'] = ask(f"""写「风险预案」章（200字内）。
数据：{json.dumps({'预估总分': s['est_total'], '保档均线': L2['band_avg']['保'], '单科检测': single_brief}, ensure_ascii=False)}
要点：①单科失误风险与对冲动作；②初试不达线的双轨方案（二战/就业，就业端结合{s['target_name']}就业节奏）；③调剂信息收集节点。""")

    # 拾叁·备考资源（合规：官方渠道）
    copy['c13'] = ask("""写「备考资源推荐」章（200字内）。
铁律：只推荐类型与官方渠道（教育部考试中心大纲、中国研究生招生信息网、目标院校研招网、正规出版社真题集），
不推荐具体商业机构/博主/付费产品，不出现「押题」「保过」字样。""")

    # 拾肆·结语
    copy['c14'] = ask(f"""写「结语」（120字内）。学生画像：{json.dumps({'本科': s['ug_school'], '目标': s['target_name'],
        '预估分': s['est_total'], '备考月数': s['period_months']}, ensure_ascii=False)}
要点：规划师口吻，肯定可行性、强调执行，收束全篇，不喊口号不夸张。""")

    json.dump(copy, open(f'{OUT}/L3_copy.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    bad = [k for k, v in copy.items() if isinstance(v, str) and '生成失败' in v]
    print('完成章节:', list(copy), '| 失败:', bad or '无')
    print('样例 c1:', copy['c1'][:120])


if __name__ == '__main__':
    main()
