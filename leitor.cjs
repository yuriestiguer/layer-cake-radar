// Leitor da blockchain do robô Layer Cake. SÓ LEITURA: não tem chave, não assina nada.
// Uso:
//   node leitor.cjs posicoes <carteira>          -> todas as posições DLMM da carteira (JSON)
//   node leitor.cjs aluguel <pool> <queda>        -> quanto de aluguel NÃO reembolsável a faixa "só SOL do preço
//                                                    atual até -queda" vai exigir (casas da pool ainda não criadas)
const { Connection, PublicKey } = require("@solana/web3.js");
const M = require("@meteora-ag/dlmm");
const BN = require("bn.js");
const DLMM = M.default || M;

const RPC = process.env.SOLANA_RPC || "https://api.mainnet-beta.solana.com";
const SOL = "So11111111111111111111111111111111111111112";
const PROG = new PublicKey(M.LBCLMM_PROGRAM_IDS["mainnet-beta"]);
const conn = new Connection(RPC, "confirmed");
const num = (v) => Number(v?.toString?.() ?? v ?? 0);
const decOf = (t) => t?.mint?.decimals ?? t?.decimal ?? t?.decimals;

// preço do degrau em unidades normais: quanto de Y vale 1 X
const precoBin = (bin, binStep, dx, dy) => Math.pow(1 + binStep / 10000, bin) * Math.pow(10, dx - dy);

async function posicoes(carteira) {
  const mapa = await DLMM.getAllLbPairPositionsByUser(conn, new PublicKey(carteira));
  const out = [];
  for (const [pool, info] of mapa) {
    const dx = decOf(info.tokenX), dy = decOf(info.tokenY);
    const binStep = num(info.lbPair.binStep), ativo = num(info.lbPair.activeId);
    out.push({
      pool, tokenX: info.tokenX.publicKey.toBase58(), tokenY: info.tokenY.publicKey.toBase58(), decX: dx, decY: dy,
      reservaX: info.lbPair.reserveX.toBase58(), reservaY: info.lbPair.reserveY.toBase58(),
      binStep, binAtivo: ativo, preco: precoBin(ativo, binStep, dx, dy),
      posicoes: info.lbPairPositionsData.map((p) => {
        const d = p.positionData;
        return { endereco: p.publicKey.toBase58(), binMin: d.lowerBinId, binMax: d.upperBinId,
          x: num(d.totalXAmount) / 10 ** dx, y: num(d.totalYAmount) / 10 ** dy,
          taxaX: num(d.feeX) / 10 ** dx, taxaY: num(d.feeY) / 10 ** dy };
      }),
    });
  }
  return out;
}

async function aluguel(pool, queda) {
  const lbPair = new PublicKey(pool);
  const dlmm = await DLMM.create(conn, lbPair);
  const binStep = num(dlmm.lbPair.binStep), ativo = num(dlmm.lbPair.activeId);
  const solEhY = dlmm.tokenY.publicKey.toBase58() === SOL;
  const solEhX = dlmm.tokenX.publicKey.toBase58() === SOL;
  if (!solEhX && !solEhY) throw new Error("pool sem SOL");
  // nº de degraus p/ o meme cair "queda" (ex. 0.73): (1+passo)^n = 1/(1-queda)
  const n = Math.ceil(Math.log(1 / (1 - queda)) / Math.log(1 + binStep / 10000));
  // SOL na posição fica do lado em que o MEME fica mais barato:
  // SOL = Y -> degraus abaixo do ativo; SOL = X -> degraus acima (preço = meme por SOL sobe quando o meme cai)
  const [lo, hi] = solEhY ? [ativo - n, ativo - 1] : [ativo + 1, ativo + n];
  const chaves = M.getBinArrayKeysCoverage(new BN(lo), new BN(hi), lbPair, PROG);
  const contas = await conn.getMultipleAccountsInfo(chaves);
  const faltam = contas.filter((c) => c === null).length;
  return { pool, binStep, binAtivo: ativo, degraus: n, binMin: lo, binMax: hi, casasTotal: chaves.length,
    casasFaltando: faltam, aluguelSol: +(faltam * M.BIN_ARRAY_FEE).toFixed(4) };
}

(async () => {
  const [modo, a, b] = process.argv.slice(2);
  let r;
  if (modo === "posicoes") r = await posicoes(a);
  else if (modo === "aluguel") r = await aluguel(a, Number(b || 0.73));
  else throw new Error("modo inválido");
  console.log(JSON.stringify(r));
})().catch((e) => { console.error("ERRO", e.message); process.exit(1); });
