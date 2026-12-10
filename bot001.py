import os
import time
from binance.client import Client

# ============ CONFIGURAÇÕES - MUDE AQUI ============
# Deixa MODO_TESTE = True pra testar sem gastar dinheiro real
MODO_TESTE = True

# Suas chaves - NUNCA coloca direto no código, coloca nas variáveis do sistema
# Na Binance: Perfil > Gerenciamento de API > Criar API
# Marca SÓ: "Enable Spot & Margin Trading" - NUNCA marca "Enable Withdrawals"
API_KEY = os.getenv("BINANCE_API_KEY", "SUA_CHAVE_AQUI")
API_SECRET = os.getenv("BINANCE_API_SECRET", "SUA_CHAVE_SECRETA_AQUI")

PAR = "BTCUSDT"  # Bitcoin / USDT
VALOR_POR_COMPRA = 25.0  # em USDT - seus R$ 25 por vez
QUEDA_PARA_COMPRAR = 0.01  # 1% de queda = compra
SUBIDA_PARA_VENDER = 0.02  # 2% de subida = vende e lucra
STOP_LOSS = 0.05  # 5% de perda = para tudo

# ============ INÍCIO DO BOT ============
client = Client(API_KEY, API_SECRET, tld='us')

print(f"BOT LIGADO - Modo Teste: {MODO_TESTE} - Par: {PAR}")

# Pega o preço inicial como referência
preco_inicial = float(client.get_symbol_ticker(symbol=PAR)['price'])
preco_referencia = preco_inicial
tem_posicao = False
preco_compra = 0
ganho_realizado = 0.0
valor_investido = 0.0

print(f"Preço inicial do BTC: {preco_inicial}")

while True:
    try:
        preco_atual = float(client.get_symbol_ticker(symbol=PAR)['price'])
        variacao = (preco_atual - preco_referencia) / preco_referencia

        ganho_atual = 0.0
        if tem_posicao:
            ganho_atual = valor_investido * (preco_atual - preco_compra) / preco_compra

        print(
            f"Preço: {preco_atual:.2f} | Variação: {variacao*100:.2f}% "
            f"| Posição: {tem_posicao}"
            f"| Ganho atual: ${ganho_atual:.2f}"
            f"| Ganho realizado: ${ganho_realizado:.2f}"
        )

        # 1. REGRA DE COMPRA: caiu o percentual configurado e não tem posição
        if not tem_posicao and variacao <= -QUEDA_PARA_COMPRAR:
            print(f"🟢 COMPROU! Caiu {variacao*100:.2f}%")
            if not MODO_TESTE:
                # Ordem real de R$ 25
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
                    valor_investido = float(
                        resposta_compra.get(
                            'cummulativeQuoteQty',
                            VALOR_POR_COMPRA,
                        )
                    )
            else:
                preco_compra = preco_atual
                valor_investido = VALOR_POR_COMPRA
            
            tem_posicao = True
            preco_referencia = preco_atual

        # 2. REGRA DE VENDA COM LUCRO: subiu o percentual configurado depois da compra
        elif tem_posicao and preco_atual >= preco_compra * (1 + SUBIDA_PARA_VENDER):
            lucro = valor_investido * (preco_atual - preco_compra) / preco_compra
            if not MODO_TESTE:
                # Vende tudo que comprou
                saldo = client.get_asset_balance(asset='BTC')
                client.order_market_sell(symbol=PAR, quantity=float(saldo['free']))

            ganho_realizado += lucro
            print(
                f"🔵 VENDEU COM LUCRO! +${lucro:.2f} "
                f"(sem taxas) | Ganho realizado total: ${ganho_realizado:.2f}"
            )
            
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0

        # 3. REGRA DE STOP LOSS: caiu 5% depois da compra, para pra não perder tudo
        elif tem_posicao and preco_atual <= preco_compra * (1 - STOP_LOSS):
            perda = valor_investido * (preco_atual - preco_compra) / preco_compra
            if not MODO_TESTE:
                saldo = client.get_asset_balance(asset='BTC')
                client.order_market_sell(symbol=PAR, quantity=float(saldo['free']))

            ganho_realizado += perda
            print(
                f"🔴 STOP LOSS! Perda: ${perda:.2f} "
                f"(sem taxas) | Ganho realizado total: ${ganho_realizado:.2f}"
            )
            
            tem_posicao = False
            preco_referencia = preco_atual
            preco_compra = 0
            valor_investido = 0.0

        time.sleep(60)  # Espera 1 minuto e verifica de novo

    except Exception as e:
        print(f"Erro: {e}")
        time.sleep(60)
