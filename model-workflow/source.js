/* In-memory source navigation. The source stays in its textarea. */
window.connectSourceNotes=function($,fields,sync){
 const source=$('source'),target=$('sourceTarget'),panel=$('sourceProof')
 const labels={name:'活动名称',account:'主办单位',date:'时间',place:'地点',signup:'报名方式',
               detail:'活动内容',audience:'活动对象',deadline:'报名截止'}
 let undo=null,range=null
 const selected=()=>source.value.slice(source.selectionStart,source.selectionEnd).trim()
 for(const field of fields)target.add(new Option(labels[field],field))
 function status(text,canUndo=false){
   $('choiceStatus').hidden=!text
   $('choiceLabel').textContent=text
   $('sourceUndo').hidden=!canUndo
 }
 function current(){
   const text=selected()
   $('selectionRow').hidden=!text
   if(!text)return
   $('selectionHint').textContent='已选 '+[...text].length+' 字'
   $('sourceApply').textContent=$(target.value).value?'替换这一栏':'填入'
 }
 function onSelection(){
   if(document.activeElement!==source)return
   if(!range||range.start!==source.selectionStart||range.end!==source.selectionEnd){
     range=null
     if(selected().includes('\n'))target.value='detail'
   }
   current()
 }
 function bounds(ref){
   const lines=source.value.split('\n')
   if(ref.line<1||ref.end>lines.length||ref.end<ref.line)return
   const offset=lines.slice(0,ref.line-1).reduce((n,s)=>n+s.length+1,0)
   const last=lines.slice(ref.line-1,ref.end).join('\n').length
   const start=offset+(ref.left??0),end=offset+(ref.right??last)
   if(end<=start||start<offset||end>offset+last)return
   return {start,end}
 }
 function jump(ref){
   const pos=bounds(ref)
   if(!pos)return
   const {start,end}=pos
   source.focus({preventScroll:true})
   range={start,end}
   source.setSelectionRange(start,end)
   source.scrollIntoView({block:'center'})
   target.value=ref.field
   current()
 }
 function clear(){
   undo=null
   range=null
   status('')
   panel.hidden=true
   panel.open=false
   $('selectionRow').hidden=true
   $('sourceLines').replaceChildren()
   $('sourcePairs').replaceChildren()
   $('sourcePairs').hidden=true
 }
 function show(data){
   clear()
   target.value='name'
   const refs=data?.proof?.locations||[]
   if(!refs.length)return
   const conflicts=new Set(refs.filter(a=>a.conflict).map(a=>a.field))
   panel.hidden=false
   panel.open=!!conflicts.size
   $('proofCount').textContent='定位原文 · '+refs.length+' 处'+(conflicts.size?'，'+conflicts.size+' 栏待核对':'')
   $('proofHint').textContent='点行号查看原文。选中的文字可单独填入一栏。'+
        (data.proof.omitted?'另有 '+data.proof.omitted+' 处，请对照材料。':'')
   for(const pair of data.proof.pairs||[]){
     const a=bounds(pair.date),b=bounds(pair.place)
     if(!a||!b)continue
     const read=pos=>source.value.slice(pos.start,pos.end).replace(/\s*[\r\n]+\s*/g,' ').trim()
     const date=read(a),place=read(b)
     if(!date||!place)continue
     const row=document.createElement('div'),info=document.createElement('div')
     const day=document.createElement('strong'),venue=document.createElement('span')
     day.textContent=date
     venue.textContent=place
     info.append(day,venue)
     const use=document.createElement('button')
     use.type='button'
     use.textContent='填入这组'
     use.setAttribute('aria-label','填入这组时间地点，原文第 '+pair.date.line+' 至 '+pair.place.end+' 行')
     use.onclick=()=>apply({date,place},'时间和地点')
     row.append(info,use)
     $('sourcePairs').append(row)
     $('sourcePairs').hidden=false
   }
   for(const ref of refs){
     if(!fields.includes(ref.field))continue
     const b=document.createElement('button')
     b.type='button'
     b.dataset.field=ref.field
     b.dataset.verify=String(!!ref.conflict)
     const item=document.createElement('span')
     item.textContent=ref.line+(ref.end!==ref.line?'–'+ref.end:'')+' 行'
     b.append(document.createTextNode(labels[ref.field]+(ref.conflict?' 待核':'')+' '),item)
     b.addEventListener('click',()=>jump(ref))
     $('sourceLines').append(b)
   }
 }
 for(const type of ['select','keyup','mouseup','pointerup','selectionchange'])source.addEventListener(type,onSelection)
 source.addEventListener('input',()=>{
   const had=!panel.hidden||!$('intakeNote').hidden
   clear()
   $('intakeNote').hidden=true
   if(had)status('原文已变化。下方信息仍保留上次填写的内容。')
 })
 target.onchange=current
 $('sourceApply').onclick=()=>{
   const key=target.value
   let value=selected()
   if(!value||!fields.includes(key))return
   if(key!=='detail')value=value.replace(/\s*[\r\n]+\s*/g,' ')
   apply({[key]:value},labels[key])
 }
 function apply(update,title){
   const changes=Object.entries(update).filter(([key,value])=>$(key).value!==value)
           .map(([key,value])=>({key,value,previous:$(key).value}))
   if(!changes.length){status(title+'与原文一致。',!!undo);return}
   undo={changes,title}
   changes.forEach(({key,value})=>$(key).value=value)
   $('confirm').checked=false
   sync()
   current()
   status('已填入'+title+'，请核对。',true)
 }
 $('sourceUndo').onclick=()=>{
   if(undo&&undo.changes.every(({key,value})=>$(key).value===value)){
     undo.changes.forEach(({key,previous})=>$(key).value=previous)
     $('confirm').checked=false
     sync()
     status('已撤销对'+undo.title+'的修改。')
   }else status('已经手动修改，已保留最新内容。')
   undo=null
   current()
 }
 for(const field of fields)$(field).addEventListener('input',()=>{
   if(undo?.changes.some(x=>x.key===field)){undo=null;status('')}
 })
 return {show}
}
