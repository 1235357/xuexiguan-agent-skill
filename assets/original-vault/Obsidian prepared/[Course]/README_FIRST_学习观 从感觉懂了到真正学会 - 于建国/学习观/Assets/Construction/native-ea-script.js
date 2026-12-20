/*
生成本次独立书库的三张关系图。仅处理书库内的场景规范，使用原生
ExcalidrawAutomate测量文字、创建可编辑元素、保存链接并导出SVG。
原书正文和用户既有库均不改；每张图有来源和编者属性。
*/
const SPEC_PATH = "Assets/Construction/knowledge-scenes.json";
const FOLDER = "知识网络";
const REPORT_PATH = "Assets/Construction/native-ea-report.json";
const FONT = 2;
const INK = "#172554";
const OUTLINE = "#475569";
const created = [];
const specs = JSON.parse(await ea.plugin.app.vault.adapter.read(SPEC_PATH));

/** Apply consistent legible style before creating each element. */
function style(fontSize=20, stroke=INK, fill="transparent") {
  ea.setFontFamily(FONT);
  Object.assign(ea.style,{fontSize,strokeColor:stroke,backgroundColor:fill,
    fillStyle:"solid",strokeWidth:1.5,roughness:0,opacity:100,strokeStyle:"solid"});
}

/** Add a measured text item and source link without using scene element mutation. */
function text(x,y,value,size=20,link=null) {
  style(size);
  const dim=ea.measureText(value);
  const id=ea.addText(x,y,value,{width:dim.width,height:dim.height,autoResize:true});
  if(link) ea.getElement(id).link="[["+link+"]]";
  return {id,...dim};
}

/** Wrap at the measured available width, preserving explicit paragraph lines. */
function wrap(value,width,size) {
  style(size);
  return value.split("\n").map(line=>{
    const lines=[]; let current="";
    for(const ch of Array.from(line)) {
      if(current && ea.measureText(current+ch).width>width) {lines.push(current);current=ch;}
      else current+=ch;
    }
    lines.push(current); return lines.join("\n");
  }).join("\n");
}

/** A fixed card contains separately measured heading/body and a clickable shape. */
function addCard(c) {
  style(20,OUTLINE,c.color);
  const id=ea.addRect(c.x,c.y,c.w,c.h);
  const rect=ea.getElement(id); rect.link="[["+c.link+"]]";
  const heading=text(c.x+20,c.y+19,wrap(c.title,c.w-40,23),23,c.link);
  const bodyY=c.y+Math.max(67,heading.height+33);
  const body=text(c.x+20,bodyY,wrap(c.body,c.w-40,20),20);
  if(heading.width>c.w-36 || body.width>c.w-36 || body.height>c.y+c.h-bodyY-12)
    throw new Error("文字超出卡片，需修正规范："+c.id);
  ea.addToGroup([id,heading.id,body.id]);
  ea.addAppendUpdateCustomData(id,{bookRelation:c.id,sourceNote:c.link,editorial:true});
  return id;
}

/** Use EA bound connectors; route multi-segment feedback through specified channels. */
function addEdge(e,ids) {
  style(17,OUTLINE);
  let id;
  if(e.points) {
    id=ea.addArrow(e.points,{startObjectId:ids[e.a],endObjectId:ids[e.b],endArrowHead:"triangle",startArrowHead:null});
    if(e.label) {
      const seg=e.points.length>2?[e.points[1],e.points[2]]:[e.points[0],e.points[1]];
      const dim=ea.measureText(e.label);
      text((seg[0][0]+seg[1][0])/2-dim.width/2,(seg[0][1]+seg[1][1])/2-31,e.label,17);
    }
  } else {
    id=ea.connectObjects(ids[e.a],"right",ids[e.b],"left",{endArrowHead:"triangle",startArrowHead:null,padding:10});
    if(e.label) ea.addLabelToLine(id,e.label);
  }
  ea.addAppendUpdateCustomData(id,{relation:e.label,editorial:true});
}

/** Save one native scene and a link-aware standalone SVG, then clear the workbench. */
async function createScene(s) {
  const expected=FOLDER+"/"+s.name+".excalidraw.md";
  if(ea.plugin.app.vault.getAbstractFileByPath(expected)) {
    const previous=JSON.parse(await ea.plugin.app.vault.adapter.read(REPORT_PATH));
    created.push(...previous.created.filter(c=>c.name===s.name));
    return;
  }
  ea.clear();
  try {
    ea.canvas.theme="light"; ea.canvas.viewBackgroundColor="#f8fafc";
    text(0,0,s.title,34); text(0,66,s.subtitle,20);
    const ids={}; for(const c of s.cards) ids[c.id]=addCard(c);
    for(const e of s.edges) addEdge(e,ids);
    for(const f of s.footers) text(f.x,f.y,f.text,19,f.link);
    const path=await ea.create({filename:s.name+".excalidraw.md",foldername:FOLDER,silent:true,
      frontmatterKeys:{"excalidraw-plugin":"parsed","excalidraw-default-mode":"view","类型":"编者关系重构","状态":"应用待验证"},
      plaintext:"此图为编者关系重构；各节点链接原书或独立练习。\n\n[[00 开始阅读]]\n"});
    const svg=await ea.createSVG(null,true,{exportBackground:true,exportWithDarkMode:false},null,"light",40,true,true);
    const svgPath=FOLDER+"/"+s.name+".svg";
    await ea.plugin.app.vault.adapter.write(svgPath,svg.outerHTML);
    created.push({name:s.name,path,svgPath,elements:ea.getElements().length,cards:s.cards.length,edges:s.edges.length,createdThrough:"native ExcalidrawAutomate"});
  } finally { ea.clear(); }
}

try {
  for(const s of specs) await createScene(s);
  await ea.plugin.app.vault.adapter.write(REPORT_PATH,JSON.stringify({status:"created-awaiting-native-visual-review",created},null,2));
  new ea.obsidian.Notice("三张学习观关系图已由原生EA创建；继续逐图显示验收。",10000);
} catch(error) {
  await ea.plugin.app.vault.adapter.write(REPORT_PATH,JSON.stringify({status:"failed",error:String(error),created},null,2));
  new ea.obsidian.Notice("构图需修正："+String(error),15000);
}
