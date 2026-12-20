import json, hashlib, os
from pathlib import Path
from datetime import datetime, timezone
root = Path.cwd()
audit = root/'docs/acceptance/2026-10-10'
skill = root/'skills/read-xuexiguan'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
ep=skill/'references/study-evidence/25.json'; sp=skill/'references/study-data/25.json'; up=skill/'references/units/25.md'; ap=skill/'references/annotations/25.md'
e=json.loads(ep.read_bytes()); s=json.loads(sp.read_bytes()); c=json.loads((audit/'corrections/25.json').read_bytes())
assert c['initial_review_sha256']==sha(root/c['initial_review_path'])
assert ''.join(x['original_text'] for x in s['segments']).encode()==up.read_bytes()
assert len(s['segments'])==33
for x,y in zip(s['segments'],e['segment_checks']):
 assert x['segment_id']==y['segment_id'] and x['explanation']==y['explanation']
findings=[
('章题引向从下层或上层起步的连接方向。补充接续24章是本轮组织，未把文字载体直接判成自上。',['25-s0001','24-s0015']),
('小说范例能看懂却写不出、矩阵向量能理解却没有生活应用两困境都保留；带读将其作为待诊断现象，没有把自觉懂当作已经真正学会。',['25-s0002','25-s0026','25-s0028']),
('保留下层实践对象、上层抽象规律、两层须成整体以及按连接方向划分自下/自上。相对层级提醒与05提要一致。',['25-s0003','05-s0031']),
('3根和5根枯草事件到干植物、根数、费劲程度及一般关系的抽象完整；具体数字仅是材料取值。',['25-s0004']),
('伙伴先取上层表述再连接对象并应用草绳秋千，正确归自上；动手应用不倒改起点。',['25-s0005']),
('亲身或他人告知属于直接/间接经验轴，均能供自下学习，未偷换连接方向。',['25-s0006']),
('只讲3根和5根的具体事件让伙伴自行归纳，是间接经验的自下；未把有人讲述等同自上。',['25-s0007']),
('旧名称不工整及误解为只用归纳两点都解释，调用其他知识的演绎、类推仍可服务目标知识的归纳。',['25-s0008']),
('三序列的5050、650、4100和100/25/40项数准确；交换律演绎与梯形面积类推是路径内局部推理。',['25-s0009']),
('提问自下是否唯一创知方式，并先要求界定新知识，承接创继视角而未抢作无条件结论。',['25-s0010']),
('偶数2k、奇数2m+1和整数条件、三步推导、奇偶定义/结合律/分配律逆操作/封闭性五项旧知完整；无须逐整数枚举。',['25-s0011']),
('A新概念间关系与B前提内显性化两口径保留；作者采用A及人的局限/可评估性理由准确，不判B错误。',['25-s0012']),
('实际看过两种画风的龙图，具体形象提供下层；虚构不等于无下层，能背数学描述却不能辨识具体问题的半会状态未漏。',['25-s0013']),
('数学/科学主要创知方向及证明/现实验证区分忠实；无法证明与一定程度证明的用词张力被明确保留为本轮解释，不默改为全域证明。',['25-s0014']),
('锤子造/用类比与女人非永生A、人非永生B四环节完整。强调同一知识比较，并和下一段非归纳公理例外并读；未把演绎自带正确前提。',['25-s0015','25-s0016']),
('定理由其他知识证明、追溯至不再由其他知识证明的公理，生活归纳来源及凭空构思公理例外均保留；体系内证明没有被夸成现实适用保证。',['25-s0016']),
('普遍性、理解性、脱节性三尺度及相对于彼此的限定完整，未给一种路径总体优越排序。',['25-s0017']),
('有限已见、组合/顺序影响共性、自下易偏全须反复验证与自上继承他人验证成果都完整；容易/通常/不容易仍是倾向。',['25-s0018']),
('自上普遍性优势要求准确理解，误解可使优势为零甚至负；直接自下无需他人语言、间接自下理解具象叙述较容易，三者未混。',['25-s0019']),
('后天训练/经验条件及抽象变量不明外延造成缺对象完整；具象叙述的常量对比和只记语言的风险均在。',['25-s0020']),
('本次独立实际打开PDF246：扫描引文印和的第i+j−1位，保存原转写印积的第i+j−1位；后说明两版均为和。当前带读已明确分开版本且未改原字；超过10/进1的运算边界疑点仍保留，未把例子当完整算法。',['25-s0021','PDF246']),
('概念图图形代表概念及关系、一个原因和暂时对象感三点保留；没有虚构本章第二幅原图。外延/未见检查提醒标本轮。',['25-s0022']),
('自下易丢上层只能原例处理、自上易丢下层无现实触发两个方向解释准确，容易的倾向没有变为必然。',['25-s0023']),
('左上角、旋转90度、四角轮流到左上、最后仍只认左上全部关键条件保留，说明记具体例而非直角共性；未由一个视频概括所有儿童。',['25-s0024']),
('初高中也可能随例跑偏忘共性的小例完整；带读的要求读者指认例子作用属于本轮应用。',['25-s0025']),
('长范例占据注意而没有取得共性，回应第一困境；理解共性可能有头绪的概率限定保留，未保证完整创作能力。',['25-s0026']),
('以偏概全至少试图泛化、丢上层完全不泛化的区别和实际不必分得很细都保留。',['25-s0027']),
('矩阵向量会应试却未用于生活回应第二困境；本轮没有仅凭未用过便断言任何个体都未学会，也未归为知识本身无用。',['25-s0028']),
('下层实践结果是验证理解的通路，丢下层会失去这一纠错能力和抽象空转，带读重连推测与结果准确。',['25-s0029']),
('政治术语熟背却不能识别所指现象、反例不能修正上层、重复原文三环节完整；未泛化成对全部政治知识的否定。',['25-s0030']),
('由两路径特性转向对应学习材料的过渡功能准确，具体输入输出与一般关系提醒为后章接口。',['25-s0031']),
('八条主干都可在此前论证定位；定义口径、主要、易/不易和自上优势条件在带读中被复提。',['25-s0032']),
('六项概念提要含两路径都可用归纳演绎、经验来源独立及定理/公理/定律；仍结合0016公理例外，没有把普遍规律变成全域永真。',['25-s0033','25-s0016'])]
chapter=[
('chapter_question','由两类懂而不能用的困难，转到两层连接方向，并讨论创验与证据、三尺度优劣和材料接口；问题次序与0002—0031一致。',['25-s0002','25-s0003','25-s0010','25-s0017','25-s0031']),
('definitions_and_distinctions','上下层、方向与经验来源/推理方式的独立性、新知识A/B口径、定理公理定律、偏全与丢上区分均有明确作者段落。',['25-s0003','25-s0006','25-s0008','25-s0012','25-s0016','25-s0027','25-s0033']),
('argument_in_source_order','按枯草—数列—奇偶与新知识—龙的下层—数学科学—同知识归演—公理例外—三尺度—脱节与验证—材料过渡重构，原段顺序未改变。',['25-s0004','25-s0009','25-s0011','25-s0013','25-s0014','25-s0015','25-s0016','25-s0017','25-s0023','25-s0029','25-s0031']),
('examples_and_analogies','草例隔离起点和经验来源，数列隔离局部推理，奇偶保留整数和五旧知，龙图说明具体可判；锤子/非永生、竖式、三个丢上和两个丢下例功能与条件均完整。',['25-s0004','25-s0007','25-s0009','25-s0011','25-s0013','25-s0015','25-s0021','25-s0024','25-s0026','25-s0028','25-s0030']),
('figures_and_tables','本次确已独立打开PDF238—249全部12扫描及唯一原图25-1。两龙并列无箭头/关系线/数值表；三等式、奇偶三步五旧知、八主干和六概念跨页完整。',['25-s0009','25-s0011','25-s0013','25-s0032','25-s0033','PDF238-249']),
('conditions_and_limits','新知识定义依赖、数学科学主要、非归纳公理、相对尺度、通常/容易、准确理解条件、暂时对象感及可能有头绪未遗漏；进位疑点仍是待查而非算法修订。',['25-s0012','25-s0014','25-s0016','25-s0017','25-s0018','25-s0019','25-s0021','25-s0022','25-s0026']),
('links_to_previous_and_next','本次补读05-s0031、22-s0003/0004、23全章及24-s0015。层级相对性、创继与下上独立、材料非知识、来源比对和实践泛化均有来源；26接口由本章0031直接支持。',['05-s0031','22-s0003','22-s0004','23-s0003','23-s0006','23-s0008','23-s0009','24-s0015','25-s0031']),
('author_editor_new_separation','原33段/扫描/龙图、独立官网框架、旧批注含数组边界题及编者现实适用说明、本轮解释/新题/算术疑点层级分开，未冒称其余章作者右栏已取得。',['25-s0001','25-s0013','25-s0021','annotations/25.md','corrections/25.json']),
('unresolved_questions','修订现在明确记录PDF246扫描和与保存转写积的确定差异，和/积两版原件保留；恰10及多十进位、公理来源概括与例外、证明措辞张力均诚实保留。未把作者算术原意宣告已解决。',['25-s0021','PDF246','25-s0014','25-s0015','25-s0016','corrections/25.json'])]
base=skill/'assets/original-vault/Obsidian prepared/[Course]/README_FIRST_学习观 从感觉懂了到真正学会 - 于建国/学习观/Assets'
observations={238:'章题与两困境，蓝栏下上定义，底部枯草例跨页；方向列表两项均在。',239:'枯草自下接续、伙伴自上、直接/间接两段；旧命名两个理由，数列首等式5050在底部。',240:'另两等式650/4100及交换律/梯形类推；奇偶三步和五旧知完整，底部自上创验跨页。',241:'A/B两口径、采用A理由和人的局限；龙抽象特征及图25-1引导，图在下页。',242:'两龙画风不同并排无关系箭头；下层判别与数学半会；数学科学主要两条与验证末句跨页。',243:'页首接只能在一定程度上证明；锤子造用和不同知识误比；非永生四环节前两项。',244:'非永生后两项及同一知识比较；公理来自生活归纳而又允许凭空构思，三尺度前两项。',245:'脱节第三尺度及相对优劣；有限样例/组合顺序、自上准确理解条件；具象常量解释末尾。',246:'抽象变量缺对象、竖式引文确印和的第i+j−1位，后说明亦为和；超过10/进1原印。概念图只有说明，无新图，脱节两方向在页。',247:'直角视频引文旋转90度四角、初高中随例、长范例及可能有头绪；丢上与偏全定义完整，矩阵段跨页。',248:'矩阵段接续、实践验证、政治术语和方式材料；八条主干均在，概念提要首项。',249:'概念提要其余五项，含自上可归纳演绎、公理定理定律；页面下半空白无遗漏正文。'}
scans=[]
for n in range(238,250):
 p=base/'Pages'/f'page-{n:04d}.png'; scans.append({'pdf_page':n,'absolute_path':str(p),'source_sha256':sha(p),'actually_viewed':True,'observation':observations[n]})
fp=base/'Figures/figure-page-0242.png'
r={'unit_id':'25','reviewer_identity':'/root/final_cases_2','reviewer_is_independent':True,'reviewed_evidence_path':str(ep.relative_to(root)),'reviewed_evidence_sha256':sha(ep),'reviewed_study_path':str(sp.relative_to(root)),'reviewed_study_sha256':sha(sp),'source_sha256':sha(up),'annotation_sha256':sha(ap),'method':'本次独立完整读取25全部33作者原段、全部旧编者批注、当前修订带读与九项重构；逐张实际查看PDF238—249和原图25-1，另补读所列前章原段及23全章。先审来源与当前解释，再对照首次changes_required与corrections/25；保留已发现版本差异和算法疑点。字节连续与SHA核对只用于来源身份，不作为理解证明。','source_support_findings':[{'segment_id':f'25-s{i:04d}','source_citations':cit,'finding':finding,'supported':True} for i,(finding,cit) in enumerate(findings,1)],'chapter_reconstruction_findings':[{'field':field,'finding':finding,'supported':True,'source_citations':cit} for field,finding,cit in chapter],'scan_checks':scans,'visual_checks':[{'figure_id':'figure-page-0242','absolute_path':str(fp),'source_sha256':sha(fp),'actually_viewed':True,'observation':'左古画金褐龙、右蓝天云背景红像素龙，都有曲长躯、角爪与鳞状纹理；两个实例并列，没有箭头、关系线或数值。形象属于可判对象，不能由图证明现实活龙或覆盖全部外延。'}],'missing_or_distorted_content':[],'retained_source_uncertainties':['PDF246原扫描引文和、保存转写引文积；后说明两版均和。此确定版本差异已新增解释，作者是否意在完整乘法算法仍未确定。','超过10/进1未覆盖恰好10及多十进位边界；原文不改。','25-s0015前提追根归纳的概括须和0016非归纳公理例外并读；0014无法证明/一定程度证明措辞张力原样保留。'],'correction_reviewed':'docs/acceptance/2026-10-10/corrections/25.json','initial_changes_required_review_preserved':c['initial_review_path'],'result':'supported','semantic_truth_certified':False,'complete_original_text_read':True,'complete_previous_editor_annotation_read':True,'reviewed_at_utc':datetime.now(timezone.utc).isoformat()}
assert len(r['source_support_findings'])==33 and len(r['chapter_reconstruction_findings'])==9
out=audit/'shard-28/reviews/25.json'; tmp=out.with_suffix('.json.tmp'); tmp.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n'); os.replace(tmp,out)
print(out.relative_to(root),sha(out),r['result'])
