const $=id=>document.getElementById(id)
const fields=['name','account','date','place','signup','detail','audience','deadline']
let creditCheck=false,sourceDemo=false
const store=JSON.parse(localStorage.studioHistory||'[]')
let theme='auto', image='', current, busy=false
let destinations=null,voicePanel=null
function message(s){$('message').hidden=!s;$('message').textContent=s}
async function run(action,status){
 if(busy)return
 busy=true;document.querySelector('main').inert=true;message(status)
 try{await action();message('')}catch(e){message(e.message)}
 finally{busy=false;document.querySelector('main').inert=false}
}
async function post(url,data){
 const r=await fetch(url,{method:'POST',body:data instanceof File?data:JSON.stringify(data)})
 const result=await r.json()
 if(!r.ok)throw Error(result.error||'本机服务异常')
 return result
}
function mode(){
 const on=$('mode').value==='预告'
 $('signupBox').hidden=$('limitations').hidden=!on;$('signup').required=false
}
let apiName="千问 Plus"
let hasLocalWriter=false,hasWorkshop=false,hasLines=false,hasQuestion=false
$('mode').onchange=()=>{mode();update()}
function update(){
 voicePanel?.sync()
 const on=$('ai').checked
 $('localOption').hidden=on||!hasLocalWriter
 const local=hasLocalWriter&&$('localWriter').checked
 $('questionOption').hidden=$('guidedOption').hidden||!$('guided').checked||$('mode').value!=='预告'
 if($('questionOption').hidden)$('readerQuestion').checked=false
 $('questionHint').textContent='找到能回答顾虑的原段才提问，最多一句。'+(on?'另向写作接口发送一到两段公开文案，最多增加 1 次计费请求。':local&&hasLines?'最多增加 1 次本机请求。'+(hasQuestion?'本次用提问微调版。':'本次用原模型。'):'按本地规则选问题，不调用模型。')
 $('workshopOption').hidden=on||!local||!hasWorkshop||$('guidedOption').hidden||!$('guided').checked||$('mode').value!=='预告'
 if($('workshopOption').hidden)$('workshopLora').checked=false
 $('lineOption').hidden=on||!local||!hasLines||$('guidedOption').hidden||!$('guided').checked
 if($('lineOption').hidden)$('lineEditing').checked=false
 const strategy=$('shortStrategy')
 const offline=!on&&!(hasLines&&local)
 const canChoose=!$('guidedOption').hidden&&$('guided').checked&&!$('workshopLora').checked
 $('shortOption').hidden=!canChoose||!(on||offline||$('lineEditing').checked)
 const focusOption=strategy.querySelector('[value="focus"]')
 focusOption.hidden=focusOption.disabled=offline
 strategy.querySelector('[value="joint"]').textContent=offline?'按资料编排':'逐句试写，兼顾海报'
 if($('shortOption').hidden||(offline&&strategy.value==='focus'))strategy.value='joint'
 const scene=strategy.value==='scene'
 $('shortHint').textContent=scene?
   (offline?'按本机规则挑选原句。':'模型只返回编号，也可以都不选。')+'程序从公开材料中取出原句，作为摘要并在正文突出。通知和专用工作坊保留资料稿。':
   offline?'保留活动资料，按参加者的阅读顺序分段。':
   strategy.value==='focus'?'从动作、选择或观察等角度起题。只试改生硬的一句或成对的环节编号，正文也可以不改。':'一次给出标题、海报副句和可改的句子，各项分别核对。'
 $('guidedHint').textContent=on?'推文和海报分开检查。会将文稿节选发给写作接口，最多增加 3 次计费文字请求，含一次局部返修。':'推文和海报分开检查，导出后回读 Word 与海报。'+(local?'使用本机模型，最多增加 3 次文字请求。':'仅在本机按规则编排，不调用模型。')
 if(scene&&!offline)$('guidedHint').textContent='本机编排，回读 Word 与海报。只在有多句可选时'+(on?'将候选原句发给写作接口，最多 1 次计费文字请求。':'请求本机模型一次。')+'额外提问另计。'
 $('state').textContent=on?apiName:local?'本地写作':'本地模板'
 $('hint').textContent=on?'提取时发送原文，生成时发送确认字段和风格要求。服务商可能按量计费。':local?'传纸留言后翻面重写的活动自动启用本机写作。其他有编号步骤的工作坊可选「图文随笔」。短稿可在「分步编排与复核」里选逐句试写。':'本机按规则提取资料、整理有编号的活动流程和选图，不调用写作模型。'
}
$('ai').onchange=()=>{$('guided').checked=false;update()}
$('localWriter').onchange=update
$('shortStrategy').onchange=update
$('guided').onchange=update
$('lineEditing').onchange=()=>{if($('lineEditing').checked)$('workshopLora').checked=false;update()}
$('workshopLora').onchange=()=>{if($('workshopLora').checked)$('lineEditing').checked=false;update()}
const intake=window.connectSourceNotes?.($,fields,()=>{voicePanel?.sync();suggestArt()})
function fill(data){
 for(const k of fields)$(k).value=data[k]||''
 creditCheck=data.credit_check===true
 sourceDemo=data.demo===true
 voicePanel?.sync()
 intake?.show(data)
 suggestArt()
 $('intakeNote').textContent=(data.checks||[]).join('\n')
 $('intakeNote').hidden=!$('intakeNote').textContent
 $('confirm').checked=false
}
$('create').oninput=e=>{if(e.target.id!=='confirm')$('confirm').checked=false}
$('sample').onclick=()=>{
 $('mode').value='预告';mode();update()
 const s={account:'校园摄影社（示例）',name:'春日校园摄影漫步',date:'3月20日 14:00',place:'图书馆南门',signup:'社团群内报名',detail:'沿着校园小径观察春日光影，学习手机构图，在湖边交流拍摄作品。'}
 fill(s);$('source').value=fields.filter(k=>k in s).map((k,i)=>['活动名称','主办方','时间','地点','报名方式','活动内容','活动对象','报名截止'][i]+'：'+s[k]).join('\n')
 $('remove').click();$('style').value=''
}
$('doc').onchange=e=>run(async()=>{
 const f=e.target.files[0];if(!f)return
 const r=await post('/read/'+f.name.split('.').pop().toLowerCase(),f)
 if(!r.text.trim())throw Error('未识别到文字，请手动粘贴')
 $('source').value=r.text;fill({})
},'正在读取文件…')
$('extract').onclick=()=>{
 if($('ai').checked&&$('source').value.length>40000&&!confirm('材料较长，AI 只提取前 40000 字。继续提取并手动核对剩余内容？'))return
 return run(async()=>fill(await post('/extract',{text:$('source').value,ai:$('ai').checked})),'正在提取活动资料…')
}
$('remove').onclick=()=>{image='';$('photo').value='';$('pic').hidden=true;$('confirm').checked=false;suggestArt()}
$('photo').onchange=e=>run(async()=>{
 const file=e.target.files[0];if(!file)return
 if(file.size>10000000||!['image/png','image/jpeg'].includes(file.type))throw Error('请使用 10 MB 以内 JPG 或 PNG')
 const reader=new FileReader()
 await new Promise((ok,no)=>{reader.onload=ok;reader.onerror=no;reader.readAsDataURL(file)})
 $('pic').querySelector('img').src=reader.result;image=reader.result.split(',')[1];$('pic').hidden=false;suggestArt()
},'正在读取主视觉…')
function buttons(id,items,fn,group=''){
 for(const [key,text] of Object.entries(items)){
   const b=document.createElement('button')
   b.type='button';b.textContent=text
   if(id==='themes'){
     b.dataset.key=key
     b.dataset.group=group
     b.setAttribute('aria-pressed','false')
     if(key!=='auto'){
       const img=new Image();img.loading='lazy';img.src='/themes/'+key+'.png';img.alt='';b.prepend(img)
     }
   }
   b.onclick=()=>{
     for(const a of $(id).children){
       a.classList.toggle('active',a===b)
       if(id==='themes')a.setAttribute('aria-pressed',String(a===b))
     }
     fn(key,text)
   }
   $(id).append(b)
 }
}
const basics={garden:'花园手记',lake:'湖畔暮色',orbit:'星际轨道',festival:'缤纷庆典',desk:'纸上时光'}
const scenes={folio:'纸上小路',stage:'小剧场',archive:'旧照重访',film:'胶片与光'}
let artGroup='simple',artVersion=0,suggestTimer,canSuggest=false
function browseArt(group){
 artGroup=group
 for(const [key,id] of [['simple','showSimple'],['scene','showScene']]){
   const total=$(id).textContent.split(' · ')[0]
   $(id).textContent=total+' · '+Object.keys(key==='simple'?basics:scenes).length
   $(id).setAttribute('aria-pressed',String(group===key))
 }
 for(const b of $('themes').children)b.hidden=!!b.dataset.group&&b.dataset.group!==group
}
function artChoice(key,title,caption){
 const src=$('artChoice').querySelector('img')
 $('artChoice').hidden=!key
 if(!key){src.removeAttribute('src');return}
 src.src='/themes/'+key+'.png'
 src.alt=scenes[key]||basics[key]||''
 $('choiceTitle').textContent=title
 $('choiceText').textContent=caption
}
function suggestArt(){
 clearTimeout(suggestTimer)
 const check=++artVersion
 artChoice('')
 if($('paint').checked||image)return
 if(theme!=='auto')return artChoice(theme,'已选 · '+(scenes[theme]||basics[theme]),'更改活动资料后仍沿用这款。')
 if(!canSuggest||!$('detail').value.trim())return
 suggestTimer=setTimeout(async()=>{
   const facts=Object.fromEntries(['mode','name','account','date','detail'].map(k=>[k,$(k).value.trim()]))
   try{
     const item=await post('/illustration',facts)
     if(check!==artVersion||!Object.hasOwn(scenes,item.key))return
     artChoice(item.key,'自动选图 · '+item.label,item.alt||'已匹配项目插画库，生成前也可以手选。')
   }catch{/* Suggestions do not block editing or generation. */}
 },270)
}
function pickArt(k){theme=k;suggestArt()}
$('showSimple').onclick=()=>browseArt('simple')
$('showScene').onclick=()=>browseArt('scene')
for(const id of ['mode','name','account','date','detail'])$(id).addEventListener('input',suggestArt)
buttons('themes',{auto:'✳  根据活动自动选款'},pickArt)
buttons('themes',basics,pickArt,'simple')
buttons('themes',scenes,pickArt,'scene')
browseArt(artGroup)
$('themes').firstChild.click()
for(const option of $('decoration').options)$('redecorate').append(option.cloneNode(true))
const outputTabs={hero:'主视觉',poster:'海报',wide:'横封面',square:'方封面',double:'拼接封面',centered:'居中封面'}
buttons('tabs',outputTabs,(key,text)=>{
 $('art').src=$('saveArt').href='/out/'+current.id+'/'+key
 $('saveArt').download=text+'.png'
 $('cropProof').hidden=key!=='centered'
 if(key==='centered')$('cropSquare').src=$('art').src
 else $('cropSquare').removeAttribute('src')
})
function showGuidance(g) {
 const panel=$('reviewFlow')
 panel.hidden=!g
 panel.open=false
 if(!g)return
 const fields={order:'段落顺序',emphasis:'阅读重点',pictures:'配图',lead:'开头',layout:'构图',image:'主图',focus:'海报重点'}
 const names=keys=>keys.map(k=>fields[k]||k).join('、')
 const title=g.skipped?'保留原稿':g.reflow?'已回读重排稿':g.interrupted?'已停止模型请求':'查看分步复核'
 $('flowSummary').textContent=title+'　·　'+((g.calls||0)+(g.draft_calls||0)+(g.reader_question?.calls||0))+' 次文字请求'
 const list=$('flowRows')
 list.replaceChildren()
 function row(label,text) {
   if(!text)return
   const item=document.createElement('div')
   const term=document.createElement('dt'), detail=document.createElement('dd')
   term.textContent=label
   detail.textContent=text
   item.append(term,detail)
   list.append(item)
 }
 row('读者关心',g.purpose)
 const r=g.reference
 if(r?.source==='selected')row('所选旧稿',r.eligible+' 篇，典型段长约 '+r.median+' 字。'+(r.applied?.length?'本稿采用「'+r.applied.join('」「')+'」。':'仅作写法参考。')+r.tips.join(''))
 else if(r?.matches)row('同号参照','同稿型 '+r.eligible+' 篇，匹配 '+r.matches+' 篇，典型段长约 '+r.median+' 字。'+r.tips.join(''))
 row('复核方式',g.reviewer)
 if(g.reader){
   row('编辑思路',g.reader.advice)
   const details=[]
   if(g.reader.pair)details.push(g.reader.pair==='示范'?'先问怎么做，再交代示范人':'先问能选什么，再保留具体分工')
   if(g.reader.featured)details.push('把材料中的具体动作提到首段')
   if(g.reader.summary)details.push(g.reader.addressed?'摘要已按材料调整人称':'摘要取自活动材料')
   if(g.reader.removed)details.push('略去 '+g.reader.removed+' 句套话')
   if(g.reader.phrasing)details.push('简化措辞或衔接相邻说明，共 '+g.reader.phrasing+' 处')
   row('选句',details.join('，'))
   if(g.reader.poster_reason)row('海报短句',g.reader.poster_reason)
 }
 if(g.scene_opening){
   const entry=g.scene_opening
   row('现场摘要',[entry.origin,entry.provider,entry.line,entry.reason].filter(Boolean).join('　'))
   if(entry.caption)row('海报副句',entry.caption+'　'+entry.caption_reason)
   if(entry.shortened)row('资料整理','本机精简了 '+entry.shortened+' 句说明，保留选中的原句。')
 }
 if(g.reader_question){
   const entry=g.reader_question
   const origin=[entry.topic,entry.provider].filter(Boolean).join(' · ')
   row('替读者问一句',(origin?origin+'　':'')+(entry.adopted?entry.question+'　':'')+entry.reason)
   if(entry.adopted)row('紧随其后的答复',entry.answer)
 }
 if(g.line_edit){
   const e=g.line_edit
   const accepted=e.adopted?.length||0
   if(e.lens)row('给写手的提示',e.lens+'　'+(e.direction||'按本场材料起题。'))
   if(e.retained){
     const head=e.retained.includes('title')?'标题沿用模型提案':'标题由本地材料整理'
     const sub=e.retained.includes('poster')?'海报副句沿用模型提案':'海报副句由本地材料整理'
     row('标题与海报',head+'，'+sub+'。')
   }
   row('逐句核对','公开材料 '+e.units+' 句，其中 '+e.editable+' 句可改。'+
     (accepted?'采用了第 '+e.adopted.join('、')+' 句的改法。':'正文沿用已核对的材料，由本地规则编排。'))
   for(const [field,label] of [['title','标题建议未采用'],['poster','海报副句未采用']]){
     if(e.caption_reasons?.[field])row(label,e.caption_reasons[field])
   }
   const reasons=Object.entries(e.edit_reasons||e.reasons||{}).map(([k,n])=>k+' '+n+' 次')
   if(reasons.length)row('未采用的改句',reasons.join('，'))
   if(e.restored?.length)row('保留本地写法',e.restored.map(k=>k==='title'?'标题':'海报短句').join('、'))
 }
 if(g.writing){
   row('文案试写',(g.workshop_lora?'本机微调版 · ':'')+(g.writing.task||'按本场素材试写')+(g.writing.issue?'。'+g.writing.issue:''))
   if(g.writing.fixed?.length)row('按资料接续',g.writing.fixed.join('、'))
   if(g.writing.adopted)row('实际采用',g.writing.adopted.join('、')||'未采用新的模型文案，沿用资料稿')
 }else if(g.workshop_requested){
   row('文案试写','本次未启用工作坊微调版，已按常规流程处理')
 }
 if(g.tidied?.length)row('文字校对',g.tidied.join('、')+'已去掉引号后的重复句号')
 if(g.restored_prose?.length)row('段落复核',g.restored_prose.join('、')+'按原始材料恢复，其余段落已复查')
 if(g.restored_fields?.length)row('事实复核','恢复本地资料中的'+g.restored_fields.map(k=>({title:'标题',title_options:'备选标题',summary:'摘要',body:'正文',poster:'海报文案'})[k]).join('、'))
 if(g.order)row('推文顺序',g.order.join(' → '))
 for(const s of g.stages||[]){
   const notes=[s.source]
   if(s.spacing)notes.push('已对齐段落编号中的空格')
   if(s.kept_source)notes.push('导语与原句重复，保留原句一次')
   if(s.preset?.length&&s.source==='模型编排')notes.push('程序已固定'+names(s.preset))
   if(s.initial?.length)notes.push(s.initial.join('，'))
   if(s.changed?.length)notes.push('调整候选中的'+names(s.changed))
   else if(!s.initial?.length&&s.source==='模型编排')notes.push('沿用本地候选')
   if(s.repaired?.length)notes.push('模型已修正'+names(s.repaired))
   if(s.local?.length)notes.push('程序按原稿和素材补齐'+names(s.local))
   if(s.omitted_lead)notes.push('没有可靠的新导语，保留原文开头')
   if(s.ignored)notes.push('已忽略越界修改')
   row(s.stage==='article'?'推文复核':'海报复核',notes.join('。'))
 }
 row('导出检查',(g.checked||[]).join('。'))
 row('需再核对',[...(g.issues||[]),...(g.manual||[])].join(' '))
}
function readingVersions(){
 const shown=$('readEditions'),list=$('editionList')
 shown.hidden=true;shown.open=false;list.replaceChildren()
 const key=x=>JSON.stringify(['account','name','date','mode'].map(k=>x.facts?.[k]||''))
 const body=x=>JSON.stringify([x.copy.title,...x.copy.body.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)])
 const seen=new Set([body(current)])
 if(!current.facts?.name||!/^[a-f0-9]{32}$/.test(current.id))return
 const sync=()=>{
   const boxes=[...list.querySelectorAll('input')]
   const chosen=boxes.filter(e=>e.checked), ids=[current.id,...chosen.map(e=>e.value)]
   for(const box of boxes)box.disabled=chosen.length>=3&&!box.checked
   $('readPair').hidden=$('readBlind').hidden=!chosen.length
   $('readPair').href='/reading/normal/'+ids.join(',')
   $('readBlind').href='/reading/blind/'+ids.join(',')
   $('editionNote').textContent=chosen.length?'当前稿与另外 '+chosen.length+' 稿。对照页可以汇总反馈。':'选择一至三份同场稿件，正文完全一样的版本已合并。'
 }
 for(const x of store){
    if(!/^[a-f0-9]{32}$/.test(x.id)||x.id===current.id||key(x)!==key(current)
       ||!x.copy?.title||typeof x.copy.body!=='string'||seen.has(body(x)))continue
    shown.hidden=false;seen.add(body(x))
    const row=document.createElement('label'),box=document.createElement('input'),text=document.createElement('span')
    row.className='line';box.type='checkbox';box.value=x.id
    const lead=x.copy.body.split(/\r?\n/).map(s=>s.replace(/[*#>]+/g,'').trim()).find(s=>s&&!/请勿|试稿|试排/.test(s)&&s!==current.facts.name)
    text.textContent=[x.time,x.provider,(lead||x.copy.title).slice(0,45)].filter(Boolean).join(' · ')
    box.onchange=sync;row.append(box,text);list.append(row)
 }
 sync()
}

function show(){
 current=store[$('history').selectedIndex]
 $('empty').hidden=!!current;$('result').hidden=$('history').hidden=!current
 if(!current)return
 readingVersions()
 const root='/out/'+current.id+'/'
 const has=k=>!current.available||current.available.includes(k)
 for(const k of ['zip','word','other','lite','md','report']){
   $(k).href=root+k
   $(k).hidden=['lite','other'].includes(k)?!current.available?.includes(k):k!=='zip'&&!has(k)
 }
 $('proofTools').hidden=!current.available?.includes('proof')
 const style=current.palette?.layout
 if(destinations)destinations.onProject()
 $('phoneTools').hidden=!current.available?.includes('phone')
 $('readPhone').href=root+'phone'
 $('portableRead').href=root+'portable'
 const siblingIds=store.filter(x=>x.id!==current.id&&/^[0-9a-f]{32}$/.test(x.id)&&x.available?.includes('phone')&&
   x.copy?.title===current.copy.title&&x.copy.body===current.copy.body&&x.facts?.account===current.facts?.account
 ).slice(0,7).map(x=>x.id)
 $('comparePhone').hidden=!siblingIds.length
 $('comparePhone').href='/compare/'+[current.id,...siblingIds].join(',')
 $('saveFormat').href=root+'format'
 const submit=current.submission
 $('submission').hidden=!submit
 $('submitList').replaceChildren()
 $('submission').open=false
 if(submit){
   $('submitSummary').textContent=submit.profile+' · '+submit.pending.length+' 项待处理 · 查看核对清单'
   for(const [label,items] of [['待处理',submit.pending],['已调整',submit.overrides],['已核对',submit.checked],['人工检查',submit.manual]]){
     for(const item of items||[])$('submitList').append(Object.assign(document.createElement('p'),{textContent:label+'　'+item}))
   }
 }
 const decor=current.decoration
 $('lite').textContent=current.bands?'可改小标题的 Word ↓':'轻量 Word ↓'
 $('word').textContent=current.bands?'插画题签 Word ↓':decor?(decor.style==='scene'?'插画 Word ↓':'细线 Word ↓'):'Word ↓'
 $('other').textContent=decor?.style==='scene'?'细线 Word ↓':'插画 Word ↓'
 $('layoutName').textContent=(({feature:'图文专刊',letter:'社团来信',guide:'到场指南',album:'现场图录',classic:'基础图文',journal:'社团手记',story:'图文随笔',brief:'活动速览',invite:'社团邀约',record:'班级纪实',field:'实践图记',club:'社团招新',campus:'校园简报'})[style]||'基础图文')+
   (decor?' · '+decor.name+(decor.style==='scene'?'插画':'细线'):'')
 $('proof').href=root+'proof#compare'
 $('saveProof').href=root+'proof'
 $('gallery').hidden=!current.anchors?.length
 $('photoCount').textContent=current.inlineCount?'已插入 '+current.inlineCount+' 个图位':''
 $('after').replaceChildren(new Option('选择一处标题或段落',''),...(current.anchors||[]).map(x=>new Option(x.label,x.id)))
 $('attached').replaceChildren()
 for(const item of current.gallery||[]){
   if(!/^inline[0-9]{2,4}$/.test(item.asset))continue
   const row=$('photoRow').content.firstElementChild.cloneNode(true)
   row.dataset.asset=item.asset
   row.querySelector('img').src=root+item.asset
   const place=row.querySelector('select'), caption=row.querySelector('[type=text]')
   place.replaceChildren(...(current.anchors||[]).map(x=>new Option(x.label,x.id)))
   place.value=item.after
   caption.value=item.caption
   row.querySelector('[type=checkbox]').onchange=e=>place.disabled=caption.disabled=e.target.checked
   $('attached').append(row)
 }
 showGuidance(current.guidance)
 const arrangement=current.guidance?'已按本版内容复核。':['brief','invite'].includes(style)?(current.frontloaded?'完整活动信息已前置。':'未找到可安全移动的信息小节，已沿用原顺序。'):''
 $('layoutNote').textContent=arrangement+'下方为设计稿。'+($('lite').hidden?'秀米可能简化底色和加粗。':'轻量稿用文字分隔，导入后请核对配图。')
 $('article').src=root+'article'
 $('title').textContent=current.copy.title;$('summary').textContent=current.copy.summary
 const roles=new Map()
 for(const [name,author] of Object.entries(current.paragraphSources||{})){
   if(!roles.has(author))roles.set(author,[])
   roles.get(author).push(name)
 }
 const lines=[...roles].map(([author,names])=>names.join('、')+'　·　'+author)
 if(current.artSource)lines.push('主视觉　·　'+current.artSource)
 $('sources').replaceChildren(...lines.map(text=>Object.assign(document.createElement('p'),{textContent:text})))
 $('provenance').hidden=!lines.length
 $('provenance').open=false
 $('options').textContent=(current.copy.title_options||[]).join('\n')
 $('variants').hidden=!$('options').textContent
 $('artText').value=current.artPrompt||''
 $('artBrief').hidden=!current.artPrompt
 $('copyArt').textContent='复制画面提示词'
 $('artBrief').open=$('variants').open=false
 $('warnings').textContent=[...current.warnings,'请核对时间地点、图片授权和封面裁切。'].join('\n')
 const tabs=[...$('tabs').children]
 tabs.forEach((b,i)=>{
   const key=Object.keys(outputTabs)[i]
   b.hidden=key==='centered'?!current.available?.includes(key):!has(key)
 })
 $('cropProof').hidden=true
 const first=has('poster')?tabs[1]:tabs.find(b=>!b.hidden)
 $('art').hidden=$('saveArt').hidden=!first
 if(first)first.click()
}
$('copyArt').onclick=async()=>{
 try{await navigator.clipboard.writeText($('artText').value);$('copyArt').textContent='已复制'}
 catch{$('artText').select();$('copyArt').textContent='已选中，请手动复制'}
}
function historyList(){
 $('history').replaceChildren(...store.map(x=>new Option(x.copy.title+'　·　'+x.provider+(x.painted?' + 千问绘图':'')+'　'+x.time,x.id)))
 show()
}
function clearReflow(){
 $('arranger').open=false
 $('replaceHero').value=''
 $('retheme').value='keep'
 $('relayout').value='keep'
 $('redecorate').value='keep'
 $('gallery').open=false
 $('photos').value=$('caption').value=''
 $('pairPhotos').checked=false
 $('articleOnly').checked=false
}
$('history').onchange=()=>{clearReflow();show()}
$('reflow').onclick=()=>run(async()=>{
 const file=$('replaceHero').files[0]
 const request={...destinations?.payload(true),id:current.id,theme:$('retheme').value,layout:$('relayout').value,decoration:$('redecorate').value,articleOnly:$('articleOnly').checked}
 if(current.gallery?.length){
   request.editPhotos=[...$('attached').children].map(row=>({
     asset:row.dataset.asset,after:row.querySelector('select').value,
     caption:row.querySelector('[type=text]').value,remove:row.querySelector('[type=checkbox]').checked
   }))
 }
 const photos=[...$('photos').files]
 if(photos.length){
   if(!$('after').value)throw Error('请选择照片插入的段落')
   if(photos.length>6||photos.some(f=>!['image/png','image/jpeg'].includes(f.type))||
       photos.reduce((sum,f)=>sum+f.size,file?.size||0)>10000000)throw Error('请选择 1–6 张 JPG 或 PNG，所有上传图片合计不超过 10 MB')
   const payload=await Promise.all(photos.map(f=>new Promise((resolve,reject)=>{
     const r=new FileReader();r.onerror=()=>reject(Error('无法读取图片'));r.onload=()=>resolve(r.result.split(',')[1]);r.readAsDataURL(f)
   })))
   request.gallery={photos:payload,after:$('after').value,pair:$('pairPhotos').checked,caption:$('caption').value.trim()}
 }else if($('caption').value.trim())throw Error('请为图注选择图片')
 if(file){
   if(file.size>10000000||!['image/png','image/jpeg'].includes(file.type))throw Error('请选择 10 MB 以内 JPG 或 PNG')
   const reader=new FileReader()
   await new Promise((ok,no)=>{reader.onload=ok;reader.onerror=no;reader.readAsDataURL(file)})
   request.image=reader.result.split(',')[1]
 }
 const item=await post('/reflow',request)
 save(item)
 $('title').scrollIntoView({block:'center'})
},'正在本机校验原稿并重新排版…')

function route(){
 const preview=location.hash==='#preview'
 $('create').hidden=preview;$('preview').hidden=!preview
 for(const a of document.querySelectorAll('nav a'))a.classList.toggle('active',a.hash===(preview?'#preview':'#create'))
 window.scrollTo(0,0)
}
window.onhashchange=route
$('edit').onclick=()=>{sessionStorage.reviewJob=JSON.stringify(current);location.href='index.html#edit'}
$('paint').onchange=()=>{
 const enabled=$('paint').checked
 $('localArt').hidden=enabled
 $('brief').hidden=!enabled
 suggestArt()
 $('confirm').checked=false
}
function currentFacts(){
 const facts=Object.fromEntries([...fields,'mode'].map(k=>[k,$(k).value.trim()]))
 facts.confirmed=$('confirm').checked
 facts.credit_check=creditCheck
 if(sourceDemo)facts.demo=true
 return facts
}
$('create').onsubmit=e=>{
 e.preventDefault()
 run(async()=>{
 const facts=currentFacts()
 const result=await post('/generate',{...destinations?.payload(false),...voicePanel?.payload(),ai:$('ai').checked,guided:!$('guidedOption').hidden&&$('guided').checked,localWriter:hasLocalWriter&&$('localWriter').checked,readerQuestion:!$('questionOption').hidden&&$('readerQuestion').checked,lineEditing:!$('lineOption').hidden&&$('lineEditing').checked,lineStrategy:$('shortOption').hidden?'joint':$('shortStrategy').value,workshopLora:!$('workshopOption').hidden&&$('workshopLora').checked,layout:$('layout').value,decoration:$('decoration').value,style:$('style').value,theme:$('paint').checked?'auto':theme,image:$('paint').checked?'':image,paint:$('paint').checked,direction:$('direction').value,facts})
 save(result)
 },$('guided').checked?'正在分别检查推文和海报，导出后将回读成稿，请勿重复提交…':$('paint').checked?'正在起草、核查并绘制主视觉，请勿重复提交…':'正在起草、核查并排版，请稍候…')
}
function save(x){
 clearReflow()
 x.time=new Date().toLocaleString()
 store.unshift(x);historyList();location.hash='preview';route()
 try{localStorage.studioHistory=JSON.stringify(store.slice(0,40))}catch{$('warnings').textContent+='\n浏览器空间不足，作品仍保存在本机输出目录。'}
}
historyList();route();update()
if(location.protocol==='file:')message('请双击同目录的 启动创作中心.command（Mac）或 start.bat（Windows）。')
else fetch('/status').then(r=>r.json()).then(s=>{
 if(s.version!=='2.2'||!s.layoutProof||!s.chapterArt){
   message('此窗口仍连接旧后台。请运行新版启动脚本，再使用自动打开的页面。')
   $('submit').disabled=true
   return
 }
 $('version').textContent='v'+s.version+' · 试排'
 if(s.illustrations){
   Object.assign(scenes,s.illustrations)
   buttons('themes',s.illustrations,pickArt,'scene')
   for(const [key,label] of Object.entries(s.illustrations))$('retheme').append(new Option(label,key))
   canSuggest=true;browseArt(artGroup);suggestArt()
 }
 fetch('/formats').then(r=>{if(!r.ok)throw Error();return r.json()}).then(c=>{destinations=installDestinations(c)})
   .catch(()=>message('未载入定制格式。请用新版启动脚本重开创作中心。'))
 $('guidedOption').hidden=!s.guidance
 if(s.guidance&&s.sampleVoice)voicePanel=installVoice($,post,run)
 if(s.editor==='sqtp.editor.v1')installCopyDesk($,post,save,()=>({
   facts:currentFacts(), ...destinations?.payload(false), ...voicePanel?.payload(),
   layout:$('layout').value,decoration:$('decoration').value,style:$('style').value,theme
 }))
 hasLocalWriter=!!s.localWriter
 hasWorkshop=!!s.workshopLora
 hasLines=!!s.lineEditing
 hasQuestion=!!s.questionAdapter
 if(hasLocalWriter)$('writerName').textContent=s.localWriter
 fetch('/projects').then(r=>r.json()).then(items=>{
   const missing=items.filter(x=>!store.some(y=>y.id===x.id))
   if(missing.length){
     store.push(...missing)
     historyList()
   }
 }).catch(()=>{})

 $('paint').disabled=!s.paint
 if(s.paint)$('paintHint').textContent='按活动内容生成配图，自动匹配版面颜色'
 if(s.textProvider==='compatible')apiName='自定义写作接口'
 $('apiName').textContent=s.ai?'使用'+apiName:'使用写作接口（未配置）'
 $('ai').disabled=!s.ai
 $('ai').checked=false
 update()
})
if(sessionStorage.revised){const item=JSON.parse(sessionStorage.revised);sessionStorage.removeItem('revised');save(item)}
function installDestinations(catalog){
 const dialog=$('readingDialog'),controls=[]
 let active,editing
 const traditional='沿用版式原设置'
 function bind(reuse){
   const pick=$(reuse?'reReaderSelect':'readerSelect'),layout=$(reuse?'relayout':'layout')
   const hint=$(reuse?'reflowFormat':'createFormat'),guide=$(reuse?'reflowGuide':'readingGuide')
   const decorate=$(reuse?'redecorate':'decoration')
   const group=document.createElement('optgroup')
   group.label='手机图文'
   for(const [key,[title,recipe]] of Object.entries(catalog.editions)){
     group.append(new Option(title+' · '+({feature:'主题插画题签',letter:'先问后答',guide:'先看参与条件',album:'图注与现场'})[key],key))
   }
   layout.querySelector('option[value="mobile"]').after(group)
   const base=()=>reuse&&current?.palette?.reader
   let session=null, saved=[]
   function list(id){
     saved=ReaderEditor.saved(catalog)
     pick.replaceChildren(new Option(reuse?'沿用原稿投稿格式':traditional,'keep'))
     if(reuse)pick.add(new Option('清除投稿规范，按版式默认值','clear'))
     for(const [key,p] of Object.entries(catalog.presets))pick.add(new Option(p.name,key))
     if(saved.length){
       const savedGroup=document.createElement('optgroup');savedGroup.label='本机已存'
       saved.forEach((p,i)=>savedGroup.append(new Option(p.name,'saved'+i)))
       pick.append(savedGroup)
     }
     if(session)pick.add(new Option(session.name+' · 本次设置','custom'))
     pick.value=id
     if(!pick.value)pick.value='keep'
   }
   function profile(){
     if(pick.value==='keep')return base()
     if(pick.value==='clear')return null
     if(pick.value==='custom')return session
     if(pick.value.startsWith('saved'))return saved[Number(pick.value.slice(5))]
     return ReaderEditor.presets(catalog,pick.value)
   }
   function refresh(){
     const id=layout.value==='keep'?current?.palette?.layout:layout.value
     const mobile=id==='mobile'||Object.hasOwn(catalog.editions,id)
     const p=profile()||(mobile?ReaderEditor.presets(catalog,'club'):null)
     hint.textContent=p?p.name+'　正文 '+p.size+' px，行距 '+p.leading+' 倍，页边距 '+p.inset+' px。尾标 '+p.creditSize+' px，'+({left:'左',right:'右',center:'居中'})[p.creditAlign]+(p.creditAlign==='center'?'。':'对齐。'):'选投稿对象可固定字号、间距、图片空行和尾标。与主办方分开设置。'
     const rec=catalog.editions[id]
     guide.textContent=rec?rec[1]:p?(id==='auto'||id==='mobile'?'根据稿型和内容选择图文专刊、社团来信、到场指南或现场图录。':'保留所选版式的内容顺序，按投稿格式重排标题、正文、配图和署名。'):'邀约和速览只前移完整的活动信息小节，导出后仍能用原稿重排。'
     decorate.closest('label').hidden=!!p
     if(!reuse)$('decorHint').hidden=!!p
   }
   const controlsForMode={
     async edit(){
       let p=profile()
       if(reuse&&pick.value==='keep'&&current?.available?.includes('format')){
         const response=await fetch('/out/'+current.id+'/format')
         if(!response.ok)throw Error('无法读取原稿投稿格式，请换一版后重试')
         p=await response.json()
       }
       editing=controlsForMode
       active=ReaderEditor.mount($('readerPanel'),catalog,p||ReaderEditor.presets(catalog,'club'),()=>{})
       dialog.showModal();dialog.scrollTop=0
     },
     apply(p){session=p;list('custom');refresh();if(!reuse)$('confirm').checked=false},
     reset(){session=null;list('keep');refresh()},
     payload(){
       if(pick.value==='keep')return {}
       return {reader:profile()}
     },
     sync(){
       if(pick.value.startsWith('saved')){session=profile();list('custom')}
       else list(pick.value)
       refresh()
     }
   }
   list('keep');refresh()
   pick.onchange=refresh;layout.addEventListener('change',refresh)
   $(reuse?'editReReader':'editReader').onclick=()=>controlsForMode.edit().catch(e=>message(e.message))
   $(reuse?'destReflow':'destCreate').hidden=false
   return controlsForMode
 }
 controls.push(bind(false),bind(true))
 $('useReader').onclick=()=>{
   try{editing.apply(active.value());dialog.close()}catch(e){active.message(e.message,true)}
 }
 $('dropReader').onclick=()=>dialog.close()
 dialog.onclose=()=>{controls.forEach(x=>x.sync());$('readerPanel').replaceChildren();active=null}
 return {onProject(){controls[1].reset()},payload(reuse){return controls[reuse?1:0].payload()}}
}
