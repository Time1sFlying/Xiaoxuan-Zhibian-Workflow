'use strict'
const $=id=>document.getElementById(id)
const {pages,assets,catalog,fonts,units}=JSON.parse($('data').textContent)
let page,editor,base,choice=0
const standalone=location.protocol==='file:'&&pages.every(p=>p.wordFields)
const mobile=matchMedia('(max-width:680px)')
function tagged(tag,text){const el=document.createElement(tag);el.textContent=text;return el}
function shell(open){
 $('settings').classList.toggle('open',open)
 $('toggle').setAttribute('aria-expanded',String(open))
 if(open) $('closeSettings').focus({preventScroll:true})
}
$('toggle').onclick=()=>shell(true)
$('closeSettings').onclick=()=>shell(false)
window.addEventListener('keydown',e=>{if(e.key==='Escape')shell(false)})
function profileFor(p){
 const v={...p.profile}
 for(const [k,key] of [['headerImage','brandTop'],['footerImage','brandBottom']])if(p.media[key])v[k]=assets[p.media[key]].split(',')[1]
 return v
}
function credits(article,v){
 // Render from the original roles so switching back restores the exact names.
 for(const org of article.querySelectorAll('[data-credit=org]')){
   org.textContent=({org:'组织名称丨',host:'主办单位丨',plain:''})[v.orgLabel]+org.dataset.value
 }
 if(!page.creditSlots)return
 const existing=article.querySelectorAll('[data-credit]:not([data-credit=org])')
 const anchor=article.querySelector('[data-asset=brandBottom]')
 const rows=document.createDocumentFragment()
 for(const {label,name} of page.creditSlots){
   if(name==='待填'&&(v.missing==='omit'||(v.missing==='auto'&&
       (page.omitBlankCredits||(v.preset==='yunfeng'&&label==='审核')))))continue
   const picture=label==='摄影'
   const row=tagged('p',(picture?v.photoLabel:label)+'丨'+name)
   row.dataset.kind='credit';row.dataset.credit=picture?'picture':'name';row.dataset.value=name
   rows.append(row)
 }
 for(const row of existing)row.remove()
 article.insertBefore(rows,anchor)
}
function apply(v){
 if(standalone)portableCheck.clear()
 $('printed').hidden=true
 const article=$('paper').querySelector('article')
 for(const k of [...Object.keys(units),'alignment','leading','color','before','after','creditAlign','creditLeading','creditColor']){
   article.style.setProperty('--m-'+k,v[k]+(units[k]||''))
 }
 article.style.setProperty('--m-font',fonts[v.font])
 credits(article,v)
 for(const [k,key,label] of [['headerImage','brandTop','固定头图'],['footerImage','brandBottom','固定尾图']]){
   const el=article.querySelector('[data-asset="'+key+'"]')
   if(!v[k]){el?.remove();continue}
   let fig=el
   if(!fig){
     fig=document.createElement('figure');fig.dataset.asset=key;fig.dataset.kind='image';fig.dataset.reading='brand'
     const img=new Image();img.alt=label;fig.append(img)
     if(k==='headerImage')article.querySelector('[data-masthead]').after(fig)
     else article.append(fig)
   }
   const src=ReaderEditor.imageSrc(v[k])
   if(fig.firstChild.getAttribute('src')!==src)fig.firstChild.src=src
 }
 for(const h of article.querySelectorAll('h2[data-asset]')){
   const title=h.dataset.originalTitle||h.dataset.band
   h.dataset.originalTitle=title
   if(v.titles==='text'||v.heading!==base.heading){h.removeAttribute('data-band');h.textContent=title}
   else if(!h.querySelector('img')){
     h.dataset.band=title
     const img=new Image();img.alt=title;img.src=assets[page.media[h.dataset.asset]]
     h.replaceChildren(img)
   }
 }
 $('changes').hidden=Object.keys({...base,...v}).every(k=>v[k]===base[k])
 const redraw=v.titles!=='text'&&(v.titles!==base.titles||v.heading!==base.heading)
 if(standalone){
   $('changes').textContent='点「离线存 Word」带走当前设置。小标题按可编辑文字导出，核对清单仍对应原稿。'
   return
 }
 $('changes').textContent=(redraw?'更改题签或字号后先显示文字，重排时绘制可用的题签。':'现在是试调效果。')+
   ($('reprint').hidden?'导出格式后用原稿重排，更新 Word 和核对清单。':'点「按此格式另存 Word」，更新文件和核对清单。')
}
function showReport(report){
 const list=$('checks')
 list.replaceChildren()
 for(const [key,label] of [['pending','待补与核对'],['overrides','调整项'],['checked','已检查'],['manual','人工检查']]){
   if(!report[key]?.length)continue
   const group=document.createElement('details'),ul=document.createElement('ul')
   group.className=key;group.open=key==='pending'
   group.append(tagged('summary',label+' · '+report[key].length),ul)
   for(const s of report[key])ul.append(tagged('li',s))
   list.append(group)
 }
}
function select(i){
 const pinned=$('pin').checked&&editor?editor.value():null
 choice=i;page=pages[i];base=profileFor(page)
 $('pagePicker').value=String(i)
 ;[...$('items').children].forEach((b,n)=>b.setAttribute('aria-pressed',String(n===i)))
 $('hint').textContent=page.hint
 $('note').textContent=page.report.advice||''
 $('note').hidden=!page.report.advice
 $('paper').innerHTML=page.article
 for(const figure of $('paper').querySelectorAll('[data-asset]'))figure.querySelector('img').src=assets[page.media[figure.dataset.asset]]
 const state=pinned||base
 if(!editor)editor=ReaderEditor.mount($('editor'),catalog,state,apply)
 else editor.set(state,true)
 apply(state)
 showReport(page.report)
 $('downloads').replaceChildren()
 $('files').hidden=!page.links.proof
 for(const [key,label] of [['proof',page.links.styled?'切换秀米风格 ↗':'Word 导入预估 ↗'],['styled','秀米排版稿 ↓'],['word','带图 Word ↓'],['light','轻量可编辑稿 ↓']]){
   const link=page.links[key]
   if(!link)continue
   const a=tagged('a',label);a.href=link
   if(key==='proof'){
     a.href+=page.links.styled?'#styled':'#compare';a.target='_blank';a.rel='noopener';$('previewButton').href=a.href
   }else a.download=key==='styled'?'秀米排版稿.docx':page.links.project?(key==='word'?'秀米稿.docx':'秀米轻量稿.docx'):link.split('/').pop()
   $('downloads').append(a)
 }
 $('previewButton').hidden=!page.links.proof
 document.title=page.label+' · 手机试读'
 window.scrollTo(0,0)
}
pages.forEach(({label},i)=>{
 const btn=document.createElement('button')
 btn.append(tagged('span',String(i+1).padStart(2,'0')),tagged('span',label))
 btn.firstChild.className='index';btn.onclick=()=>select(i);$('items').append(btn)
 $('pagePicker').add(new Option(label,String(i)))
})
if(pages.length===1){
 $('items').hidden=$('pagePicker').hidden=$('retain').hidden=true
 $('heading').textContent='本稿版式';$('one').textContent=pages[0].label;$('one').hidden=false
}
$('pagePicker').onchange=e=>select(Number(e.target.value))
function size(){
 const n=Number($('width').value)
 $('paper').style.width=n+'px'
 const w=$('paper').offsetWidth
 for(const o of $('width').options)o.textContent=o.value+' px'
 if(w<n)$('width').selectedOptions[0].textContent=n+' → '+w+' px'
}
for(const o of $('width').options){o.value=o.textContent;o.textContent+=' px'}
$('width').onchange=size
window.addEventListener('resize',size)
$('start').onclick=()=>window.scrollTo(0,0)
$('middle').onclick=()=>($('paper').querySelector('h2,[data-kind=fact],[data-kind=paragraph]:not([data-reading])')||$('paper')).scrollIntoView({block:'start'})
$('end').onclick=()=>($('paper').querySelector('[data-kind=credit]')||$('caption')).scrollIntoView({block:'center'})
$('guideFile').onclick=()=>{
 try{
   const v=editor.value(),article=$('paper').querySelector('article')
   const label=key=>catalog.fields.find(([id])=>id===key)[3][v[key]]
   const spec=catalog.presets[v.preset]
   const intro=[v.name+'　/　秀米设置单',spec.source,spec.url||'',spec.note].filter(Boolean)
   const lines=[...intro,'','在秀米另填标题与摘要',article.querySelector('h1').textContent,page.summary,'',
      '导入 Word 后逐项核对',
      '正文　'+v.size+' px，'+label('font')+'，'+v.color+'，'+label('alignment'),
      '行距　'+v.leading+' 倍，字距 '+v.tracking+' px，段距 '+v.gap+' px，正文左右各 '+v.inset+' px，首行缩进 '+v.indent+' 字',
      '小标题　'+v.heading+' px，'+label('titles')+'。插画题签可换用轻量稿修改。',
      '图片　居中，左右各 '+v.figureInset+' px。图文间图前 '+v.before+' 行，图后 '+v.after+' 行，图注 '+v.caption+' px。',
      '尾标　'+v.creditSize+' px，'+v.creditColor+'，'+label('creditAlign')+'，行距 '+v.creditLeading+' 倍，字距 '+v.creditTracking+' px，左右各 '+v.creditInset+' px',
      ...[...article.querySelectorAll('[data-credit]')].map(el=>el.textContent),'','发布前人工确认',
      '封面　'+label('cover')+'。核对裁切、授权和报名入口。']
   if(v.requireEnds==='yes'||v.headerImage||v.footerImage)lines.push('固定头图'+(v.headerImage?'已选':'未选')+'，尾图'+(v.footerImage?'已选':'未选')+'。核对最新版本及使用权限。')
   if(v.teacher==='yes')lines.push('责任编辑须为指导老师，核实署名及审核情况。')
   if(v.punctuation==='yes')lines.push('核对中文标点，保留网址、时间和英文格式。')
   if(v.preset==='yunfeng')lines.push('确认当期指南、预约时间和审核截图。')
   if(v.reminders)lines.push(v.reminders)
   lines.push('请对照最新导出的 Word 和秀米手机试读。此单记录的是当前设置，未修改已下载文件。')
   ReaderEditor.saveBlob(new Blob(['\ufeff'+lines.join('\n')+'\n'],{type:'text/plain;charset=utf-8'}),v.name+'-秀米设置单.txt')
 }catch(e){editor.message(e.message,true)}
}
$('exportPage').onclick=()=>{
 const doc=document.implementation.createHTMLDocument('手机试读 · '+page.label)
 const meta=doc.createElement('meta');meta.name='viewport';meta.content='width=device-width, initial-scale=1';doc.head.append(meta)
 const cs=doc.createElement('meta');cs.setAttribute('charset','utf-8');doc.head.prepend(cs)
 doc.documentElement.lang='zh-CN'
 doc.head.append(tagged('style','body{margin:0;background:white}.m-article{max-width:'+$('width').value+'px;margin:auto}'+$('article-css').textContent))
 doc.body.append($('paper').firstElementChild.cloneNode(true))
 ReaderEditor.saveBlob(new Blob(['<!DOCTYPE html>\n'+doc.documentElement.outerHTML],{type:'text/html;charset=utf-8'}),'手机试读-'+page.label+'.html')
}
// In a portable file, the active style stays in this tab. Do not contact a studio server.
if(standalone){
 const btn=$('reprint'),state=$('printed')
 btn.hidden=false
 btn.textContent='离线存 Word'
 btn.title='按当前字号、空行与尾标导出。题签转为可编辑小标题。'
 $('wordHint').textContent='「离线存 Word」直接嵌入插图，用文字小标题和分隔线。纸面分页与试读不同。另存格式后，仍可在创作中心重排原稿。'
 btn.onclick=async()=>{
   const title=page.label
   btn.disabled=true
   state.textContent='正在本机整理稿件和插图…'
   state.hidden=false
   try{
     const result=await portableCheck.exportFile($('paper').querySelector('article'),page.wordFields,editor.value())
     if(!result){state.textContent='设置或试读稿已切换，未下载。请按新格式重新导出。';return}
     ReaderEditor.saveBlob(result.file,('秀米可编辑稿-'+title).replace(/[\\/:*?"<>|]/g,'_')+'.docx')
     state.textContent=result.message
     if(result.open){
       const link=tagged('button','校对这份 Word')
       link.onclick=result.open
       state.append(link)
     }
   }catch(e){
     state.textContent='未生成 Word。'+e.message
   }finally{btn.disabled=false;state.hidden=false}
 }
}
// Only an active local project may use a server to create a new edition.
const project=location.pathname.match(/^\/out\/([a-f0-9]{32})\/phone$/)
const localBook=location.pathname.startsWith('/compare/')&&pages.every(p=>/^[a-f0-9]{32}$/.test(p.links.project))
if((project||localBook)&&location.protocol==='http:'&&location.hostname==='127.0.0.1'){
 $('reprint').hidden=false
 $('reprint').onclick=async()=>{
   const state=$('printed'),btn=$('reprint')
   btn.disabled=true
   state.hidden=false;state.textContent='正在重排原文和本地图片，原稿会保留…'
   try{
     const submitted=page
     const payload={id:project?project[1]:submitted.links.project,reader:editor.value(),articleOnly:true}
     const response=await fetch('/reflow',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
     const result=await response.json()
     if(!response.ok||!/^[0-9a-f]{32}$/.test(result.id)||!result.available?.includes('word'))throw Error(result.error||'未取得 Word，请检查创作中心')
     state.textContent= '已另存 '+submitted.label+'。'
     for(const [key,title] of [['word','下载 Word'],['styled','秀米排版稿'],['lite','可改标题版'],['proof','看导入预估'],['phone','新稿试读']]){
       if(!result.available.includes(key))continue
       const link=tagged('a',title);link.href='/out/'+result.id+'/'+key
       if(['word','lite','styled'].includes(key))link.download=key==='styled'?'秀米排版稿.docx':key==='word'?'秀米带图稿.docx':'秀米轻量稿.docx'
       else{link.target='_blank';link.rel='noopener';if(key==='proof')link.href+='#compare'}
       state.append(link)
     }
     const compare=tagged('a','对照改前改后')
     compare.href='/compare/'+payload.id+','+result.id;compare.target='_blank';compare.rel='noopener';state.append(compare)
   }catch(e){state.textContent='重排未完成。'+e.message}
   finally{btn.disabled=false;state.hidden=false}
 }
}
// A gallery can link directly to the corresponding public sample.
const sample=standalone&&/^#sample=([1-8])$/.exec(location.hash)
select(sample&&Number(sample[1])<=pages.length?Number(sample[1])-1:0);size()
