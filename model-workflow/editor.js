/* A private, text-only rehearsal. No network beyond the same-origin local server.
   Model replies are retained only while this dialog is open. */
'use strict'
function describeClub(c){
 if(!c)return ''
 const parts=[c.genre+'稿']
 if(c.mode==='rules')parts.push('按本地资料编排')
 else if(c.source!=='writer')parts.push('正文回到资料稿')
 else parts.push('写手正文 '+(c.paragraphs||0)+' 段')
 if(c.cards)parts.push((c.verified?'已在成稿核对 ':'请核对 ')+c.cards+' 组原文条件')
 if(c.marked)parts.push('选材时标记了 '+c.marked+' 句重点')
 if(c.layoutNotes?.length)parts.push(c.layoutNotes.join('，'))
 if(c.restoredCards?.length)parts.push('自动补回 '+c.restoredCards.length+' 组')
 if(c.repairCalls)parts.push('返修一次，采用 '+(c.accepted?.length||0)+' 处')
 if(c.omitted?.length)parts.push('另有 '+c.omitted.length+' 处未采用')
 if(c.voice?.length)parts.push('参考了'+c.voice.join('、'))
 return parts.join('，')+'。'
}
function describeDevelopment(d){
 if(!d)return ''
 const result=d.added?'增补 '+d.added+' 段，共 '+d.characters+' 字。':d.limit?'本次保留短稿。':d.reason+'，保留短稿。'
 return result+(d.compact?'为减少手机末行落单，选用了更紧凑的说法。':'')+(d.skipped?'略过的原因有 '+Object.keys(d.skipped).join('、')+'。':'')
}
function installCopyDesk($,post,save,buildJob){
 const dialog=$('copyDesk'),pages=dialog.querySelector('.deskPages')
 let base,job,pending,busy=false
 $('tryCopy').hidden=false
 function error(text){
   $('deskError').textContent=text
   $('deskError').hidden=!text
 }
 function render(draft){
   $('deskSource').textContent=draft.source==='rules'?'资料稿 · 本地编排':'试写稿 · 已核对 '+draft.answered+' 个答复'
   $('deskHeadline').textContent=draft.copy.title
   const body=$('deskBody')
   body.replaceChildren()
   const changes=developmentRows(draft)
   let pos=0
   for(const row of draft.copy.body.split('\n')){
     if(!row.trim())continue
     const el=document.createElement(row.startsWith('## ')?'h4':row.startsWith('> ')?'blockquote':'p')
     for(const piece of row.replace(/^(?:## |>\s*)/,'').split(/(\*\*[^*]+\*\*)/)){
       if(piece.startsWith('**')&&piece.endsWith('**')){
         const b=document.createElement('b')
         b.textContent=piece.slice(2,-2)
         el.append(b)
       }else el.append(piece)
     }
     if(changes?.marks.has(pos))el.className='newParagraph'
     pos++
     body.append(el)
   }
   body.parentElement.scrollTop=0
   const items=[...draft.errors,...draft.warnings]
   $('deskReview').hidden=!items.length
   $('deskReview').open=!!draft.errors.length
   $('deskNotes').replaceChildren(...items.map(s=>{
     const li=document.createElement('li');li.textContent=s;return li
   }))
   const g=draft.guidance
   const notes=[describeClub(g.club),describeDevelopment(g.sections?.development),changes?'浅绿色标出了新增段落。':'',g.scene_opening?.reason,g.reader_question?.reason,g.writing?.issue,
     g.interrupted?'答复未完成，已保留可用的资料稿。':''].filter(Boolean)
   $('deskDecision').textContent=notes.join('\n')
   $('deskDecision').hidden=!notes.length
 }
 function show(next,result){
   job=next;pending=result.task
   const rules=result.source==='rules'
   if(!pending)render(result)
   $('deskSettings').hidden=!rules
   $('deskReset').hidden=rules
   $('deskTask').hidden=!pending
   $('deskExport').hidden=!!pending||result.state!=='ready'
   $('deskReply').value=''
   $('deskPrompt').value=pending?.prompt||''
   $('deskCopy').textContent='复制任务'
   if(pending){
     $('deskTaskLabel').textContent='第 '+pending.number+' 个任务'
     $('deskStatus').textContent='按任务试写，核对后再看成稿'
     $('deskDecision').hidden=$('deskReview').hidden=true
   }else if(rules){
     $('deskStatus').textContent='先读一遍，再决定改哪里'
   }else{
     $('deskStatus').textContent=result.answered?'答复已核对，请通读全文':'已有材料足够，未额外出题'
   }
 }
 async function runDesk(action){
   if(busy)return
   busy=true;pages.inert=true;dialog.setAttribute('aria-busy','true')
   error('')
   try{await action()}catch(e){error(e.message)}
   finally{busy=false;pages.inert=false;dialog.removeAttribute('aria-busy')}
 }
 async function preview(next){
   const draft=await post('/editor/preview',next)
   show(next,draft)
 }
 function reset(){
   const ask=$('deskQuestion').checked
   const strategy=$('deskStrategy').value
   const next={...base,source:'rules',readerQuestion:ask,lineStrategy:strategy==='focus'?'joint':strategy}
   $('deskExport').hidden=true
   return preview(next)
 }
 $('tryCopy').onclick=()=>{
   if(busy||!$('create').reportValidity())return
   base=buildJob()
   for(const option of $('deskStrategy').querySelectorAll('[value="sections"],[value="developed"]')){
     option.hidden=option.disabled=base.facts.mode!=='预告'
   }
   $('deskStrategy').value=$('shortOption').hidden?'scene':$('shortStrategy').value
   $('deskQuestionRow').hidden=base.facts.mode!=='预告'
   $('deskQuestion').checked=!$('deskQuestionRow').hidden&&$('readerQuestion').checked
   $('deskReset').hidden=$('deskTask').hidden=$('deskReview').hidden=$('deskDecision').hidden=true
   $('deskSettings').hidden=false
   $('deskStatus').textContent='正在整理已核对的资料…'
   dialog.showModal()
   runDesk(reset)
 }
 $('deskStrategy').onchange=$('deskQuestion').onchange=$('deskReset').onclick=()=>runDesk(reset)
 $('deskBegin').onclick=()=>runDesk(()=>preview({...base,source:'answers',answers:[],
    lineStrategy:$('deskStrategy').value,readerQuestion:$('deskQuestion').checked}))
 $('deskCopy').onclick=async()=>{
   try{
     await navigator.clipboard.writeText($('deskPrompt').value)
     $('deskCopy').textContent='已复制'
   }catch{
     $('deskPrompt').select()
     error('已选中任务全文，请按 ⌘C 或 Ctrl+C 复制。')
   }
 }
 $('deskNext').onclick=()=>runDesk(()=>{
   const reply=$('deskReply').value.trim()
   if(!reply)throw Error('请先粘贴模型返回的 JSON。也可以回到资料稿。')
   // Send the raw string so duplicate keys cannot silently change a choice.
   return preview({...job,answers:[...job.answers,{id:pending.id,reply}]})
 })
 $('deskExport').onclick=()=>runDesk(async()=>{
   const status=$('deskStatus'),prior=status.textContent
   status.textContent='正在排版、配图并核对 Word…'
   try{
     const result=await post('/editor/export',job)
     dialog.close()
     save(result)
   }finally{status.textContent=prior}
 })
 dialog.oncancel=e=>{if(busy)e.preventDefault()}
 $('deskClose').onclick=()=>{if(!busy)dialog.close()}
 dialog.onclose=()=>{
   base=job=pending=null
   for(const id of ['deskPrompt','deskReply'])$(id).value=''
   for(const id of ['deskSource','deskBody','deskHeadline','deskNotes','deskDecision'])$(id).replaceChildren()
 }
}


// Only a verified position from this exact, final copy can be omitted. No
// model output, URL parameter or user-pasted string is interpreted as HTML.
function developmentRows(project){
 const d=project.guidance?.sections?.development
 if(!d?.added||!Array.isArray(d.positions)||d.positions.length!==d.added||d.added>2)return null
 const rows=project.copy.body.split(/\r?\n/).filter(row=>row.trim())
 const marks=new Set(d.positions)
 if(marks.size!==d.added||[...marks].some(i=>!Number.isInteger(i)||i<1||i>=rows.length||
    /^(?:[#>*-]|时间　|地点　|对象　|报名　)/.test(rows[i])||rows[i]===project.facts?.name))return null
 if([...marks].reduce((sum,i)=>sum+[...rows[i]].length,0)!==d.characters)return null
 return {rows,marks}
}

function showDevelopment($,project,enterReview){
 const data=developmentRows(project)
 const panel=$('lengthPanel'),article=$('lengthText')
 panel.open=false
 panel.hidden=!data
 article.replaceChildren()
 $('lengthFull').onclick=$('lengthShort').onclick=$('lengthEdit').onclick=null
 panel.ontoggle=null
 if(!data)return
 const {rows,marks}=data,d=project.guidance.sections.development
 const first=Math.min(...marks)
 const short=rows.filter((row,i)=>!marks.has(i)).join('\n\n')
 $('lengthSummary').textContent='对照长短稿　·　多了 '+d.added+' 段，'+d.characters+' 字'
 const fragments=rows.map((row,i)=>{
   const heading=row.startsWith('## ')
   const el=document.createElement(heading?'h4':'p')
   el.textContent=row.replace(/^(?:## |> )/,'').replaceAll('**','')
   if(marks.has(i)){
     el.className='newParagraph'
     el.setAttribute('aria-label','新增段落　'+el.textContent)
   }
   return el
 })
 article.replaceChildren(...fragments)
 const locate=()=>{
   if(!panel.open)return
   let start=fragments[first-1]
   const header=fragments.slice(0,first).reverse().find(el=>el.tagName==='H4')
   const last=fragments[first].hidden?start:fragments[first]
   if(header&&last.getBoundingClientRect().bottom-header.getBoundingClientRect().top<article.clientHeight-40)start=header
   article.scrollTop+=start.getBoundingClientRect().top-article.getBoundingClientRect().top-18
 }
 function read(full){
   for(const i of marks)fragments[i].hidden=!full
   $('lengthFull').setAttribute('aria-pressed',String(full))
   $('lengthShort').setAttribute('aria-pressed',String(!full))
   $('lengthInfo').textContent=full?'浅绿色标出本次新增的细节。':'已收起新增段落，原标题、活动安排和报名信息都保留。'
   $('lengthEdit').textContent=full?'用展开稿进入审稿台':'用短稿进入审稿台'
   $('lengthEdit').onclick=()=>enterReview(full?project:{...project,copy:{...project.copy,body:short}})
   locate()
 }
 $('lengthFull').onclick=()=>read(true)
 $('lengthShort').onclick=()=>read(false)
 panel.ontoggle=locate
 read(true)
}
