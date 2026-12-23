const assert = require('node:assert/strict')
const { draft, review, promptFor } = require('./workflow')
const base = { name:'体验日', place:'学生活动中心', date:'10月24日 14:00', detail:'传统拓印体验' }
for (const facts of [{...base, mode:'回顾'}, {...base, mode:'预告', signup:'现场报名'}]) {
  const copy = draft(facts)
  assert.deepEqual(review(facts,copy), [])
  assert.equal(copy.body.includes('报名'), facts.mode === '预告')
  assert.ok(review(facts,{...copy, summary:''}).length)
  assert.ok(review(facts,{...copy, poster:copy.poster.replace('24日','25日')}).length)
  assert.ok(review(facts,{...copy, body:copy.body+'另见10月25日'}).length)
  assert.ok(promptFor(facts,'简洁',copy,'缩短正文').includes('缩短正文'))
}
console.log('回顾与预告共 12 项离线检查通过')
const {xiumiMarkdown}=require('./workflow')
for(const mode of ['预告','回顾']){
  const copy=draft({...base,mode,signup:'现场报名'})
  const md=xiumiMarkdown(copy,{文案:'小蓝'})
  assert.ok(md.startsWith('# '+copy.title+'\n\n'))
  assert.equal(md.includes('现场报名'),mode==='预告')
  assert.ok(md.includes('文案丨小蓝')&&md.includes('责任编辑丨待填'))
  assert.equal(xiumiMarkdown({...copy,body:'# '+copy.title+'\n\n'+copy.body},{文案:'小蓝'}),md)
}
console.log('两类 Markdown 导出通过')
