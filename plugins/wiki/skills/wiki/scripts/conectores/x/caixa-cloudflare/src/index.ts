// Caixa de e-mail do wiki: recebe pelo Email Routing, guarda o e-mail bruto no KV por 30 dias e entrega
// ao conector do X (no Mac do dono) com uma chave. Quem lê e entende a mensagem é o Python do conector.
interface Env { CAIXA: KVNamespace; TOKEN: string }

const TRINTA_DIAS = 60 * 60 * 24 * 30;
const MAXIMO = 10 * 1024 * 1024;

function base64(buf: ArrayBuffer): string {
  const bytes = new Uint8Array(buf);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}

// Compara o resumo SHA-256 byte a byte, sem parar no primeiro diferente: o tempo de resposta não conta
// quantas letras da senha estavam certas.
async function mesmoSegredo(a: string, b: string): Promise<boolean> {
  const resumo = async (s: string) => new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
  const [x, y] = await Promise.all([resumo(a), resumo(b)]);
  let diferenca = 0;
  for (let i = 0; i < x.length; i++) diferenca |= x[i] ^ y[i];
  return diferenca === 0;
}

export default {
  async email(message: ForwardableEmailMessage, env: Env): Promise<void> {
    const local = message.to.split("@")[0].toLowerCase();
    const raw = await new Response(message.raw).arrayBuffer();
    if (raw.byteLength > MAXIMO) {
      message.setReject("mensagem grande demais");
      return;
    }
    const chave = `m:${local}:${Date.now()}:${crypto.randomUUID().slice(0, 8)}`;
    await env.CAIXA.put(chave, raw, {
      expirationTtl: TRINTA_DIAS,
      metadata: { de: message.from, para: message.to, bytes: raw.byteLength },
    });
  },

  async fetch(req: Request, env: Env): Promise<Response> {
    if (!env.TOKEN || !(await mesmoSegredo(req.headers.get("authorization") ?? "", `Bearer ${env.TOKEN}`))) {
      return new Response("sem autorização", { status: 401 });
    }
    const m = new URL(req.url).pathname.match(/^\/caixa\/([a-z0-9._+-]{1,64})$/);
    if (!m) return new Response("caminho: /caixa/<endereço antes do @>", { status: 404 });
    const lista = await env.CAIXA.list({ prefix: `m:${m[1]}:` });
    if (req.method === "DELETE") {
      for (const k of lista.keys) await env.CAIXA.delete(k.name);
      return Response.json({ apagadas: lista.keys.length });
    }
    const mensagens = [];
    for (const k of lista.keys) {
      const raw = await env.CAIXA.get(k.name, "arrayBuffer");
      if (raw) mensagens.push({ chave: k.name, ...(k.metadata as object), bruto_base64: base64(raw) });
    }
    return Response.json({ mensagens });
  },
};
