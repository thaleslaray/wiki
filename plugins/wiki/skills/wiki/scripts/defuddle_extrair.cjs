// Extrai o texto de um HTML com o defuddle (https://github.com/kepano/defuddle), sem ir à rede.
// uso: node defuddle_extrair.cjs <pasta do pacote defuddle> <endereço da página>
// O HTML entra pela entrada padrão; sai um JSON com o texto em markdown e a ficha da página.
// Quem chama é o fetch_source.via_defuddle. A linha de comando do próprio defuddle não serve aqui:
// lendo da entrada padrão ela não recebe o endereço, e sem o endereço as regras por site não rodam.
const path = require('path');
const req = require('module').createRequire(path.join(process.argv[2], 'package.json'));
globalThis.fetch = () => Promise.reject(new Error('rede desligada'));  // nenhuma busca por fora

(async () => {
  let html = '';
  process.stdin.setEncoding('utf8');
  for await (const pedaco of process.stdin) html += pedaco;
  const { Defuddle } = req('./dist/node.js');
  const { parseHTML } = req('linkedom');
  const { document } = parseHTML(html);
  // removeHiddenElements: false mantém o conteúdo de abas fechadas (documentação com "macOS | Windows | Linux").
  const r = await Defuddle(document, process.argv[3], { markdown: true, useAsync: false, removeHiddenElements: false });
  process.stdout.write(JSON.stringify({
    texto: r.content || '', titulo: r.title || '', autor: r.author || '', publicado: r.published || '',
    site: r.site || '', regra: r.extractorType || '', palavras: r.wordCount || 0,
  }));
})().catch((e) => { process.stderr.write(String((e && e.message) || e)); process.exit(1); });
