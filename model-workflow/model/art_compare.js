/* Shared by the local studio and the offline book. Images stay on the device. */
function compareArtwork(title, choices, selected, choose) {
  if (choices.length < 2 || document.getElementById('artComparison')) return
  const notes = {
    photo:'看光线、手部和材质。AI 生成示意，非活动实拍。',
    anime:'看人物动作和视角，留意周围的校园环境。',
    illustration:'看主体轮廓和配色，缩成封面后还能否辨认。'
  }
  const panel = document.createElement('dialog')
  panel.id = 'artComparison'
  panel.setAttribute('aria-labelledby','artComparisonTitle')
  function append(parent,tag,content,cls) {
    const el = document.createElement(tag)
    if (cls) el.className = cls
    el.textContent = content
    parent.append(el)
    return el
  }
  append(panel,'style',`
    #artComparison[open]{position:fixed;inset:0;margin:auto;display:flex;flex-direction:column;padding:0;border:0;
      border-radius:10px;width:min(1390px,96vw);height:fit-content;max-width:none;max-height:94vh;max-height:94dvh;
      background:#f7f7f2;color:#15382f;font:15px/1.5 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif}
    #artComparison::backdrop{background:#061e1bbb}
    #artComparison .artHeader{display:flex;align-items:center;justify-content:space-between;gap:12px;
      padding:16px 22px;flex-shrink:0;border-bottom:1px solid #d8dfd7}
    #artComparison h2{font-size:19px;line-height:1.45;margin:0;color:inherit;overflow-wrap:anywhere}
    #artComparison button{border:1px solid #c9d6cd;border-radius:6px;background:white;padding:6px 11px;color:#164f40;
      font:inherit;cursor:pointer;width:auto;box-sizing:border-box;flex:none}
    #artComparison .artGrid{display:grid;grid-template-columns:repeat(var(--art-count),minmax(0,1fr));grid-auto-rows:max-content;align-content:start;
      padding:20px;gap:15px;overflow:auto;overscroll-behavior:contain}
    #artComparison .artGrid button{display:block;padding:0;min-width:0;text-align:left;overflow:hidden}
    #artComparison button:hover,#artComparison button[aria-pressed=true]{border-color:#0b5745;box-shadow:0 0 0 1px #0b5745}
    #artComparison button:focus-visible{outline:3px solid #be532a;outline-offset:3px}
    #artComparison img{display:block;width:100%;height:auto;aspect-ratio:3/2;object-fit:contain;border-radius:0;margin:0}
    #artComparison strong{display:flex;align-items:center;justify-content:space-between;margin:13px 15px 4px;font-size:16px}
    #artComparison span{color:#436259;font-size:13px;font-weight:500}
    #artComparison small{display:block;margin:0 15px 15px;color:#4a5c56;font-size:13px}
    @media(max-width:750px){#artComparison .artGrid{grid-template-columns:1fr;padding:13px}
      #artComparison .artHeader{padding:10px 13px}#artComparison h2{font-size:16px}
      #artComparison strong{margin:8px 12px 3px}#artComparison small{margin:0 12px 10px}}
  `)
  const head = append(panel,'div','','artHeader')
  append(head,'h2',title+' · 主图对照').id='artComparisonTitle'
  const close = append(head,'button','返回')
  close.type='button'
  close.onclick=()=>panel.close()
  const grid=append(panel,'div','','artGrid')
  grid.style.setProperty('--art-count',String(choices.length))
  for (const {key, label, src, alt} of choices) {
    const btn=append(grid,'button','')
    btn.type='button'
    btn.dataset.look=key
    btn.setAttribute('aria-pressed',String(key===selected))
    const img=append(btn,'img','')
    img.src=src
    img.alt=alt||(title+' · '+label)
    const caption=append(btn,'strong',label)
    append(caption,'span',key===selected?'已选用 ✓':'用这张 ↗')
    append(btn,'small',notes[key]||'')
    btn.onclick=()=>{
      panel.close()
      choose(key)
    }
  }
  panel.onclose=()=>panel.remove()
  document.body.append(panel)
  panel.showModal()
}
