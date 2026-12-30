// 只引用目录中的版本，不把风格内容或展示字段写进 job.stylePack。
export function packRef(pack) {
  const {id, revision} = pack ?? {}
  if (typeof id !== 'string' || !/^[a-z][a-z0-9-]{0,39}$/.test(id) ||
      typeof revision !== 'string' || !/^[0-9a-f]{64}$/.test(revision)) {
    throw new TypeError('风格包编号或版本无效，请重新读取目录。')
  }
  return {id, revision}
}

export function createClient({prefix = '', fetchImpl = globalThis.fetch} = {}) {
  // 同源根路径，可在开发代理后使用 /api 或 /api/v1/。
  if (typeof prefix !== 'string' || !/^(?:\/[\w~-][\w.~-]*)*\/?$/.test(prefix)) {
    throw new TypeError('prefix 只接受同源根路径，例如 /api。')
  }
  prefix = prefix.replace(/\/$/, '')

  async function request(path, options = {method: 'GET'}) {
    const response = await fetchImpl(prefix + path, {
      ...options, mode: 'same-origin', redirect: 'error'
    })
    const {status} = response
    let result
    try {
      result = await response.json()
    } catch {
      throw Object.assign(new Error(`服务未返回有效 JSON（HTTP ${status}）。`), {status})
    }
    if (!response.ok) {
      throw Object.assign(new Error(result?.error || `HTTP ${status}`), {status})
    }
    return result
  }

  const post = (path, data) => request(path, {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  })

  return {
    status: () => request('/status'),
    catalog: () => request('/team/catalog'),
    formats: () => request('/formats'),
    drafts: () => request('/team/drafts'),
    async readPlan(file) {
      // Send only the bytes of a file the user selected, without its local name or path.
      if (!(file instanceof Blob) || typeof file.name !== 'string') {
        throw new TypeError('请先选一份策划书。')
      }
      const suffix = /\.(docx|txt|md|pdf)$/i.exec(file.name)?.[1].toLowerCase()
      if (!suffix) throw new TypeError('支持 DOCX、TXT、MD、PDF 文件。')
      if (!file.size || file.size > 16_000_000) {
        throw new RangeError('请选择非空且不超过 16 MB 的策划书。')
      }
      const result = await request('/read/' + suffix, {
        method: 'POST', headers: {'Content-Type': 'application/octet-stream'}, body: file
      })
      if (typeof result?.text !== 'string' || !result.text.trim()) {
        throw new Error('未读到文字。请检查文件是否为扫描件，或粘贴文本。')
      }
      return result
    },
    inspectVoice: data => post('/voice', data),
    async extract({text, part, role, lineStrategy, ai = false}) {
      if (ai !== false) throw new TypeError('本接口仅支持本机提取，请使用 ai: false。')
      return post('/extract', {text, part, role, lineStrategy, ai: false})
    },
    prepareSource: data => post('/source/prepare', data),
    checkSource: data => post('/source/check', data),
    illustration: data => post('/illustration', data),
    preview: job => post('/editor/preview', job),
    exportDraft: job => post('/editor/export', job),
    reflow: data => post('/reflow', data),
    assetURL(path) {
      if (typeof path !== 'string' ||
          !/^\/(?:themes\/[a-zA-Z0-9_-]+\.png|team\/art\/[a-z][a-z0-9-]{0,39}\/[0-9a-f]{64}\/(?:header|hero|footer))$/.test(path))
        throw new TypeError('请选择目录中声明的站内素材。')
      return prefix + path
    },
    fileURL(result, key) {
      const {id, available} = result ?? {}
      if (typeof id !== 'string' || !/^[0-9a-f]{32}$/.test(id) ||
          typeof key !== 'string' || !/^(?:[a-z]+|inline[0-9]{2,4})$/.test(key) ||
          !Array.isArray(available) || !available.includes(key)) {
        throw new TypeError('稿件编号无效或该版本未提供此文件。')
      }
      return `${prefix}/out/${id}/${key}`
    }
  }
}
