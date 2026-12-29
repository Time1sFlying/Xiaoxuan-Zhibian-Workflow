/* A private, text-only rehearsal. No network beyond the same-origin local server.
   Model replies are retained only while this dialog is open. */
'use strict'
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
   const notes=[g.scene_opening?.reason,g.reader_question?.reason,g.writing?.issue,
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
