/* 考研英语词汇工具 · 数据契约（P1 演示版）
 *
 * 本文件只放「数据结构 + 少量示例词」，不是正式词库。
 * 正式版按方案 3 的数据源整包替换 words 即可，页面与逻辑不用改：
 *   主词表   KyleBing/english-vocabulary  去重 5,047 词   BSD-3-Clause
 *   词典底座 skywind3000/ECDICT           音标/词频/词形   MIT
 *   词根     ECDICT wordroot.txt + engra                   MIT
 *   真题例句 用户自有（已授权）                              —— 需提供文件后才能接
 *
 * ⚠️ 当前版本所有 sentence 都是「演示句」，sentenceReal=false。
 *    方案判断三强调「真实例句、非 AI 编造」，在真题语料接入前，
 *    界面一律显示「演示句 · 非真题」角标，绝不冒充真题。
 *    freq 同样是示例频次，只用于演示「按词频降序排队」，不能用于择校/备考结论。
 *
 * 字段字典：
 *   id/word/ipa/pos/sense   词 ID、拼写、音标、词性、大纲义
 *   rare                    熟词僻义 {sense, note}；没有填 null
 *   freq                    真题词频（示例值）；正式版由真题语料统计覆盖
 *   layer                   分层配图策略：L1 具象配图 / L2 抽象不配图 / L3 词根树
 *   root                    词根（L3 用）
 *   sentence/sentenceZh     语境句与参考译文
 *   sentenceReal            false=演示句；true=已核实的真题原句
 *   art/artCredit           内联自绘 SVG 图形 key 与署名；正式版换 image/image_credit
 *   confuse                 混淆词组（用于错词本自动聚合）
 */
window.KY_VOCAB_DATA = {
  meta: {
    version: 'P1-demo',
    updatedAt: '2026-11-08',
    wordCount: 24,
    isDemo: true,
    note: '示例词表 · 非正式词库。真题语料与开源词表到位后整包替换 words，页面代码不动。',
    license: '本文件为项目自有数据；配图为工作台自绘 SVG，自有版权。',
    planSource: '考研英语词汇工具 · 方案框架 v0.1（资料库）',
    thirdParty: [
      { name:'ts-fsrs 6.0.0', use:'FSRS 复习排期', license:'MIT', local:'../资源/ts-fsrs.umd.js' },
      { name:'Web Speech API', use:'听音辨词发音', license:'浏览器原生，无第三方代码' },
      { name:'KyleBing/english-vocabulary', use:'正式版主词表', license:'BSD-3-Clause', status:'未接入' },
      { name:'skywind3000/ECDICT', use:'正式版音标/词频/词形', license:'MIT', status:'未接入' },
      { name:'word-atlas', use:'正式版 L1 配图', license:'代码 MIT / 数据 CC BY 4.0', status:'未接入' }
    ]
  },

  /* 分层配图策略（方案 4.4）。界面「分层展示」页会逐层演示，不是把 5000 词全配图。 */
  layers: [
    { id:'L1', name:'具象名词 / 可见动作', ratio:'约 15–20%',
      policy:'配图。演示版用工作台自绘 SVG；正式版优先复用词光 CC BY 4.0 插画并署名，不足部分走 Wikimedia Commons CC0/PD。',
      caution:'只给画得出来的词配图。' },
    { id:'L2', name:'抽象学术词 / 熟词僻义', ratio:'主体',
      policy:'不配图。改用真题原句高亮 + 僻义对照卡（大纲义 vs 真题义）。',
      caution:'强行给 address / economy 这类词配图会形成错误锚点，反而有害。' },
    { id:'L3', name:'派生词 / 复合词', ratio:'约 30%',
      policy:'用词根树 / 词素拼图代替图片，展示同根词族。',
      caution:'不背孤立的词根列表，必须挂到具体单词上。' }
  ],

  /* 词根树（L3 展示）。正式版由 ECDICT wordroot.txt + engra 合并生成。 */
  rootFamilies: [
    { root:'spect', meaning:'看', words:['inspect','respect','prospect','spectrum'],
      note:'你错的这 4 个词同根；点击词根展开同根词族，并与错词本联动。' },
    { root:'port', meaning:'搬运', words:['import','export','transport','report'],
      note:'同根词族可批量复习，比孤立背词效率高。' }
  ],

  /* 混淆词组（错词本自动聚合，方案 4.2） */
  confuseGroups: [
    { id:'c1', words:['adapt','adopt','adept'], note:'形近词，错因多为「混淆词」' },
    { id:'c2', words:['address','apprehend'], note:'熟词僻义高发区' }
  ],

  words: [
    /* ---------- L2：抽象学术词 / 熟词僻义（不配图，主体） ---------- */
    { id:'w01', word:'address', ipa:'/əˈdres/', pos:'n. / v.', sense:'n. 地址；演说',
      rare:{ sense:'v. 处理，着手解决', note:'大纲常记「地址」，真题语境多考「处理、论述」。' },
      freq:96, layer:'L2', root:'',
      sentence:'The committee will ____ the problem of funding at its next meeting.',
      sentenceZh:'委员会将在下次会议上处理经费问题。', sentenceReal:false, art:'', confuse:['apprehend'] },
    { id:'w02', word:'champion', ipa:'/ˈtʃæmpiən/', pos:'n. / v.', sense:'n. 冠军，拥护者',
      rare:{ sense:'v. 支持，捍卫（某项事业）', note:'真题常见「champion a cause / reform」不是「得冠军」。' },
      freq:74, layer:'L2', root:'',
      sentence:'She has long ____ ed reform of the examination system.',
      sentenceZh:'她长期支持考试制度改革。', sentenceReal:false, art:'' },
    { id:'w03', word:'apprehend', ipa:'/ˌæprɪˈhend/', pos:'v.', sense:'v. 逮捕，拘押',
      rare:{ sense:'v. 理解，领会', note:'学术阅读里常取「理解」义，与 comprehend 近义。' },
      freq:61, layer:'L2', root:'',
      sentence:'Readers may fail to ____ the full implications of the argument.',
      sentenceZh:'读者可能未能完全领会这一论证的含义。', sentenceReal:false, art:'', confuse:['address'] },
    { id:'w04', word:'spell', ipa:'/spel/', pos:'n. / v.', sense:'v. 拼写',
      rare:{ sense:'n. 一段时期（a brief spell）', note:'「a short spell of unemployment」指一段短期失业，不是拼写一个词。' },
      freq:58, layer:'L2', root:'',
      sentence:'After a short ____ of unemployment, he returned to research.',
      sentenceZh:'经过一段短暂的失业期后，他回到研究岗位。', sentenceReal:false, art:'' },
    { id:'w05', word:'purchase', ipa:'/ˈpɜːtʃəs/', pos:'n. / v.', sense:'v. 购买',
      rare:{ sense:'n. 支点，立足点', note:'熟词僻义专项：正式版需以真题原句核实后再入库。' },
      freq:52, layer:'L2', root:'',
      sentence:'The climber could find no ____ on the wet rock.',
      sentenceZh:'攀登者在湿滑的岩石上找不到支点。', sentenceReal:false, art:'' },
    { id:'w06', word:'economy', ipa:'/ɪˈkɒnəmi/', pos:'n.', sense:'n. 经济，经济体',
      rare:{ sense:'n. 节约，精简（an economy of words）', note:'抽象义画不出来，用僻义对照卡而非配图。' },
      freq:88, layer:'L2', root:'',
      sentence:'The author writes with an ____ of style that rewards close reading.',
      sentenceZh:'作者行文简练，值得细读。', sentenceReal:false, art:'' },
    { id:'w07', word:'champion', ipa:'/ˈtʃæmpiən/', pos:'v.', sense:'v. 支持，捍卫',
      rare:null, freq:70, layer:'L2', root:'',
      sentence:'The report ____ s a more cautious approach to data collection.',
      sentenceZh:'该报告主张在数据采集上采取更谨慎的做法。', sentenceReal:false, art:'' },
    { id:'w08', word:'assert', ipa:'/əˈsɜːt/', pos:'v.', sense:'v. 断言，主张；坚持',
      rare:null, freq:64, layer:'L2', root:'',
      sentence:'Critics ____ that the evidence remains inconclusive.',
      sentenceZh:'批评者断言证据仍不充分。', sentenceReal:false, art:'' },
    { id:'w09', word:'undermine', ipa:'/ˌʌndəˈmaɪn/', pos:'v.', sense:'v. 逐渐削弱，损害',
      rare:null, freq:49, layer:'L2', root:'',
      sentence:'Repeated delays may ____ public confidence in the project.',
      sentenceZh:'一再拖延可能削弱公众对该项目的信心。', sentenceReal:false, art:'' },
    { id:'w10', word:'substantial', ipa:'/səbˈstænʃl/', pos:'adj.', sense:'adj. 大量的，实质的',
      rare:null, freq:82, layer:'L2', root:'',
      sentence:'The policy has led to a ____ increase in applications.',
      sentenceZh:'该政策带来了申请量的大幅增长。', sentenceReal:false, art:'' },
    { id:'w11', word:'implication', ipa:'/ˌɪmplɪˈkeɪʃn/', pos:'n.', sense:'n. 含义；可能的影响',
      rare:null, freq:77, layer:'L2', root:'',
      sentence:'The finding has important ____ s for classroom practice.',
      sentenceZh:'这一发现对课堂实践有重要影响。', sentenceReal:false, art:'' },
    { id:'w12', word:'constrain', ipa:'/kənˈstreɪn/', pos:'v.', sense:'v. 限制，约束',
      rare:null, freq:43, layer:'L2', root:'',
      sentence:'Limited funding will ____ the scope of the survey.',
      sentenceZh:'经费有限会限制调查的范围。', sentenceReal:false, art:'' },

    /* ---------- L1：具象名词 / 可见动作（配图，自绘 SVG） ---------- */
    { id:'w13', word:'anchor', ipa:'/ˈæŋkə/', pos:'n. / v.', sense:'n. 锚；v. 抛锚、固定',
      rare:null, freq:18, layer:'L1', root:'', art:'anchor', artCredit:'工作台自绘 SVG',
      sentence:'The boat dropped ____ in the sheltered bay.',
      sentenceZh:'小船在避风的海湾抛锚。', sentenceReal:false },
    { id:'w14', word:'tunnel', ipa:'/ˈtʌnl/', pos:'n.', sense:'n. 隧道，地道',
      rare:null, freq:15, layer:'L1', root:'', art:'tunnel', artCredit:'工作台自绘 SVG',
      sentence:'Workers dug a ____ beneath the railway line.',
      sentenceZh:'工人在铁路线下挖了一条隧道。', sentenceReal:false },
    { id:'w15', word:'ladder', ipa:'/ˈlædə/', pos:'n.', sense:'n. 梯子',
      rare:null, freq:12, layer:'L1', root:'', art:'ladder', artCredit:'工作台自绘 SVG',
      sentence:'He leaned a ____ against the wall to reach the shelf.',
      sentenceZh:'他把梯子靠在墙上以够到架子。', sentenceReal:false },
    { id:'w16', word:'harvest', ipa:'/ˈhɑːvɪst/', pos:'n. / v.', sense:'n. 收成；v. 收割',
      rare:null, freq:21, layer:'L1', root:'', art:'harvest', artCredit:'工作台自绘 SVG',
      sentence:'A late frost damaged most of the ____ that year.',
      sentenceZh:'那年的晚霜毁掉了大部分收成。', sentenceReal:false },

    /* ---------- L3：派生词 / 同根词（词根树，不配图） ---------- */
    { id:'w17', word:'inspect', ipa:'/ɪnˈspekt/', pos:'v.', sense:'v. 检查，视察',
      rare:null, freq:34, layer:'L3', root:'spect',
      sentence:'Officials will ____ the building before it opens.',
      sentenceZh:'官员将在开放前检查这栋建筑。', sentenceReal:false, art:'' },
    { id:'w18', word:'respect', ipa:'/rɪˈspekt/', pos:'n. / v.', sense:'n. 尊重；v. 尊敬',
      rare:null, freq:55, layer:'L3', root:'spect',
      sentence:'The proposal deserves careful consideration and ____ .',
      sentenceZh:'该提案值得认真考虑与尊重。', sentenceReal:false, art:'' },
    { id:'w19', word:'prospect', ipa:'/ˈprɒspekt/', pos:'n.', sense:'n. 前景，可能性',
      rare:null, freq:47, layer:'L3', root:'spect',
      sentence:'The ____ of further funding remains uncertain.',
      sentenceZh:'进一步获得经费的前景仍不确定。', sentenceReal:false, art:'' },
    { id:'w20', word:'transport', ipa:'/trænˈspɔːt/', pos:'v. / n.', sense:'v. 运输；n. 交通',
      rare:null, freq:39, layer:'L3', root:'port',
      sentence:'The parts are ____ ed by rail to the assembly plant.',
      sentenceZh:'零件通过铁路运到装配厂。', sentenceReal:false, art:'' },
    { id:'w21', word:'adapt', ipa:'/əˈdæpt/', pos:'v.', sense:'v. 适应；改编',
      rare:null, freq:57, layer:'L3', root:'', confuse:['adopt','adept'],
      sentence:'Species must ____ to changing conditions or decline.',
      sentenceZh:'物种必须适应变化的环境，否则会衰退。', sentenceReal:false, art:'' },
    { id:'w22', word:'adopt', ipa:'/əˈdɒpt/', pos:'v.', sense:'v. 采用；收养',
      rare:null, freq:51, layer:'L3', root:'', confuse:['adapt','adept'],
      sentence:'The committee voted to ____ the new procedure.',
      sentenceZh:'委员会投票采用新程序。', sentenceReal:false, art:'' },
    { id:'w23', word:'adept', ipa:'/əˈdept/', pos:'adj.', sense:'adj. 熟练的，擅长的',
      rare:null, freq:23, layer:'L3', root:'', confuse:['adapt','adopt'],
      sentence:'She is ____ at handling difficult questions.',
      sentenceZh:'她善于处理棘手问题。', sentenceReal:false, art:'' },
    { id:'w24', word:'report', ipa:'/rɪˈpɔːt/', pos:'n. / v.', sense:'n. 报告；v. 报告',
      rare:null, freq:90, layer:'L3', root:'port',
      sentence:'The ____ was published after a long review.',
      sentenceZh:'这份报告经过长时间审阅后发布。', sentenceReal:false, art:'' }
  ]
};
