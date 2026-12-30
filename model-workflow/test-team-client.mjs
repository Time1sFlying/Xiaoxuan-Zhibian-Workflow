import assert from 'node:assert/strict'
import {createClient, packRef} from './team-client.mjs'

const calls = []
let response
const api = createClient({
  prefix: '/api/v1/',
  async fetchImpl(url, {method, mode, redirect, headers, body}) {
    assert.equal(mode, 'same-origin')
    assert.equal(redirect, 'error')
    if (method === 'POST') assert.equal(headers['Content-Type'], 'application/json')
    calls.push([method, url, body && JSON.parse(body)])
    return response
  }
})
async function check(name, path, input, output, body = input) {
  response = Response.json(output)
  assert.deepEqual(await api[name](input), output)
  assert.deepEqual(calls.splice(0), [[input ? 'POST' : 'GET', '/api/v1' + path, body]])
}

const pack = {id: 'club-1', name: '摄影社', mode: '预告', revision: 'ab'.repeat(32)}
const stylePack = packRef(pack)
assert.deepEqual(stylePack, {id: pack.id, revision: pack.revision})
for (const path of ['/themes/film.png', '/themes/print_radio.png', '/team/art/'+pack.id+'/'+pack.revision+'/hero']) {
  assert.equal(api.assetURL(path), '/api/v1'+path)
  assert.equal(createClient().assetURL(path), path)
}
for (const path of ['//themes/film.png','/themes/../film.png','/out/project/word','https://demo.invalid/x',null]) {
  assert.throws(() => api.assetURL(path), TypeError)
}
assert.equal(packRef({...pack, id: 'a'.repeat(40)}).id.length, 40)
for (const id of ['a'.repeat(41), '1club', 'Club', 'a/b', 'a_b', ['club'], null]) {
  assert.throws(() => packRef({...pack, id}), TypeError)
}
for (const revision of ['a'.repeat(63), 'A'.repeat(64), 'z'.repeat(64), [pack.revision]]) {
  assert.throws(() => packRef({...pack, revision}), TypeError)
}

await check('status', '/status', undefined, {ai: true, editor: 'sqtp.editor.v1'})
await check('catalog', '/team/catalog', undefined, {schema: 'sqtp.team.v1', packs: [pack]})
await check('formats', '/formats', undefined, {formats: []})
await check('drafts', '/team/drafts', undefined, {schema: 'sqtp.team.v1', items: []})
const uploaded = []
let fileReply = {text: '活动时间：四月初'}
const upload = createClient({prefix: '/demo', fetchImpl: async (url, options) => {
  assert.equal(options.mode, 'same-origin')
  assert.equal(options.method, 'POST')
  assert.equal(options.redirect, 'error')
  assert.deepEqual(options.headers, {'Content-Type': 'application/octet-stream'})
  uploaded.push([url, options.body])
  return Response.json(fileReply)
}})
for (const ext of ['md', 'PDF', 'DOCX', 'txt']) {
  const file = new File(['本地样本'], '含内部代号.测试.' + ext)
  assert.deepEqual(await upload.readPlan(file), fileReply)
  const [[url, body]] = uploaded.splice(0)
  assert.equal(url, '/demo/read/' + ext.toLowerCase())
  assert.equal(body, file)
}
for (const bad of [undefined, {}, {name: 'a.txt', size: 1}, new File(['x'], 'test.doc'),
                   new File(['x'], 'txt'), new File(['x'], 'a.txt.html'), new File([], 'a.txt'),
                   new File([new Uint8Array(16_000_001)], 'big.pdf')]) {
  await assert.rejects(upload.readPlan(bad), /策划书|文件/)
}
assert.deepEqual(uploaded, [])
fileReply = {text: '  \n'}
await assert.rejects(upload.readPlan(new File([' '], 'a.pdf')), /扫描件/)
const mode = '预告'
const text = '活动名称：胶片试印'
const source = {text, mode, part: 1}
const extraction = {text, part: 1, role: 'visitor', lineStrategy: 'campus'}
await check('inspectVoice', '/voice', {mode, texts: [text]}, {warnings: []})
await check('extract', '/extract', {text}, {name: '胶片试印'}, {text, ai: false})
await check('extract', '/extract', extraction, {proof: {}}, {...extraction, ai: false})
await check('prepareSource', '/source/prepare', source, {id: 'batch', prompt: '核对'})
await check('checkSource', '/source/check', {...source, id: 'batch', reply: '{}'}, {warnings: []})
await check('illustration', '/illustration', {mode, name: '胶片试印'}, {key: 'photo'})

const facts = {name: '胶片试印', mode}
const job = {facts: {...facts, confirmed: true}, stylePack, answers: []}
await check('preview', '/editor/preview', job, {state: 'check', errors: ['请核对']})
await check('preview', '/editor/preview', job, {state: 'needs_answer', task: {id: 'q'}})
const answered = {...job, answers: [{id: 'q', reply: {}}]}
await check('preview', '/editor/preview', answered, {state: 'ready'})
const id = 'ab'.repeat(16)
const result = {state: 'exported', id, available: ['word', 'md']}
await check('exportDraft', '/editor/export', answered, result)
await check('reflow', '/reflow', {id, theme: 'keep'}, {...result, id: '1'.repeat(32)})
assert.equal(api.fileURL(result, 'word'), `/api/v1/out/${id}/word`)
assert.equal(createClient().fileURL(result, 'md'), `/out/${id}/md`)
assert.equal(createClient({prefix: '/'}).fileURL(result, 'md'), `/out/${id}/md`)
assert.throws(() => api.fileURL(result, 'zip'), TypeError)
assert.throws(() => api.fileURL({id, available: 'word'}, 'word'), TypeError)
assert.throws(() => api.fileURL({...result, id: '../other'}, 'word'), TypeError)
assert.throws(() => api.fileURL({id, available: ['../zip']}, '../zip'), TypeError)

for (const prefix of ['https://other', '//other', '/\\other', 'api', '/a/..', '/%2fhost',
                      '/a?x', '/api#other', '/\n/host', null, ['/api']]) {
  assert.throws(() => createClient({prefix}), TypeError)
}
assert.equal(api.generate, undefined)
await assert.rejects(api.extract({text, ai: true}), /仅支持本机/)
assert.deepEqual(calls, [])

response = Response.json({error: '请先核实 facts'}, {status: 422})
await assert.rejects(api.preview({facts}), {status: 422, message: '请先核实 facts'})
assert.deepEqual(calls.splice(0), [['POST', '/api/v1/editor/preview', {facts}]])
assert.equal('confirmed' in facts, false)
for (const status of [403, 200]) {
  response = new Response('<html>无法访问</html>', {status})
  await assert.rejects(api.exportDraft(job), {status})
  assert.deepEqual(calls.splice(0), [['POST', '/api/v1/editor/export', job]])
}
const disconnected = new TypeError('连接中断')
const offline = createClient({fetchImpl: async url => {
  calls.push(url)
  throw disconnected
}})
await assert.rejects(offline.exportDraft(job), error => error === disconnected)
assert.deepEqual(calls, ['/editor/export'])
console.log('团队客户端离线测试通过')
