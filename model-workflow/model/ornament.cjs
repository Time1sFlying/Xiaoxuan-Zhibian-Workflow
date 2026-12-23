// Small original layout ornament. Text is never flattened into it.
const path = require('node:path')
const paths = [__dirname, path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]
let sharp
try { sharp = require(require.resolve('sharp', {paths})) }
catch (error) { if (error.code === 'MODULE_NOT_FOUND') process.exit(2); throw error }
const [ink, accent, divider] = process.argv.slice(2)
if (![ink, accent].every(c => /^#[a-fA-F0-9]{6}$/.test(c))) throw Error('请使用六位颜色值')
if (!['ginkgo','line'].includes(divider)) throw Error('未知的分隔符')
const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="66" viewBox="0 0 1080 66">' +
  '<path d="M0 32 H493 M585 32 H1080" stroke="'+ink+'" stroke-width="2"/>' +
  (divider==='line' ? '<path d="M540 19 L553 32 L540 45 L527 32Z" fill="'+accent+'"/>' :
  '<path d="M540 45 Q509 40 505 18 Q515 7 536 5 L540 12 L546 5 Q563 6 575 18 Q568 40 541 45Z" fill="'+accent+'"/>' +
  '<path d="M541 43 L515 14 M541 43 L530 9 M541 43 L550 9 M541 43 L567 15" stroke="#fff" stroke-opacity=".7" stroke-width="1.4"/>' +
  '<path d="M540 44 Q538 55 544 62" stroke="'+ink+'" stroke-width="3" fill="none"/>') + '</svg>'
sharp(Buffer.from(svg)).png().toBuffer().then(buf => process.stdout.write(buf)).catch(e=>{console.error(e.message);process.exitCode=1})
