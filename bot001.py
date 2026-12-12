# Bot de negociação de criptomoedas na Binance
import os
import time
import requests

# Carrega variáveis de ambiente do arquivo .env
from dotenv import load_dotenv
from binance.client import Client

# Importa a função de enviar mensagens para o Telegram
from functions import enviar_telegram

# Carrega o .env que está na mesma pasta do script
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# ============ CONFIGURAÇÕES - MUDE AQUI ============
# MODO_TESTE vem do .env: True = simula, False = opera de verdade
MODO_TESTE = os.getenv("MODO_TESTE", "True").lower() in ("true", "1", "yes")

# Chaves da API da Binance vêm do .env
API_KEY = os.getenv("BINANCE_API_KEY", "")
API_SECRET = os.getenv("BINANCE_API_SECRET", "")

# Trava de segurança: não deixa operar de verdade sem chave
if not MODO_TESTE and (not API_KEY or not API_SECRET):
    raise SystemExit("ERRO: MODO_TESTE=False mas BINANCE_API_KEY / BINANCE_API_SECRET não estão no .env")

# Par de negociação, moeda base, valor por compra, etc.
PAR = "BTCUSDT"
MOEDA_BASE = "BTC"  # Moeda que a gente compra
VALOR_POR_COMPRA = 25.0  # em USDT
QUEDA_PARA_COMPRAR = 0.01  # 1% de queda = compra
SUBIDA_PARA_VENDER = 0.02  # 2% de subida = vende
STOP_LOSS = 0.015  # 1.5% de perda = stop - CORRIGIDO
TAXA_BINANCE = 0.001  # 0.1% por operação

# ============ INÍCIO DO BOT ============
# tld='com' para Binance Global (Brasil) - CORRIGIDO
client = Client(API_KEY, API_SECRET, tld='com')

print(f"BOT LIGADO - Modo Teste: {MODO_TESTE} - Par: {PAR}")
enviar_telegram(f"🤖 BOT LIGADO\nModo Teste: {MODO_TESTE}\nPar: {PAR}\nValor por compra: ${VALOR_POR_COMPRA}")

preco_inicial = float(client.get_symbol_ticker(symbol=PAR)['price'])
preco_referencia = preco_inicial
tem_posicao = False
preco_compra = 0
quantidade_comprada = 0.0
ganho_realizado = 0.0
valor_investido = 0.0

# Printa o preço inicial do BTC
print(f"Preço inicial do BTC: {preco_inicial}")

# Loop principal do bot
while True:
    try:
        preco_atual = float(client.get_symbol_ticker(symbol=PAR)['price'])

        # CORREÇÃO 1: Se não tem posição, a referência acompanha o preço
        # Se o preço subiu, sobe a referência junto pra não ficar travado
        if not tem_posicao and preco_atual > preco_referencia:
            preco_referencia = preco_atual

        variacao = (preco_atual - preco_referencia) / preco_referencia

        ganho_atual = 0.0
        if tem_posicao:
            # Desconta taxa de compra + venda no ganho atual
            ganho_atual = valor_investido * (preco_atual - preco_compra) / preco_compra - (valor_investido * TAXA_BINANCE * 2)

        print(
            f"Preço: {preco_atual:.2f} | Ref: {preco_referencia:.2f} | Variação: {variacao*100:.2f}% "
            f"| Posição: {tem_posicao}"
            f"| Ganho atual: ${ganho_atual:.2f}"
            f"| Ganho realizado: ${ganho_realizado:.2f}"
        )

        # 1. COMPRA
        if not tem_posicao and variacao <= -QUEDA_PARA_COMPRAR:
            print(f"🟢 COMPROU! Caiu {variacao*100:.2f}%")
            if not MODO_TESTE:
                resposta_compra = client.order_market_buy(
                    symbol=PAR,
                    quoteOrderQty=VALOR_POR_COMPRA,
                )
                fills = resposta_compra.get('fills', [])
                quantidade_comprada = sum(float(fill['qty']) for fill in fills)
                custo_comprado = sum(
                    float(fill['qty']) * float(fill['price'])
                    for fill in fills
                )
                if quantidade_comprada > 0:
                    preco_compra = custo_comprado / quantidade_comprada
                    valor_investido = custo_comprado
                else:
                    preco_compra = preco_atual
                    valor_investido = VALOR_POR_COMPRA
                    # Fallback: calcula quantidade aproximada
                    quantidade_comprada = valor_investido / preco_compra
            else:
                preco_compra = preco_atual
                valor_investido = VALOR_POR_COMPRA
                quantidade_comprada = valor_investido / preco_compra
            
            tem_posicao = True
            preco_referencia = preco_atual
            enviar_telegram(f"🟢 COMPROU! Caiu {variacao*100:.2f}%\nPreço: ${preco_atual:.2f}\nValor: ${valor_investido:.2f}\nModo Teste: {MODO_TESTE}")

        # 2. VENDA COM LUCRO
        elif tem_posicao and preco_atual >= preco_compra * (1 + SUBIDA_PARA_VENDER):
            # Lucro já descontando taxas
            lucro_bruto = valor_investido * (preco_atual - preco_compra) / preco_compra
            lucro = lucro_bruto - (valor_investido * TAXA_BINANCE * 2)
            if not MODO_TESTE:
                # CORREÇÃO 3: Vende SÓ o que o bot comprou, não o saldo todo
                # Arredonda pra 6 casas pra não dar erro de precisão na Binance
                qtd_venda = round(quantidade_comprada, 6)
                client.order_market_sell(symbol=PAR, quantity=qtd_venda)

            ganho_realizado += lucro
            print(
                f"🔵 VENDEU COM LUCRO! +${lucro:.2f} "
                f"(já com taxas) | Total: ${ganho_realizado:.2f}"
            )
            enviar_telegram(f"🔵 VENDEU COM LUCRO! +${lucro:.2f}\nPreço venda: ${preco_atual:.2f}\nTotal realizado: ${ganho_realizado:.2f}\nModo Teste: {MODO_TESTE}")
            
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0
            quantidade_comprada = 0.0

        # 3. STOP LOSS
        elif tem_posicao and preco_atual <= preco_compra * (1 - STOP_LOSS):
            perda_bruta = valor_investido * (preco_atual - preco_compra) / preco_compra
            perda = perda_bruta - (valor_investido * TAXA_BINANCE * 2)
            if not MODO_TESTE:
                qtd_venda = round(quantidade_comprada, 6)
                client.order_market_sell(symbol=PAR, quantity=qtd_venda)

            ganho_realizado += perda
            print(
                f"🔴 STOP LOSS! Perda: ${perda:.2f} "
                f"(já com taxas) | Total: ${ganho_realizado:.2f}"
            )
            enviar_telegram(f"🔴 STOP LOSS! Perda: ${perda:.2f}\nPreço venda: ${preco_atual:.2f}\nTotal realizado: ${ganho_realizado:.2f}\nModo Teste: {MODO_TESTE}")
            
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0
            quantidade_comprada = 0.0

        time.sleep(60)

    except Exception as e:
        print(f"Erro: {e}")
        time.sleep(60)