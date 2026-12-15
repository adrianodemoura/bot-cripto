# bot001.py - Bot de negociação Binance - COM PERSISTÊNCIA + RECUPERAÇÃO (Opção B) + CONTROLE SALDO
import os
import time
from dotenv import load_dotenv
from binance.client import Client

from functions import enviar_telegram, salvar_estado, carregar_estado

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

MODO_TESTE = os.getenv("MODO_TESTE", "True").lower() in ("true", "1", "yes")
API_KEY = os.getenv("BINANCE_API_KEY", "")
API_SECRET = os.getenv("BINANCE_API_SECRET", "")

if not MODO_TESTE and (not API_KEY or not API_SECRET):
    raise SystemExit("ERRO: MODO_TESTE=False mas chaves não estão no .env")

PAR = "BTCUSDT"
MOEDA_BASE = "BTC"
VALOR_POR_COMPRA = 25.0
QUEDA_PARA_COMPRAR = 0.01
SUBIDA_PARA_VENDER = 0.02
STOP_LOSS = 0.015
TAXA_BINANCE = 0.001

client = Client(API_KEY, API_SECRET, tld='com')

print(f"BOT LIGADO - Modo Teste: {MODO_TESTE} - Par: {PAR}")
enviar_telegram(f"🤖 BOT LIGADO\nModo Teste: {MODO_TESTE}\nPar: {PAR}\nValor por compra: ${VALOR_POR_COMPRA}")

# Carrega estado do arquivo via functions.py
estado = carregar_estado(client=client, moeda_base=MOEDA_BASE, par=PAR)
tem_posicao = estado["tem_posicao"]
preco_compra = estado["preco_compra"]
quantidade_comprada = estado["quantidade_comprada"]
valor_investido = estado["valor_investido"]
ganho_realizado = estado["ganho_realizado"]
ignorar_stop = estado.get("ignorar_stop", False)
avisos_sem_saldo = estado.get("avisos_sem_saldo", 0)  # <- CORRIGIDO, FALTAVA ESSA LINHA

preco_inicial = float(client.get_symbol_ticker(symbol=PAR)['price'])
preco_referencia = estado["preco_referencia"] if estado["preco_referencia"] > 0 else preco_inicial

print(f"Preço inicial: {preco_inicial} | Posição recuperada: {tem_posicao} compra={preco_compra} ignorar_stop={ignorar_stop} avisos={avisos_sem_saldo}")
if tem_posicao:
    enviar_telegram(f"📂 Posição recuperada!\nComprou a: ${preco_compra:.2f}\nQtd: {quantidade_comprada}\nValor: ${valor_investido:.2f}\nIgnorar Stop: {ignorar_stop}")

while True:
    try:
        preco_atual = float(client.get_symbol_ticker(symbol=PAR)['price'])

        if not tem_posicao and preco_atual > preco_referencia:
            preco_referencia = preco_atual

        variacao = (preco_atual - preco_referencia) / preco_referencia if preco_referencia > 0 else 0
        ganho_atual = 0.0
        if tem_posicao:
            ganho_atual = valor_investido * (preco_atual - preco_compra) / preco_compra - (valor_investido * TAXA_BINANCE * 2)

        print(f"Preço: {preco_atual:.2f} | Ref: {preco_referencia:.2f} | Var: {variacao*100:.2f}% | Posição: {tem_posicao} | IgnorarStop: {ignorar_stop} | Avisos: {avisos_sem_saldo} | Ganho atual: ${ganho_atual:.2f}")

        # 1. COMPRA - SÓ SE TIVER SALDO
        if not tem_posicao and variacao <= -QUEDA_PARA_COMPRAR:
            saldo_usdt = 0.0
            if not MODO_TESTE:
                try:
                    saldo = client.get_asset_balance(asset="USDT")
                    saldo_usdt = float(saldo['free'])
                except Exception as e:
                    print(f"Erro ao ver saldo USDT: {e}")
                    saldo_usdt = 0.0
            else:
                saldo_usdt = 999999

            if saldo_usdt < VALOR_POR_COMPRA:
                if avisos_sem_saldo < 3:
                    avisos_sem_saldo += 1
                    msg = f"⚠️ SEM SALDO pra comprar!\nPrecisa: ${VALOR_POR_COMPRA:.2f} USDT\nTem: ${saldo_usdt:.2f} USDT\nPreço BTC: ${preco_atual:.2f}\nAviso {avisos_sem_saldo}/3 - Vou ficar quieto até você recarregar."
                    print(msg)
                    enviar_telegram(msg)
                    salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)
                else:
                    print(f"⏸️ Sem saldo (${saldo_usdt:.2f}) - Já avisei 3x, aguardando recarga em silêncio...")
                time.sleep(60)
                continue

            if avisos_sem_saldo > 0:
                avisos_sem_saldo = 0
                salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)

            print(f"🟢 COMPROU! Caiu {variacao*100:.2f}% | Saldo USDT: ${saldo_usdt:.2f}")
            if not MODO_TESTE:
                r = client.order_market_buy(symbol=PAR, quoteOrderQty=VALOR_POR_COMPRA)
                fills = r.get('fills', [])
                quantidade_comprada = sum(float(f['qty']) for f in fills)
                custo = sum(float(f['qty']) * float(f['price']) for f in fills)
                if quantidade_comprada > 0:
                    preco_compra = custo / quantidade_comprada
                    valor_investido = custo
                else:
                    preco_compra = preco_atual
                    valor_investido = VALOR_POR_COMPRA
                    quantidade_comprada = valor_investido / preco_compra
            else:
                preco_compra = preco_atual
                valor_investido = VALOR_POR_COMPRA
                quantidade_comprada = valor_investido / preco_compra

            tem_posicao = True
            preco_referencia = preco_atual
            ignorar_stop = False
            salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)
            enviar_telegram(f"🟢 COMPROU! Caiu {variacao*100:.2f}%\nPreço: ${preco_atual:.2f}\nValor: ${valor_investido:.2f}\nModo Teste: {MODO_TESTE}")

        # 2. VENDA LUCRO
        elif tem_posicao and preco_atual >= preco_compra * (1 + SUBIDA_PARA_VENDER):
            lucro = valor_investido * (preco_atual - preco_compra) / preco_compra - (valor_investido * TAXA_BINANCE * 2)
            if not MODO_TESTE:
                client.order_market_sell(symbol=PAR, quantity=round(quantidade_comprada, 6))
            ganho_realizado += lucro
            print(f"🔵 VENDEU LUCRO +${lucro:.2f} | Total: ${ganho_realizado:.2f}")
            enviar_telegram(f"🔵 VENDEU COM LUCRO! +${lucro:.2f}\nPreço venda: ${preco_atual:.2f}\nTotal: ${ganho_realizado:.2f}")
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0
            quantidade_comprada = 0.0
            ignorar_stop = False
            salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)

        # 3. STOP LOSS
        elif tem_posicao and not ignorar_stop and preco_atual <= preco_compra * (1 - STOP_LOSS):
            perda = valor_investido * (preco_atual - preco_compra) / preco_compra - (valor_investido * TAXA_BINANCE * 2)
            if not MODO_TESTE:
                client.order_market_sell(symbol=PAR, quantity=round(quantidade_comprada, 6))
            ganho_realizado += perda
            print(f"🔴 STOP LOSS {perda:.2f} | Total: ${ganho_realizado:.2f}")
            enviar_telegram(f"🔴 STOP LOSS! Perda: ${perda:.2f}\nPreço venda: ${preco_atual:.2f}\nTotal: ${ganho_realizado:.2f}")
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0
            quantidade_comprada = 0.0
            ignorar_stop = False
            salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)

        time.sleep(60)

    except Exception as e:
        print(f"Erro: {e}")
        try:
            salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop, avisos_sem_saldo)
        except:
            pass
        time.sleep(60)