# Radar Layer Cake (robô 2)

Só **lê dados** e manda aviso no Telegram. Não tem chave de carteira, não assina transação, não posta em lugar nenhum.
Separado do robô 1 (alerta-graduacao).

A cada ~2h:
1. **Busca** pools DLMM meme/SOL da Meteora que passam em TODOS os filtros de entrada (degrau 80/100, taxa base 1% a <3%,
   idade 1h–30 dias, valor de mercado ≥ US$900 mil, FDV ≤ US$20 mi, volume 24h ≥ US$50 mil, taxas 24h ≥ US$1 mil,
   preço 24h entre +20% e +60%, mint/freeze authority desligadas pela RugCheck, fora da `lista_negra.txt`,
   sem majors/stablecoins/LSTs/ações tokenizadas, 1 aviso por moeda a cada 24h). Dado faltando = "⚠️ sem dado", nunca aprovado.
   O aviso traz o aluguel que NÃO volta (casas novas da pool) para a faixa do preço atual até −73%.
2. **Acompanha** as posições abertas da carteira (endereço público no secret `CARTEIRA`), medindo em SOL:
   +12% / −10%, preço 5% acima da faixa, preço 50% dentro da faixa (camada 2/3, máx. 3) e "o bolo acabou"
   (volume 24h < metade do da entrada E saldo da pool < entrada E preço < entrada).

Histórico: `estado/alertas_historico.csv` e `estado/posicoes_historico.csv` (backup como artifact a cada execução).
Teste local: `npm install` e `python radar.py` (sem `--enviar` só imprime).
