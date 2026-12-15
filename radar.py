# ROBÔ 2 — RADAR "LAYER CAKE" (Meteora DLMM, pools meme/SOL)
# Só LEITURA: não tem chave de carteira, não assina nada, não posta em lugar nenhum além do Telegram do Yuri.
# A cada rodada (o GitHub roda a cada ~2h):
#   1) BUSCA: varre as pools DLMM com volume e avisa as que passam em TODOS os filtros de entrada (abaixo).
#   2) ACOMPANHA: lê na blockchain as posições abertas da carteira (endereço público, secret CARTEIRA) e avisa
#      +12% / -10% (medido em SOL), preço acima da faixa, hora da 2ª/3ª camada e "o bolo acabou".
# Filtros combinados com o Yuri em 07/12/2026: NÃO afrouxar (inclusive +20%..+60% em 24h), mesmo com dias sem alerta.
# Dado que faltar vira "⚠️ sem dado" na mensagem, nunca conta como aprovado.
# Uso: python radar.py [--estado PASTA] [--enviar] [--so-busca | --so-posicoes]
import json, os, sys, time, math, csv, re, subprocess, argparse, urllib.request, urllib.error, ssl, datetime as dt
try:
    import certifi; CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError: CTX = ssl.create_default_context()

here = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--estado", default=os.path.join(here, "estado"))
ap.add_argument("--enviar", action="store_true")
ap.add_argument("--so-busca", action="store_true")
ap.add_argument("--so-posicoes", action="store_true")
args = ap.parse_args()
os.makedirs(args.estado, exist_ok=True)
EST = os.path.join(args.estado, "estado.json")
CSV_ALERTAS = os.path.join(args.estado, "alertas_historico.csv")
CSV_POSICOES = os.path.join(args.estado, "posicoes_historico.csv")
RPC = os.environ.get("SOLANA_RPC", "https://api.mainnet-beta.solana.com")
CARTEIRA = os.environ.get("CARTEIRA", "").strip()
DATAPI = "https://dlmm.datapi.meteora.ag"
SOL = "So11111111111111111111111111111111111111112"
H = 3600

# ---------------- filtros de ENTRADA (todos obrigatórios)
BIN_STEPS = {80, 100}
TAXA_MIN, TAXA_MAX = 1.0, 3.0           # taxa base 1% até MENOS de 3%
IDADE_MIN_H, IDADE_MAX_D = 1, 30
MERCADO_MIN = 900_000
FDV_MAX = 20_000_000
VOL24_MIN = 50_000
TAXAS24_MIN = 1_000
VAR24_MIN, VAR24_MAX = 20, 60           # +20% a +60% em 24h (acima de 60 = pump que morre)
REPETE_MINT_H = 24
QUEDA_FAIXA = 0.73                      # faixa do preço atual até -73%
# ---------------- acompanhamento
GANHO, PERDA = 0.12, -0.10              # medido em SOL
CAMADA_PCT = 0.50                       # preço entrou 50% na faixa -> hora da próxima camada
MAX_CAMADAS = 3
ACIMA_FOLGA = 0.05                      # "saiu por cima" = meme 5% acima do topo da faixa
OUTRO_PAR_MIN = 0.10                    # aviso detalha a maior pool fora do SOL só se ela tiver ≥10% do volume

# moedas que NUNCA são meme (majors, stablecoins, LSTs). Ações tokenizadas: acoes.json + padrão xStocks.
EXCLUI = {
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "USDC", "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "USDT",
    "USD1ttGY1N17NEEHLmELoaybftRBUSErhqYiQzvEmuB": "USD1", "2b1kV6DkPAnxd5ixfnxCpjxmKwqjjaYmCZfHsFu24GXo": "PYUSD",
    "USDSwr9ApdHk5bvJKMjzff41FfuX8bSxdKcR81vTwcA": "USDS", "2u1tszSeqZ3qBWF3uNGPFc8TzMk2tdiwknnRMWGWjGWH": "USDG",
    "HzwqbKZw8HxMN6bF2yFZNrht3c2iXXzpKcFu7uBEDKtr": "EURC", "DEkqHyPN7GMRJ5cArtQFAWefqbZb33Hyf6s5iCwjEonT": "USDe",
    "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So": "mSOL", "J1toso1uCk3RLmjorhTtrVwY9HJ7X8V9yYac6Y7kGCPn": "jitoSOL",
    "bSo13r4TkiE4KumL71LsHTPpL2euBYLFx6h9HP3piy1": "bSOL", "jupSoLaHXQiZZTSfEWMTRRgpnyFm8f6sZdosWBjx93v": "JupSOL",
    "5oVNBeEEQvYi1cX3ir8Dx5n1P7pdxydbGF2X4TxVusJm": "INF", "he1iusmfkpAdwvxLNGV8Y1iSbj4rUy6yMhEA3fotn9A": "hSOL",
    "Dso1bDeDjCQxTrWHqUUi63oBvV7Mdm6WaobLbQ7gnPQ": "dSOL", "7Q2afV64in6N6SeZsAAB81TJzwDoD6zpqmHkzi9Dcavn": "JSOL",
    "vSoLxydx6akxyMD9XEcPvGYNGq6Nn66oqVb3UkGkei7": "vSOL", "LSTxxxnJzKDFSLr4dUkPcmCf5VyryEqzPLz5j4bpxFp": "LST",
    "3NZ9JMVBmGAqocybic2c7LQCJScmgsAZ6vQqTDzcqmJh": "WBTC", "cbbtcf3aa214zXHbiAZQwf4122FBYbraNdFqgw4iMij": "cbBTC",
    "7vfCXTUXx5WJV5JADk17DUJ4ksgau7utNKj4b963voxs": "WETH", "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN": "JUP",
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": "BONK", "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm": "WIF",
    "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3": "PYTH", "jtojtomepa8beP8AuQc6eXt5FriJwfFMwQx2v2f9mCL": "JTO",
    "4k3Dyjzvzp8eMZWUXbBCjEvwSkkk59S5iCNLY3QrkX6R": "RAY", "orcaEKTdK7LKz57vaAYr9QeNsVEPfiu6QeMU1kektZE": "ORCA",
}
try: ACOES = {a["mint"] for a in json.load(open(os.path.join(here, "acoes.json"), encoding="utf-8"))}
except Exception: ACOES = set()

def lista_negra():
    """lista_negra.txt: um mint por linha (o que vier depois de # é comentário)."""
    try: linhas = open(os.path.join(here, "lista_negra.txt"), encoding="utf-8").read().splitlines()
    except FileNotFoundError: return set()
    return {l.split("#")[0].strip() for l in linhas if l.split("#")[0].strip()}

def eh_excluida(mint, sym):
    if mint in EXCLUI or mint in ACOES: return EXCLUI.get(mint, "ação tokenizada")
    if re.fullmatch(r"[A-Z0-9.]+x", sym or "") and mint.startswith("Xs"): return "ação tokenizada"
    if (sym or "").upper().endswith("SOL") and (sym or "").upper() != "SOL" and len(sym) <= 8: return "LST (SOL em staking)"
    if (sym or "").upper() in {"USDC", "USDT", "USD1", "PYUSD", "USDS", "USDG", "EURC", "USDE", "FDUSD", "DAI"}: return "stablecoin"
    return None

# ---------------- utilitários
def http(url, data=None, tries=4, timeout=60):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data, {"User-Agent": "layer-cake-radar", "Accept": "application/json",
                                                     "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
            time.sleep(3 + 5 * i)
        except Exception: time.sleep(3 + 3 * i)
    return None

def rpc(method, params):
    r = http(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode())
    return (r or {}).get("result")

def node(*a, timeout=180):
    """Chama o leitor.cjs (SDK da Meteora). Devolve o JSON ou None se falhar."""
    try:
        p = subprocess.run(["node", os.path.join(here, "leitor.cjs"), *map(str, a)], capture_output=True,
                           text=True, encoding="utf-8", timeout=timeout)
        if p.returncode != 0: print(f"[leitor {a[0]}] falhou: {p.stderr.strip()[-300:]}", file=sys.stderr); return None
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e: print(f"[leitor {a[0]}] falhou: {e}", file=sys.stderr); return None

def br(v, casas=0):
    s = f"{v:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def usd(v):
    if v is None: return "sem dado"
    if v >= 1e6: return f"US$ {br(v / 1e6, 2)} mi"
    if v >= 1e5: return f"US$ {br(v / 1e3, 0)} mil"
    if v >= 1e3: return f"US$ {br(v / 1e3, 1)} mil"
    return f"US$ {br(v, 0)}"

def idade_txt(h):
    return f"{br(h, 1)} h" if h < 48 else f"{br(h / 24, 1)} dias"

def agora_utc(): return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M")

def grava_csv(caminho, linha):
    novo = not os.path.exists(caminho)
    with open(caminho, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(linha.keys()), delimiter=";")
        if novo: w.writeheader()
        w.writerow({k: (br(v, 6).replace(".", "") if isinstance(v, float) else v) for k, v in linha.items()})

enviadas = []
def telegram(txt, toca=True, grok=None):
    """Manda p/ o Telegram e, se `grok` vier (dict c/ ticker/mint/pool/tipo), também p/ o webhook do Grokbot."""
    enviadas.append(txt)
    print("\n" + "=" * 60 + "\n" + txt + "\n" + "=" * 60)
    if not args.enviar: return
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (tok and chat): print("[sem TELEGRAM_*: não enviado]")
    else:
        r = http(f"https://api.telegram.org/bot{tok}/sendMessage",
                 json.dumps({"chat_id": chat, "text": txt, "disable_web_page_preview": True,
                             "disable_notification": not toca}).encode())
        print("[telegram]", "ok" if (r or {}).get("ok") else f"FALHOU {r}", file=sys.stderr)
    if grok: webhook_grokbot(grok, txt)

# 07/12 (pedido do Yuri): todo aviso do robô 2 vai também p/ o webhook do Grokbot, no mesmo formato do robô 1
# (ticker, mint, pool_meteora, texto) + "robo" e "tipo" p/ o Grok saber de onde veio.
# Chave SÓ por variável de ambiente (secret GROKBOT_WEBHOOK_KEY), nunca no código: o repo é público.
# Uma tentativa, 10 s; se falhar só registra no log (o Telegram já saiu antes).
GROKBOT_WEBHOOK = "https://api2.cursor.sh/automations/webhook/b44021dd-a38d-5a44-8a81-7a4245a2da01"
def webhook_grokbot(g, txt):
    chave = os.environ.get("GROKBOT_WEBHOOK_KEY")
    if not chave: print(f"[webhook grokbot] {g['ticker']}: sem GROKBOT_WEBHOOK_KEY, não enviado", file=sys.stderr); return
    corpo = {"robo": "layer-cake", "tipo": g["tipo"], "ticker": g["ticker"], "mint": g["mint"],
             "pool_meteora": f"https://app.meteora.ag/dlmm/{g['pool']}", "texto": txt}
    try:
        req = urllib.request.Request(GROKBOT_WEBHOOK, json.dumps(corpo, ensure_ascii=False).encode("utf-8"),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {chave}",
                                      "User-Agent": "layer-cake-radar"}, method="POST")
        with urllib.request.urlopen(req, timeout=10, context=CTX) as r:
            print(f"[webhook grokbot] {g['ticker']}: HTTP {r.status}", file=sys.stderr)
    except urllib.error.HTTPError as e: print(f"[webhook grokbot] {g['ticker']}: falhou HTTP {e.code}", file=sys.stderr)
    except Exception as e: print(f"[webhook grokbot] {g['ticker']}: falhou ({type(e).__name__}: {e})", file=sys.stderr)

# ---------------- estado
est = json.load(open(EST, encoding="utf-8")) if os.path.exists(EST) else {}
est.setdefault("alertados", {})      # mint -> hora do último alerta
est.setdefault("posicoes", {})       # endereço da posição -> entrada, movimentos, avisos já dados
est.setdefault("pools", {})          # pool -> avisos de pool (bolo acabou)
est.setdefault("falhas_leitura", 0)
agora = time.time()
est["alertados"] = {m: t for m, t in est["alertados"].items() if agora - t < 7 * 24 * H}

def pool_datapi(addr):
    r = http(f"{DATAPI}/pools?query={addr}&page=1&page_size=5")
    for p in (r or {}).get("data", []):
        if p["address"] == addr: return p
    return None

def lado_sol(p):
    """Devolve (meme, sol_eh_y) de uma pool da datapi, ou (None, None) se não for par com SOL."""
    x, y = p["token_x"], p["token_y"]
    if y["address"] == SOL and x["address"] != SOL: return x, True
    if x["address"] == SOL and y["address"] != SOL: return y, False
    return None, None

def preco_meme_sol(p, sol_eh_y):
    cp = p.get("current_price")
    if not cp: return None
    return cp if sol_eh_y else 1 / cp

# =====================================================================================
# 1) BUSCA DE CANDIDATOS
# =====================================================================================
def avalia(nome, valor, ok, limite, fmt):
    """status: ok | limite (passa, mas perto do corte) | X (reprovado) | sem dado"""
    if valor is None: return (nome, "sem dado", "sem dado")
    if not ok(valor): return (nome, "X", fmt(valor))
    return (nome, "limite" if limite(valor) else "ok", fmt(valor))

def dexscreener(mint):
    """Devolve (par de maior liquidez, todos os pares) do meme na Solana; (None, []) se não achar."""
    r = http(f"https://api.dexscreener.com/latest/dex/tokens/{mint}")
    pares = [p for p in (r or {}).get("pairs") or [] if p.get("chainId") == "solana"
             and p.get("baseToken", {}).get("address") == mint]        # só pares com o meme como base (caso ABR)
    if not pares: return None, []
    return max(pares, key=lambda p: (p.get("liquidity") or {}).get("usd") or 0), pares

def vol24(par): return (par.get("volume") or {}).get("h24") or 0

def outro_par(pares, pool_meteora):
    """15/12 (pedido do Yuri, caso BROK: 61% do volume numa pool BROK/WBTC da PumpSwap e o aviso não mostrava):
    maior pool do meme (qualquer DEX) pareada com algo que NÃO é SOL, e quanto do volume 24h ela leva.
    Devolve linhas p/ o aviso (lista vazia se não houver)."""
    total = sum(vol24(p) for p in pares)
    outros = [p for p in pares if p.get("quoteToken", {}).get("address") != SOL and vol24(p) > 0]
    if not outros or total <= 0: return []
    o = max(outros, key=vol24)
    if vol24(o) / total < OUTRO_PAR_MIN:     # pool irrelevante (ex.: LEAN/USDC com US$ 9): só uma linha curta
        return [f"🔀 Fora do par com SOL: nada relevante (a maior tem {br(100 * vol24(o) / total, 0)}% do volume)"]
    dex = {"pumpswap": "PumpSwap", "meteora": "Meteora", "raydium": "Raydium", "orca": "Orca"}.get(
        o.get("dexId"), o.get("dexId") or "?")
    linhas = [f"🔀 Maior pool fora do par com SOL: {o['baseToken'].get('symbol')}/{o['quoteToken'].get('symbol')} "
              f"na {dex} — volume 24h {usd(vol24(o))} ({br(100 * vol24(o) / total, 0)}% do volume da moeda), "
              f"saldo {usd((o.get('liquidity') or {}).get('usd'))}",
              f"Gráfico dela: https://dexscreener.com/solana/{o['pairAddress']}"]
    esta = next((p for p in pares if p.get("pairAddress") == pool_meteora), None)
    if esta: linhas.append(f"(esta pool da Meteora: {br(100 * vol24(esta) / total, 0)}% do volume da moeda)")
    return linhas

def rugcheck(mint):
    r = http(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report", timeout=40)
    if not r or "mintAuthority" not in r: return None
    tops = r.get("topHolders") or []
    return {"mint_auth": r.get("mintAuthority"), "freeze_auth": r.get("freezeAuthority"),
            "top1": tops[0].get("pct") if tops else None, "score": r.get("score_normalised")}

def busca():
    negra = lista_negra()
    vistos, candidatos, barrados = 0, [], {}
    sol_usd = None
    for pagina in range(1, 21):
        r = http(f"{DATAPI}/pools?page={pagina}&page_size=100")
        dados = (r or {}).get("data") or []
        if not dados: break
        for p in dados:
            vistos += 1
            meme, sol_eh_y = lado_sol(p)
            if meme is None: continue
            sol_usd = sol_usd or (p["token_y"] if sol_eh_y else p["token_x"]).get("price")
            mint, sym = meme["address"], meme.get("symbol") or "?"
            c = p.get("pool_config") or {}
            idade_h = (agora * 1000 - p["created_at"]) / 3.6e6 if p.get("created_at") else None
            vol24, taxas24 = (p.get("volume") or {}).get("24h"), (p.get("fees") or {}).get("24h")
            # corte rápido só com dado da Meteora (todos precisam passar)
            motivo = None
            if eh_excluida(mint, sym): motivo = "excluída"
            elif p.get("is_blacklisted") or mint in negra: motivo = "lista negra"
            elif c.get("bin_step") not in BIN_STEPS: motivo = "degrau"
            elif c.get("base_fee_pct") is None or not (TAXA_MIN <= c["base_fee_pct"] < TAXA_MAX): motivo = "taxa base"
            elif idade_h is None or not (IDADE_MIN_H < idade_h <= IDADE_MAX_D * 24): motivo = "idade"
            elif vol24 is None or vol24 < VOL24_MIN: motivo = "volume 24h"
            elif taxas24 is None or taxas24 < TAXAS24_MIN: motivo = "taxas 24h"
            elif agora - est["alertados"].get(mint, 0) < REPETE_MINT_H * H: motivo = "já avisado <24h"
            if motivo: barrados[motivo] = barrados.get(motivo, 0) + 1; continue
            candidatos.append((p, meme, sol_eh_y, idade_h))
        if dados[-1].get("volume", {}).get("24h", 0) < VOL24_MIN: break     # lista vem por volume: acabou
    print(f"[busca] pools lidas {vistos}; passaram a parte da Meteora: {len(candidatos)}; barradas {barrados}",
          file=sys.stderr)

    # mesma moeda em 2+ pools: fica a de maior taxa 24h (1 alerta por moeda)
    melhor = {}
    for cand in candidatos:
        m = cand[1]["address"]
        if m not in melhor or cand[0]["fees"]["24h"] > melhor[m][0]["fees"]["24h"]: melhor[m] = cand
    for p, meme, sol_eh_y, idade_h in melhor.values():
        mint, sym = meme["address"], meme.get("symbol") or "?"
        c = p["pool_config"]
        ds, pares_ds = dexscreener(mint); time.sleep(0.3)
        mercado = ds.get("marketCap") if ds else None
        fdv = ds.get("fdv") if ds else None
        var24 = (ds.get("priceChange") or {}).get("h24") if ds else None
        filtros = [
            avalia("Degrau (bin step)", c["bin_step"], lambda v: v in BIN_STEPS, lambda v: False, lambda v: str(v)),
            avalia("Taxa base", c["base_fee_pct"], lambda v: TAXA_MIN <= v < TAXA_MAX, lambda v: v >= 2.7,
                   lambda v: f"{br(v, 2)}%"),
            avalia("Idade da pool", idade_h, lambda v: IDADE_MIN_H < v <= IDADE_MAX_D * 24,
                   lambda v: v < 2 or v > 27 * 24, idade_txt),
            avalia("Valor de mercado", mercado, lambda v: v >= MERCADO_MIN, lambda v: v < 1_000_000, usd),
            avalia("FDV", fdv, lambda v: v <= FDV_MAX, lambda v: v > 18_000_000, usd),
            avalia("Volume 24h", p["volume"]["24h"], lambda v: v >= VOL24_MIN, lambda v: v < 55_000, usd),
            avalia("Taxas 24h", p["fees"]["24h"], lambda v: v >= TAXAS24_MIN, lambda v: v < 1_100, usd),
            avalia("Preço 24h", var24, lambda v: VAR24_MIN <= v <= VAR24_MAX, lambda v: v < 23 or v > 55,
                   lambda v: f"{'+' if v >= 0 else ''}{br(v, 1)}%"),
        ]
        if any(f[1] == "X" for f in filtros):
            print(f"[busca] {sym}: barrado em {[f[0] for f in filtros if f[1] == 'X']}", file=sys.stderr); continue
        rc = rugcheck(mint)
        filtros.append(avalia("Mint authority desligada", None if rc is None else rc["mint_auth"] is None,
                              lambda v: v, lambda v: False, lambda v: "sim" if v else "NÃO (dev pode criar moeda)"))
        filtros.append(avalia("Freeze authority desligada", None if rc is None else rc["freeze_auth"] is None,
                              lambda v: v, lambda v: False, lambda v: "sim" if v else "NÃO (dev pode congelar)"))
        if any(f[1] == "X" for f in filtros):
            print(f"[busca] {sym}: barrado no RugCheck", file=sys.stderr); continue

        alug = node("aluguel", p["address"], QUEDA_FAIXA)
        preco_sol = preco_meme_sol(p, sol_eh_y)
        faltando = [f for f in filtros if f[1] == "sem dado"]
        no_limite = [f for f in filtros if f[1] == "limite"]
        titulo = ("🎂 Layer Cake — CANDIDATO ✅ passou em todos os filtros" if not faltando else
                  "🎂 Layer Cake — ⚠️ CANDIDATO COM DADO FALTANDO (não está aprovado)")
        linhas = [titulo, "", f"{sym} / SOL — pool {p['name']}",
                  f"Moeda (colar na busca): {mint}",
                  f"Pool Meteora: https://app.meteora.ag/dlmm/{p['address']}",
                  f"Gráfico: https://dexscreener.com/solana/{ds['pairAddress'] if ds else mint}", "", "Filtros:"]
        for nome, st, txt in filtros:
            linhas.append(f"{ {'ok': '✅', 'limite': '🟡', 'sem dado': '⚠️'}[st] } {nome}: {txt}"
                          + (" (no limite)" if st == "limite" else ""))
        if rc and rc.get("top1") is not None: linhas.append(f"ℹ️ Maior carteira tem {br(rc['top1'], 1)}% da moeda")
        op = outro_par(pares_ds, p["address"])
        if op: linhas += [""] + op
        linhas += ["", f"Receita: Bid-Ask só SOL (~1 SOL), do preço atual até −{int(QUEDA_FAIXA * 100)}%"
                   + (f" ({alug['degraus']} degraus)." if alug else ".")]
        if alug is None: linhas.append("⚠️ Aluguel que NÃO volta: sem dado (conferir na tela antes de aprovar)")
        elif alug["aluguelSol"] > 0:
            linhas.append(f"⚠️ Aluguel que NÃO volta: ~{br(alug['aluguelSol'], 3)} SOL ({alug['casasFaltando']} casa(s) "
                          f"nova(s) da pool). Com ~1 SOL isso pesa: conferir na tela de confirmação.")
        else: linhas.append("Aluguel que NÃO volta: zero (as casas dessa faixa já existem na pool).")
        linhas.append("Antes de entrar: conferir o X (golpe, dev vendendo, hype falso).")
        telegram("\n".join(linhas), toca=True,
                 grok={"tipo": "candidato", "ticker": sym, "mint": mint, "pool": p["address"]})
        est["alertados"][mint] = agora
        grava_csv(CSV_ALERTAS, {
            "data_utc": agora_utc(), "tipo": "aprovado" if not faltando else "sem dado",
            "moeda": sym, "mint": mint, "pool": p["address"], "bin_step": c["bin_step"], "taxa_base_pct": c["base_fee_pct"],
            "idade_h": round(idade_h, 1), "valor_mercado_usd": mercado, "fdv_usd": fdv, "volume24_usd": p["volume"]["24h"],
            "taxas24_usd": p["fees"]["24h"], "saldo_pool_usd": p.get("tvl"), "var24_pct": var24,
            "mint_auth_off": None if rc is None else rc["mint_auth"] is None,
            "freeze_auth_off": None if rc is None else rc["freeze_auth"] is None,
            "maior_carteira_pct": rc.get("top1") if rc else None,
            "aluguel_sol": alug["aluguelSol"] if alug else None, "preco_meme_em_sol": preco_sol,
            "preco_meme_usd": meme.get("price"), "sol_usd": sol_usd,
            "no_limite": ", ".join(f[0] for f in no_limite), "sem_dado": ", ".join(f[0] for f in faltando)})

# =====================================================================================
# 2) ACOMPANHAMENTO DAS POSIÇÕES ABERTAS
# =====================================================================================
def movimentos_novos(pos, pool, mint_meme, vistas):
    """Entradas/saídas de dinheiro da posição, lidas nas transações dela: variação das reservas da pool.
    Devolve lista de (assinatura, dSOL, dMEME) das transações ainda não vistas (mais antiga primeiro)."""
    sigs = rpc("getSignaturesForAddress", [pos, {"limit": 1000}]) or []
    novas = [s for s in reversed(sigs) if not s.get("err") and s["signature"] not in vistas]
    out = []
    for s in novas:
        t = rpc("getTransaction", [s["signature"], {"encoding": "json", "maxSupportedTransactionVersion": 1,
                                                     "commitment": "confirmed"}])
        if not t: continue
        m = t["meta"]
        def saldo(lst, mint):
            return sum(float(b["uiTokenAmount"]["uiAmountString"] or 0) for b in lst or []
                       if b.get("owner") == pool and b.get("mint") == mint)
        d_sol = saldo(m.get("postTokenBalances"), SOL) - saldo(m.get("preTokenBalances"), SOL)
        d_meme = saldo(m.get("postTokenBalances"), mint_meme) - saldo(m.get("preTokenBalances"), mint_meme)
        out.append((s["signature"], d_sol, d_meme))
    return out

def acompanha():
    if not CARTEIRA: print("[posições] sem CARTEIRA configurada: pulei", file=sys.stderr); return
    lido = node("posicoes", CARTEIRA)
    if lido is None:
        est["falhas_leitura"] += 1
        if est["falhas_leitura"] == 3:
            telegram("🎂 Layer Cake — ⚠️ não consigo ler as posições da carteira há 3 rodadas (~6h). "
                     "Os avisos de saída estão parados até voltar.", toca=True)
        return
    est["falhas_leitura"] = 0
    abertas = set()
    for pl in lido:
        pool = pl["pool"]
        if SOL not in (pl["tokenX"], pl["tokenY"]): continue
        sol_eh_y = pl["tokenY"] == SOL
        mint_meme = pl["tokenX"] if sol_eh_y else pl["tokenY"]
        p_sol = pl["preco"] if sol_eh_y else 1 / pl["preco"]           # preço do meme em SOL
        dp = pool_datapi(pool)
        sym = ((dp["token_x"] if sol_eh_y else dp["token_y"]).get("symbol") if dp else None) or mint_meme[:6]
        ativo, camadas = pl["binAtivo"], len(pl["posicoes"])
        st_pool = est["pools"].setdefault(pool, {})
        for ps in pl["posicoes"]:
            end = ps["endereco"]; abertas.add(end)
            sol_q = ps["y"] if sol_eh_y else ps["x"]; meme_q = ps["x"] if sol_eh_y else ps["y"]
            tx_sol = ps["taxaY"] if sol_eh_y else ps["taxaX"]; tx_meme = ps["taxaX"] if sol_eh_y else ps["taxaY"]
            valor = sol_q + meme_q * p_sol + tx_sol + tx_meme * p_sol
            taxas = tx_sol + tx_meme * p_sol
            reg = est["posicoes"].get(end)
            if reg is None:
                # preço de entrada: Bid-Ask só SOL começa logo abaixo do preço da hora -> degrau vizinho da faixa
                bin_ent = ps["binMax"] + 1 if sol_eh_y else ps["binMin"] - 1
                p_ent = (1 + pl["binStep"] / 1e4) ** bin_ent * 10 ** (pl["decX"] - pl["decY"])
                reg = est["posicoes"][end] = {
                    "pool": pool, "moeda": sym, "aberta_vista_utc": agora_utc(), "binMin": ps["binMin"],
                    "binMax": ps["binMax"], "preco_entrada_sol": p_ent if sol_eh_y else 1 / p_ent,
                    "vol24_entrada": (dp or {}).get("volume", {}).get("24h"), "tvl_entrada": (dp or {}).get("tvl"),
                    "aportado": 0.0, "retirado": 0.0, "vistas": [], "avisos": {}}
            for sig, d_sol, d_meme in movimentos_novos(end, pool, mint_meme, set(reg["vistas"])):
                v = d_sol + d_meme * p_sol          # em SOL; >0 = dinheiro entrou na pool por essa posição
                if v > 0: reg["aportado"] += v
                else: reg["retirado"] += -v
                reg["vistas"].append(sig)
            if reg["aportado"] <= 0: print(f"[posições] {end}: sem aporte identificado ainda", file=sys.stderr); continue
            resultado = valor + reg["retirado"] - reg["aportado"]
            pct = resultado / reg["aportado"]
            n = ps["binMax"] - ps["binMin"] + 1
            dentro = ((ps["binMax"] - ativo + 1) if sol_eh_y else (ativo - ps["binMin"] + 1)) / n
            # "acima da faixa": Bid-Ask só SOL já nasce logo abaixo do preço, então exige o meme +5% ACIMA do topo
            # da faixa (senão o aviso de FECHAR sairia no minuto em que a posição é aberta)
            folga = math.ceil(math.log(1 + ACIMA_FOLGA) / math.log(1 + pl["binStep"] / 1e4))
            acima = ativo > ps["binMax"] + folga if sol_eh_y else ativo < ps["binMin"] - folga
            reg.update({"ultimo_valor": valor, "ultimo_pct": pct, "ultima_leitura_utc": agora_utc()})
            av = reg["avisos"]
            resumo = (f"Valor agora: {br(valor, 3)} SOL | aportado {br(reg['aportado'], 3)} SOL"
                      + (f" | já retirado {br(reg['retirado'], 3)}" if reg["retirado"] > 1e-6 else "")
                      + f"\nResultado em SOL: {'+' if resultado >= 0 else ''}{br(resultado, 3)} SOL "
                        f"({'+' if pct >= 0 else ''}{br(pct * 100, 1)}%) | taxas a receber {br(taxas, 4)} SOL"
                      + f"\nPreço dentro da faixa: {br(max(0, min(1, dentro)) * 100, 0)}% | camadas abertas: {camadas} de {MAX_CAMADAS}"
                      + f"\nPool: https://app.meteora.ag/dlmm/{pool}")
            def avisa(chave, frase):
                if av.get(chave): return
                av[chave] = agora_utc()
                telegram(f"🎂 Layer Cake — POSIÇÃO {sym}/SOL\n{frase}\n\n{resumo}", toca=True,
                         grok={"tipo": f"posicao_{chave}", "ticker": sym, "mint": mint_meme, "pool": pool})
                grava_csv(CSV_POSICOES, {"data_utc": agora_utc(), "evento": chave, "moeda": sym, "pool": pool,
                                         "posicao": end, "valor_sol": valor, "aportado_sol": reg["aportado"],
                                         "retirado_sol": reg["retirado"], "resultado_sol": resultado,
                                         "resultado_pct": pct * 100, "faixa_pct": dentro * 100, "camadas": camadas})
            if pct >= GANHO: avisa("ganho12", f"🟢 Subiu {br(pct * 100, 1)}% em SOL (meta +12%) → regra: FECHAR")
            elif pct > GANHO - 0.03: av.pop("ganho12", None)
            if pct <= PERDA: avisa("perda10", f"🔴 Caiu {br(-pct * 100, 1)}% em SOL (limite −10%) → regra: FECHAR")
            elif pct > PERDA + 0.03: av.pop("perda10", None)
            if acima: avisa("acima", "⬆️ Preço saiu POR CIMA da faixa: a posição virou só SOL e parou de render → regra: FECHAR")
            else: av.pop("acima", None)
            if dentro >= CAMADA_PCT and not acima:
                if camadas < MAX_CAMADAS:
                    avisa("camada", f"🍰 Preço entrou {br(dentro * 100, 0)}% na faixa → hora da camada {camadas + 1} "
                                    f"(mesmo tamanho, mesma receita). Máximo {MAX_CAMADAS}.")
        # "o bolo acabou": volume < metade do da entrada E saldo da pool < entrada E preço < entrada (vs 1ª posição)
        regs = [est["posicoes"][e] for e in (ps["endereco"] for ps in pl["posicoes"]) if e in est["posicoes"]]
        if dp and regs:
            prim = min(regs, key=lambda r: r["aberta_vista_utc"])
            v_ent, t_ent, p_ent = prim.get("vol24_entrada"), prim.get("tvl_entrada"), prim.get("preco_entrada_sol")
            v_now, t_now = dp["volume"]["24h"], dp["tvl"]
            if None not in (v_ent, t_ent, p_ent) and v_now < 0.5 * v_ent and t_now < t_ent and p_sol < p_ent:
                if not st_pool.get("bolo"):
                    st_pool["bolo"] = agora_utc()
                    telegram(f"🎂 Layer Cake — 🧁 O BOLO ACABOU em {sym}/SOL → regra: FECHAR TUDO nessa pool\n"
                             f"Volume 24h {usd(v_now)} (entrada {usd(v_ent)}), saldo da pool {usd(t_now)} "
                             f"(entrada {usd(t_ent)}), preço abaixo do de entrada.\n"
                             f"Pool: https://app.meteora.ag/dlmm/{pool}", toca=True,
                             grok={"tipo": "bolo_acabou", "ticker": sym, "mint": mint_meme, "pool": pool})
            else: st_pool.pop("bolo", None)

    # posições que sumiram da carteira = fechadas: resultado final pelas transações (retirado - aportado)
    for end, reg in list(est["posicoes"].items()):
        if end in abertas or reg.get("fechada"): continue
        dp = pool_datapi(reg["pool"])
        meme, sol_eh_y = lado_sol(dp) if dp else (None, None)
        if meme is None: continue
        p_sol = preco_meme_sol(dp, sol_eh_y) or 0
        for sig, d_sol, d_meme in movimentos_novos(end, reg["pool"], meme["address"], set(reg["vistas"])):
            v = d_sol + d_meme * p_sol
            if v > 0: reg["aportado"] += v
            else: reg["retirado"] += -v
            reg["vistas"].append(sig)
        reg["fechada"] = agora_utc()
        if reg["aportado"] <= 0: continue
        res = reg["retirado"] - reg["aportado"]; pct = res / reg["aportado"]
        telegram(f"🎂 Layer Cake — posição {reg['moeda']}/SOL FECHADA\nAportado {br(reg['aportado'], 3)} SOL, "
                 f"retirado {br(reg['retirado'], 3)} SOL → {'+' if res >= 0 else ''}{br(res, 3)} SOL "
                 f"({'+' if pct >= 0 else ''}{br(pct * 100, 1)}%) contra só segurar o SOL.", toca=False,
                 grok={"tipo": "posicao_fechada", "ticker": reg["moeda"], "mint": meme["address"], "pool": reg["pool"]})
        grava_csv(CSV_POSICOES, {"data_utc": agora_utc(), "evento": "fechada", "moeda": reg["moeda"], "pool": reg["pool"],
                                 "posicao": end, "valor_sol": 0.0, "aportado_sol": reg["aportado"],
                                 "retirado_sol": reg["retirado"], "resultado_sol": res, "resultado_pct": pct * 100,
                                 "faixa_pct": "", "camadas": ""})
    # registro enxuto: posição fechada há mais de 90 dias sai do estado (fica no CSV)
    for end, reg in list(est["posicoes"].items()):
        if reg.get("fechada"):
            t = dt.datetime.strptime(reg["fechada"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
            if agora - t > 90 * 24 * H: del est["posicoes"][end]

# =====================================================================================
if not args.so_posicoes:
    try: busca()
    except Exception as e: print(f"[busca] ERRO {type(e).__name__}: {e}", file=sys.stderr)
if not args.so_busca:
    try: acompanha()
    except Exception as e: print(f"[posições] ERRO {type(e).__name__}: {e}", file=sys.stderr)
json.dump(est, open(EST, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"mensagens {len(enviadas)}")
