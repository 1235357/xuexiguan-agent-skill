import json, os, pathlib, subprocess

OUT = pathlib.Path(__file__).resolve().parent
SKILL = OUT.parents[3] / 'skills' / 'read-xuexiguan'

def atomic(path, text):
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(text, encoding='utf-8')
    os.replace(temp, path)

def save(unit, explanations, reconstruction, scans, figures=None, extra_citations=None, prior=None):
    packet=json.loads(subprocess.check_output(['python','scripts/understanding.py','packet',unit,'--json'],cwd=SKILL))
    evidence=json.loads((OUT/f'chapter-{unit}-evidence.json').read_text())
    assert len(explanations)==len(packet['source_blocks'])
    evidence['attempt_identity']='book_read_6 / 2026-10-10 actual reading'
    evidence['interpretation_layer']='本轮带读；不是作者原话或前阶段编者解说'
    evidence['source_reconstruction']=reconstruction
    extra_citations=extra_citations or {}
    md=[f'# 第{unit}章逐段带读', '', '【本轮带读】本章所有原段按原顺序解说。原文、原扫描、作者官网框架、前阶段编者解说分别保留来源身份；以下是新增解释。独立复核与未见作答尚待执行，不宣称掌握作者全部本意。', '']
    for row,b,exp in zip(evidence['segment_checks'],packet['source_blocks'],explanations):
        s=b['source']; sid=s['id']
        row.update(explanation=exp,source_citations=[sid]+extra_citations.get(sid,[]),status='supported')
        row['source_location']={'unit_id':unit,'pdf_start':s['pdf_page'],'pdf_end':s['pdf_end'],'printed_start':s['pdf_page']-6,'printed_end':s['pdf_end']-6,'source_path':s['unit_text_path']}
        row['review_scope']='本轮全文读取并对照原页的解释；独立语义复核待执行'
        p=str(s['pdf_page']) if s['pdf_page']==s['pdf_end'] else f"{s['pdf_page']}–{s['pdf_end']}"
        bookp=str(s['pdf_page']-6) if s['pdf_page']==s['pdf_end'] else f"{s['pdf_page']-6}–{s['pdf_end']-6}"
        md.extend([f"## {sid} · {s['title']}（PDF {p}／书页 {bookp}）",'',f'【本轮带读】{exp}',''])
    evidence['scan_checks']=[{'pdf_page':p,'printed_page':p-6,'actually_opened_with':'view_image','actually_viewed':True,'observation':o,'uncertainties':[]} for p,o in scans.items()]
    assert list(scans)==packet['route']['pdf_pages']
    if figures:
        assert [f['figure_id'] for f in evidence['visual_checks']]==list(figures)
        for row in evidence['visual_checks']:
            row.update(actually_viewed=True,observation=figures[row['figure_id']],uncertainties=[])
            row['method']='view_image separately opened original figure PNG and its scan page'
    evidence['independent_review']['result']='pending'
    evidence['held_out_validation']=[]
    evidence['held_out_validation_state']='pending: questions authored, no learner answer yet'
    evidence['semantic_truth_certified']=False
    evidence['prior_definitions_actually_read']=prior or []
    evidence['prior_editor_annotation_read']=True
    evidence['author_site_frame_role']='仅作来源明确的章节框架对照；本章作者右栏未取得'
    md.extend(['## 九项整章重构','','【本轮带读】'])
    labels={'chapter_question':'本章问题','definitions_and_distinctions':'定义与区分','argument_in_source_order':'按源顺序的论证','examples_and_analogies':'例子与类比','figures_and_tables':'图表与扫描','conditions_and_limits':'条件与边界','links_to_previous_and_next':'前后章联系','author_editor_new_separation':'作者、编者与新增解释的来源','unresolved_questions':'待查事项'}
    for k,v in reconstruction.items(): md.extend([f'### {labels[k]}','',v,''])
    atomic(OUT/f'chapter-{unit}-evidence.json',json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
    atomic(OUT/f'chapter-{unit}-study.md','\n'.join(md))
    ledger=OUT/'reading-ledger.json'
    temp=OUT/'reading-ledger.json.tmp'
    temp.write_bytes(ledger.read_bytes())
    pages=packet['route']['pdf_pages']
    subprocess.run(['python','scripts/reading_ledger.py','mark','--file',str(temp),'--pages',f'{pages[0]}-{pages[-1]}','--text-read','--scan-viewed','--note',f'2026-10-10 book_read_6: chapter {unit} complete source text and previous editor annotation read, each scan opened with view_image; per-page observations in evidence.'],cwd=SKILL,check=True,stdout=subprocess.DEVNULL)
    os.replace(temp,ledger)

def add_questions(unit, questions, keys):
    assert len(questions)==len(keys)
    qpath=OUT/'blind-questions.json';kpath=OUT/'blind-key.json'
    qs=json.loads(qpath.read_text()) if qpath.exists() else []
    ks=json.loads(kpath.read_text()) if kpath.exists() else []
    qs=[q for q in qs if q['chapter']!=unit];ks=[k for k in ks if k['chapter']!=unit]
    for i,(q,k) in enumerate(zip(questions,keys),1):
        ident=f'shard6-{unit}-q{i}'
        qs.append({'id':ident,'chapter':unit,'question':q})
        ks.append({'id':ident,'chapter':unit,**k})
    atomic(qpath,json.dumps(qs,ensure_ascii=False,indent=2)+'\n')
    atomic(kpath,json.dumps(ks,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':
    unit='31'
    explanations=[
    '章题把阅读、理解之后的验证单列为学习的固有环节，承接第30章下上结合，准备回答缺少下料时如何继续学习。标题不是一项知识定义，但定下本章问题。',
    '作者先指出“有上缺下”不等于完全不能学：困难还来自只把课堂听讲、理解和背诵算作学习的观念。若把习与行排除，学习者只能处理现有材料，缺料便等于缺结果。工业革命后的历史说法是书中论断，本段并未提供史料论证。',
    '解决方案是把阅读和理解之外的验证重新纳入学习；接下来的两条理由分别是反馈可调整理解、实践可生成下料。此处的“不再那么可怕”不是说缺料对所有目标都无害。',
    '验证反馈来自依照上层理解寻找或联想下层现象并实际处理，尤其是推测与结果不合的信号；它指导下一轮修改理解。不能把“觉得难”或他人泛泛鼓励直接当作这一用途的反馈。',
    '实践取经补上第二条理由：只要大致锁定应用场景，实践验证就可产出新的下层输入输出，补足晦涩规述。作者的“乱试”仍在应用场景内，不等于无对象、无结果的随意活动；本段“应用场景”跨292–293页，需合读。',
    '模型验证被规定为任何学习方式都要经历的新现象检验；自下、自上和下上结合只是建模出发点不同。下文三条理由不是三种替代检验，分别涉及材料独立性、模型迭代、模型保存。',
    '第一理由紧扣学习/记忆对象的区别：记忆可用原材料检验重现，学习必须用学习材料之外的未见情况检验泛化。文件来自另一页并不自动成为未见；关键是对象层的新情况而非换一个载体。',
    '第二理由说明模型会在A、B、C、D之间反复失效，验证反馈提供下一轮调整依据，形成验证—反馈—调整循环。一次修正可能改善C却损坏B，所以不能将单题修正等同于最终普适。',
    '第三理由是作者关于保存机制的说明：信息保存主要依赖奇特，模型保存依赖通用，而通用要由新现象验证。293–294跨页给出“读多次不存、成功应用一次存”的经验描述；它是书中解释，不足以独立保证任一读者长期保持。',
    '操作上从输入空间随机选一个未见具体对象，用已建模型预测，再观察实际表现取得更新依据。未见、属于该输入空间、先预测后反馈缺一不可；一次对象上的结果只能说明这一次表现，不能穷尽无限情况。',
    '找演讲把第30章例规观感关系变成验证目标：先判断新文章/演讲属于陈下新上、陈下陈上或陈下错上，再观察普遍观感。三条规律均写“往往”，而非对每个听众必然相同；个人熟悉程度与“人们的普遍观感”也要区别。',
    '模型依据反馈调整不必都是有意识的：骑车、游泳的自动调节依赖合适材料与实际结果。作者要求提供不同动作导致的跌倒等材料，并未要求学习者口述或意识操控肌肉模型；这不免除验证环节。',
    '验证材料与例子/示范都含具体输入常量和对应输出常量，分界是用途。例子用于抽象、编码、寻因、归纳；验证用于评估当前模型，所以必须先给输入并产生预测，再揭示实际输出供比较。完整解答先出现会改变这一用途。',
    '习题只是输入、输出均可文字化的验证材料，是验证材料的一个子类。不能以能否写出题目为所有技能设定唯一检验方式。',
    '乒乓球发球视觉信号到接球肌肉信号说明有无法文字化的验证材料；材料包括语言、影像、声音、动作及即时反馈。这里的输入输出是技能处理过程，不能把讲解接球规则当作实际接球验证。',
    '例习互转沿用内容相同、用途不同的区别：同一材料可以先评估模型，再作为归纳素材，或者相反。转变发生在学习者如何使用材料，纸上标了“例”或“习”并不决定本轮行为。',
    '“无习题”的焦虑来自把教材标签当成固定用途；后续两个技巧说明可以改造用法。此段是应用过渡，不能据“例子可转习题”忽略已经看过答案所造成的记忆污染。',
    '例习循环有明确次序：先理解规述与1–2例，再遮住后续未读例子的答案独立预测，核对后把它加入归纳。习转例发生在完成推测并核对之后，不能把还未预测的材料直接看答案却声称已循环验证。',
    '遗例转习的条件是旧例细节已经遗忘，以免答案由记忆重现而非模型推测。仅隔了时间并不必然满足；仍记得答案时，旧例无法可靠地区分两种能力。作者允许符合遗忘条件的旧例再次承担验证用途。',
    '看题马上看答案是习题转成例子的常见误用：也许帮助理解，却没有产生反馈之前的独立模型表现。问题不是看答案本身，而是把这种阅读错误计为完成验证。',
    '过渡段回收下料的抽象→编码→寻因→归纳、上料的旧义重组＋词络约束，再提出按判别与联结模型细分材料的任务。它把本章一般材料用法与第32、33章的不同建模目标接起来。',
    '九项主干提要把缺料对策、验证的三条理由及保存结果回收起来；前四项在296页，后五项续297页。它是论证回想索引，保存机制仍是本书主张，不能把提要当外部实验证据。',
    '六项概念提要精确回收模型验证、验证材料、验证反馈、习题、例习循环、遗例转习。回想时应能分别指向“目的”“材料用途”“反馈作用”“文字化子类”“先验后归纳”“遗忘条件”，而不是仅背六个名词。'
    ]
    reconstruction={
    'chapter_question':'《学习观》31，31-s0002–0006（PDF292–293／书页286–287）：只有上层材料时，怎样继续学习，为什么阅读与理解之后还必须验证？把习与行纳入，反馈可调整上层理解，实践可产生下料。',
    'definitions_and_distinctions':'31-s0004、0013–0020、0023：模型验证检验未见情况的泛化；验证反馈指导下一次学习；验证材料与例子内容同为常量对应，用途与先后呈现不同。习题限于可文字化者。例习循环须先预测再核对，遗例转习须已遗忘细节。',
    'argument_in_source_order':'31-s0002–0005先拆残缺学习观，给反馈与取经两条对策；0006–0009给材料在外、迭代依据、保存依赖三条必有验证理由；0010–0012给操作、演讲实例及无意识边界；0013–0020区分材料并给互转技巧与误用；0021过渡到两种模型，0022–0023回收。',
    'examples_and_analogies':'31-s0011的三类演讲把编排到观感关系用在新文章/演讲，保留“往往”；0012骑车游泳说明调整可无意识；0015乒乓球说明非文字输入输出。0018–0020是实际用法和误用，没有t段类比，不能编造习题标签。',
    'figures_and_tables':'本章无独立原图或表。PDF292–297六页已全部view_image查看，跨页的实践取经、保存依赖、验证材料、例习循环与提要均连读。扫描中的灰色说明、蓝色知识、红色例子与原标签一致；正文颜色不是额外验证题。',
    'conditions_and_limits':'31-s0005须大致锁定应用场景；0010须输入空间中的未见对象；0011规律为“往往”而非必然；0012调整可无意识；0019遗忘细节后旧例才可再检验。0009关于大脑保存机制未在本章独立证实，一次成功不证明长期或所有情况的掌握。',
    'links_to_previous_and_next':'实际补读03-s0014/0016/0018/0023，05-s0031，17-s0027/0035/0049，19-s0003/0008，21-s0043，26-s0037，28-s0007/0014，30-s0003–0016及0024。31-s0007回扣记忆/学习；0011引用30-s0006演讲青睐；0021给32判别材料、33联结材料留下针对模型的细分任务。',
    'author_editor_new_separation':'正文与扫描是31作者原书；官网31标题“做题最重要的作用，是检查你到底会不会”及intro是另一来源的框架，不能覆盖原章名。前阶段编者31全文已读，其“场景适当/观感背景/不能保证长期掌握”等评论明确归编者。逐段解释与新题为【本轮带读】。本章作者右栏未取得。',
    'unresolved_questions':'31-s0009（PDF293–294）“成功应用一次牢牢保存”及保存机制是书中论断，未作独立科学核验；31-s0010没有展开随机选样如何覆盖输入空间。31-s0011用最近读过文章可作为未见编排—观感关系，但要确认尚未用它建模。六页未发现可确认的扫描/转录文字差异。独立复核和未见作答pending。'
    }
    scans={
    292:'大号31和“验证环节”章题；灰栏残缺观念/验证对策，蓝栏验证反馈/实践取经。页末“应用场”未完，293开头续“景”；两条对策未被误当三条必有验证理由。无图表脚注。',
    293:'书页287页眉。实践取经续文后蓝栏依次必有验证、材料之外、迭代依据、保存依赖；A、B与C、D的失败换位及验证—反馈—调整可辨。保存依赖末句“一个知识”续下页。',
    294:'书页288；页首保存依赖续文，随后验证模型、红栏找演讲三条圆圈列表、灰栏可无意识、蓝栏验证材料开头。三条观感均有“往往”，箭头是熟悉→疑惑→不同结局。无独立插图。',
    295:'书页289。页首验证材料续段清楚区分先输入、模型推测、再实际输出；蓝栏习题、例习互转、例习循环；灰栏非文字、无习题。例习循环步骤尚未在本页展开，296续三步。',
    296:'书页290；页首三步编号初理解/例转习/习转例。遗例转习蓝栏后是灰栏误转例、更加细分；现象四步与符号两用下划线可辨。主干提要只列1–4，297页续5–9。',
    297:'书页291；续主干5–9与概念提要六项均清楚。第7项“新奇”、第8项“普适”、第9项“更持久”与正文措辞有层次差异，未改正文；无原图、表和脚注。'
    }
    save(unit,explanations,reconstruction,scans,extra_citations={'31-s0007':['03-s0016','03-s0018','05-s0031'],'31-s0011':['30-s0006'],'31-s0021':['28-s0007','28-s0014','19-s0003']},prior=['03-s0014','03-s0016','03-s0018','03-s0023','05-s0031','17-s0027','17-s0035','17-s0049','19-s0003','19-s0008','21-s0043','26-s0037','27-s0019','28-s0007','28-s0014','30-s0003','30-s0004','30-s0005','30-s0006','30-s0007','30-s0008','30-s0009','30-s0010','30-s0011','30-s0012','30-s0013','30-s0014','30-s0015','30-s0016','30-s0024'])
    add_questions(unit,[
      '一位同事学完图像分类教程，保存了教程全部例图和答案。两周后他能对这些例图全部答对；他另找五张图片，先读完整解析，再准确复述分类理由。这些活动各自能支持什么结论？请设计接下来一个可以取得不同能力证据的流程，并说明题后材料怎样继续使用。',
      '有人只有一页抽象操作原则，没有示例。他按照大致理解尝试处理两个新案例，一个成功一个失败，于是改了规则。随后他拿失败案例的答案遮起来立即重做并答对，宣布规则已普适且会永久记住。请分别判断这些环节的材料用途、可取得的反馈以及结论的适用边界。'
    ],[
      {'criteria':'区分旧例答对可说明记忆重现、先看解析属于例子阅读；须用未见输入先独立预测再揭示实际输出核对，记录反馈；核对后可习转例归纳，下一轮需未见/细节已遗忘的有区分力材料。不能以题量宣布普适。','source_citations':['31-s0007','31-s0013','31-s0018','31-s0019','31-s0020'],'review_state':'pending'},
      {'criteria':'实践可产下料，失败提供下一轮调整依据；立即重复已知答案的旧案例混入记忆，不能可靠检验泛化；一次成功仅有当前表现，保存机制是作者解释不能保证永久。须保留输入空间条件，用未见案例再验，关注旧适用情境可能重新失效。','source_citations':['31-s0004','31-s0005','31-s0008','31-s0009','31-s0010','31-s0019'],'review_state':'pending'}
    ])
    atomic(OUT/'review-notes.md','# 分片6核验疑点\n\n【本轮记录】原件未编辑。以下是解释与核验边界，不把书中科学说明写成独立事实。\n\n## 第31章\n\n- PDF292–297全部扫描实际打开，与全文转录逐页对照；未发现可确认的文字差异。跨页段31-s0005、0009、0013、0018、0022均合读。\n- 31-s0009，PDF293–294／书页287–288：“只要……成功验证或应用了一次，就会被牢牢地保存下来”与脑保存机制说明，属于作者论断；本章无独立实验依据。本轮不据此宣布任一人长期掌握。\n- 31-s0010，PDF294／书页288：从输入空间随机挑一未见对象给出操作定义，但未展开抽样范围和充分覆盖标准。\n- 31-s0011，PDF294／书页288：“最近读过的文章”可用来检验未见的编排—观感关系，须区分看过文章与曾把这一关系用于建模；目前解释pending独立复核。\n\n## 本轮验收状态\n\n第31章原段带读与扫描声明已保存；独立复核、反馈前未见作答尚未执行。semantic_truth_certified=false。\n')
