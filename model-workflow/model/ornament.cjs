// Small original layout ornament. Text is never flattened into it.
const path = require('node:path')
const paths = [__dirname, path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]
let sharp
try { sharp = require(require.resolve('sharp', {paths})) }
catch (error) { if (error.code === 'MODULE_NOT_FOUND') process.exit(2); throw error }
const [ink, accent, divider] = process.argv.slice(2)
if (![ink, accent].every(c => /^#[a-fA-F0-9]{6}$/.test(c))) throw Error('请使用六位颜色值')
const custom = /^(moon|paper|trail|film)-(scene|slim)-(0|1|2|end)$/.exec(divider)
if (!custom && !['ginkgo','line','journal','brief','record','field','club','invite','story'].includes(divider)) throw Error('未知的分隔符')
const chapter = {
  record: `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="62" viewBox="0 0 1080 62">
    <path d="M50 31H466 M614 31H1030" stroke="#81c6e6" stroke-width="3"/>
    <path d="M492 13L512 31L492 49 M514 13L534 31L514 49 M588 13L568 31L588 49 M566 13L546 31L566 49" fill="none" stroke="#2ba6e1" stroke-width="9"/>
  </svg>`,
  field: `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="50" viewBox="0 0 1080 50">
    <path d="M54 25H1026" stroke="#a1cbde" stroke-width="3" stroke-dasharray="12 8"/>
    <path d="M49 25L66 8L83 25L66 42Z" fill="#1883b9"/><circle cx="1008" cy="25" r="11" fill="#2ba6e1"/>
  </svg>`,
  club: `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="84" viewBox="0 0 1080 84">
    <path d="M128 43H444 M636 43H952" stroke="#d4c9ed" stroke-width="3"/>
    <path d="M540 4Q544 38 579 42Q544 46 540 80Q536 46 501 42Q536 38 540 4Z" fill="#827fc4"/>
    <path d="M473 39l14-14 14 14-14 14zM587 46l12-12 12 12-12 12z" fill="#b9a4ef"/>
  </svg>`,
  journal: `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="96" viewBox="0 0 1080 96">
    <path d="M110 56H366 Q420 56 455 44 C518 22 560 87 622 55 Q650 40 709 44H970" fill="none" stroke="${ink}" stroke-width="3" stroke-dasharray="6 11" stroke-linecap="round" opacity=".56"/>
    <path d="M490 78 Q525 73 557 21 M521 66 Q562 56 589 18" stroke="${ink}" stroke-width="4" fill="none"/>
    <path d="M530 59 Q482 57 488 13 Q528 22 530 59Z M541 48Q527 7 569 6Q570 29 541 48Z" fill="${ink}"/>
    <path d="M551 57 Q587 36 614 64 Q582 83 551 57Z" fill="${accent}"/>
    <circle cx="585" cy="22" r="11" fill="${accent}"/></svg>`,
  brief: `<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="40" viewBox="0 0 1080 40">
    <path d="M0 20H94" stroke="${accent}" stroke-width="8"/>
    <path d="M108 20H936" stroke="${ink}" stroke-width="3" stroke-dasharray="9 7" opacity=".67"/>
    <path d="M970 8L983 20 970 32M999 8L1012 20 999 32M1028 8L1041 20 1028 32" stroke="${ink}" stroke-width="6" fill="none" stroke-linejoin="round"/></svg>`
}
const svg = custom ? require('./chapter_art.cjs')(...custom.slice(1), ink, accent) : chapter[['invite','story'].includes(divider)?'journal':divider] || '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="66" viewBox="0 0 1080 66">' +
  '<path d="M0 32 H493 M585 32 H1080" stroke="'+ink+'" stroke-width="2"/>' +
  (divider==='line' ? '<path d="M540 19 L553 32 L540 45 L527 32Z" fill="'+accent+'"/>' :
  '<path d="M540 45 Q509 40 505 18 Q515 7 536 5 L540 12 L546 5 Q563 6 575 18 Q568 40 541 45Z" fill="'+accent+'"/>' +
  '<path d="M541 43 L515 14 M541 43 L530 9 M541 43 L550 9 M541 43 L567 15" stroke="#fff" stroke-opacity=".7" stroke-width="1.4"/>' +
  '<path d="M540 44 Q538 55 544 62" stroke="'+ink+'" stroke-width="3" fill="none"/>') + '</svg>'
sharp(Buffer.from(svg)).png().toBuffer().then(buf => process.stdout.write(buf)).catch(e=>{console.error(e.message);process.exitCode=1})
