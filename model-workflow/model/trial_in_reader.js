/* Same five-width trial on the CLI and inside an offline Word proof. */
function trialInReader() {
  const a = document.querySelector('#article')
  const full = measureWidths()
  const changed = []
  // A browser knows where a word may end. Treat that as a veto, not an
  // invitation to break between every pair of Chinese words.
  const words=typeof Intl.Segmenter==='function'?
    new Intl.Segmenter('zh-CN',{granularity:'word'}):null
  function syntax(left,right) {
    if(!right||!left)return false
    // Recipient, role, condition, change of location, or the start of an intact action.
    return /^(?:也?[须需]|请先|请暂|请不|都要|才可|才会|才[能可]|应当|还[要需]|仍[可须需留在由将按放]|不必|无需|不得|没有|并未|不能|不再|仍然|依然|另行|分别|各自|共同|逐一|逐个|先后|自愿|尝试|试着|开展|改到|移至|改为|由[^，。]{1,10}(?:调整为|改到|改为|移至)|做一|找[一两三四]|挑一|拿[一两三四]|画一|猜哪|问哪|选哪|想知|有机会|要不要)/.test(right) ||
      /(?:讲解|演示|教大家|带来|带来了|谈谈|说说|分享|展示|比较|观察|介绍|演奏|展示了|介绍了|录下了|拍下了|写下了|讲述了|借来了|听见了|记录了)$/.test(left)||
      /(?:同学们?|社员|队员|志愿者|参加者|参与者|观众|负责人|工作人员|组员|每组|选手|指导老师)$/.test(left)&&
      /^(?:都|各|要|也|已|可|需|请|在|想|会|将|没|不|先|只|再|仍|负责|轮流|分组|决定|依次|跟着)/.test(right)
  }
  function bound(left,right) {
    if(!/[\u4e00-\u9fff]$/.test(left)||!/^[\u4e00-\u9fff]/.test(right))return false
    if(/(?:而|或|与|和|但|把|往|给|由|向|对|还|再|很|最|也|才|只|要|可|应该|可以|可能|正在|以及|需要|必须|没有|并没|不能|不得|不应|没|不|未|禁止|允许|不会|无需|请|另|每|第|会|将|须|需|仍|尚|几|[一二三四五六七八九十两])$/.test(left))return false
    if(/^(?:的|了|地|得|们|吗|呢|着|过的|和|或|与|以及|以内|以上|之前|之后|之间|为准|时的|的确)/.test(right))return false
    if(left.endsWith('的')&&!/^(?:请|应|可|须|需)/.test(right))return false
    if(/(?:一|两|几|每|第二|第三)[张条支棵个段份件枚名台只座位种片根组队]$/.test(left))return false
    return !/(?:请勿|可以|须要|应该|能够|是否|不必|能否|同意|自愿|有没有|不接受)$/.test(left)
  }
  const flagged = new Set(full.flatMap(r=>r.issues.map(v=>v.i)))
  for (const i of [...flagged].slice(0, 60)) {
    const el=a.children[i], text=el.textContent
    // Never split a URL, a credit, a manual break, or a paragraph with a drawing.
    if (!/^(P|H1|H2|H3)$/.test(el.tagName) || /[\n\t]|https?:\/\/|[丨｜]|@/.test(text)
        || text.length < 7 || text.length > 400) continue
    const para=el.tagName==='P' && !el.classList.contains('quote')
    const label=text.match(/^(?:时间|地点|对象|报名|报名截止)[　：:]/)?.[0]||''
    const fact=!!label
    if(fact&&/(?:www\.|:\/+|[\w-]+\.(?:net|cn|com|org)\b|#|\/|@)/i.test(text))continue
    const long=para && !fact && full.some(r=>r.issues.some(v=>v.i===i&&v.kind.includes('六行')))
    const hard=[0], soft=[], phrases=[], syntaxPoints=[], end=text.length
    const boundaries=words?new Set([...words.segment(text)].map(t=>t.index)):null
    let depth=0
    for(let j=0;j<end;++j) {
      const c=text[j]
      if ('“‘「『（《【('.includes(c)) depth++
      if ('”’」』）》】)'.includes(c)) depth=Math.max(0,depth-1)
      if(depth || j===end-1)continue
      // Keep complements and short yes/no constructions with their verbs.
      // A shorter last line is preferable to separating 读给 or 要不要.
      if(('读写送交寄拿还带留递转发讲说唱借退让'.includes(c)&&text[j+1]==='给')||
         (c==='不'&&text[j-1]===text[j+1])||
         (text[j+1]==='不'&&text[j+2]===c)||
         (c==='能'&&text[j+1]==='否'))continue
      const left=text.slice(0,j+1),right=text.slice(j+1)
      const seam=bound(left,right)&&(!boundaries||boundaries.has(j+1))
      if(!fact&&el.tagName==='P'&&seam&&syntax(left,right)&&j>=4&&end-j>=6)syntaxPoints.push(j+1)
      if('。！？'.includes(c) && long && hard.length<12)hard.push(j+1)
      if(fact&&(j+1-label.length<3||end-j<4))continue
      if('，。！？、；：'.includes(c) || !fact&&c==='　' && j>=2 ||
         (label.startsWith('地点') && /(?:校区|大学|学院|学校)$/.test(text.slice(0,j+1))
          && /^(?:[一-鿿]{0,7}(?:中心|楼|馆|厅|院|教室|会堂))/.test(text.slice(j+1))) ||
         (label.startsWith('地点') && /(?:中心|楼|馆|厅|会堂) ?$/.test(text.slice(0,j+1))
          && /^[A-Za-z]?\d{2,4}[A-Za-z]? ?(?:室|教室|会议室|活动室)/.test(text.slice(j+1))) ||
         (label.startsWith('报名') && /(?:主页|页面|网站|平台|小程序|群内|窗口|服务台)$/.test(text.slice(0,j+1))
          && /^(?:提交|填写|发送|完成|登记|选择|上传|申请|预约)/.test(text.slice(j+1))))soft.push(j+1)
      else if(fact)continue
      else if ((c===' ' && /[A-Za-z0-9]/.test(text[j-1]||'')
                      && /^(?![的上下中和与])[一-鿿]/.test(text.slice(j+1))) ||
               /^(在校|在场|在现场|在活动|扫码|看看|能否|有没有|怎么|下一步|可以|试着|记得|用来|让|从|再把|把|留下|留在|上次|这次|同学们|给|「|《)/.test(text.slice(j+1)))
        if(seam||/[ 　「《]/.test(c+right[0])||/[，。！？；]$/.test(left))phrases.push(j+1)
    }
    hard.push(end)
    const cost=part=>{
      const checks=measureWidths({source:el,text:part})
      if (checks.some(row=>row.issues.length))return Infinity
      return checks.reduce((s,r)=>s+r.lines,0)
    }
    // Among solutions passing all five widths, prefer intact sentences and
    // fewer interventions. Bound both the paragraph count and search effort.
    let trials=0
    function line(start,stop) {
      const chunk=text.slice(start,stop)
      const natural=cost(chunk)
      if(Number.isFinite(natural)) return {text:chunk,score:natural}
      const cuts=ns=>ns.filter(n=>n-start>=3 && stop-n>=3)
        .sort((x,y)=>Math.abs(2*x-start-stop)-Math.abs(2*y-start-stop))
      const opts=[...new Set(cuts(soft).concat(cuts(syntaxPoints),cuts(phrases)))]
      let best
      for(const n of opts.slice(0,9)) {
        if(++trials>120)break
        const one=text.slice(start,n),two=text.slice(n,stop)
        if ([one,two].some(s=>(s.match(/[\p{Letter}\p{Number}]/gu)||[]).length<2))continue
        // A dangling object before a full stop reads as a fragment even
        // when the following sentence makes the whole line long enough.
        if(!soft.includes(n)&&/^[^，。！？；]{1,3}[。！？；]/.test(two))continue
        const candidate=one+'\n'+two
        const score=cost(candidate)+10+Math.abs(one.length-two.length)/10+(soft.includes(n)?0:syntaxPoints.includes(n)?7:10)+(/^[^，。！？；]{1,3}[，。！？；]/.test(two)?6:0)
        if (score<(best?.score??Infinity)) best={text:candidate,score}
      }
      if(!best && para && !fact && chunk.length>=23) {
        // Keep fewer than six candidates per side but retain a possible
        // full stop at either end of a paragraph with a long final clause.
        for(const n of opts.slice(0,7))for(const m of opts.slice(0,7)){
          if (m-n<6 || n-start<5 || stop-m<5 || ++trials>120) continue
          const parts=[text.slice(start,n),text.slice(n,m),text.slice(m,stop)]
          const score=cost(parts.join('\n'))+23+parts.filter(s=>s.length<9).length
          if(score<(best?.score??Infinity))best={text:parts.join('\n'),score}
        }
      }
      return best
    }
    const paths=new Map([[0,{score:0,pieces:[]}]])
    for(const stop of hard.slice(1)) {
      for(const start of hard) {
        if (start>=stop)break
        if(!paths.has(start) || long && (stop-start<12 || stop-start>120))continue
        const choice=line(start,stop)
        if(!choice)continue
        const prev=paths.get(start)
        const score=prev.score+choice.score+30+(long?Math.abs(stop-start-54)/4:0)
        if(score<(paths.get(stop)?.score??Infinity))
          paths.set(stop,{score,pieces:[...prev.pieces,choice.text]})
      }
    }
    const pieces=paths.get(end)?.pieces
    if(pieces && pieces.join('').replaceAll('\n','')===text && pieces.join('\n')!==text)
      changed.push({block:i+1,original:text,pieces})
  }
  return changed
}
if(typeof module!=="undefined"&&module.exports)module.exports=trialInReader
