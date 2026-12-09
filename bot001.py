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
# client = Client(API_KEY, API_SECRET, testnet=MODO_TESTE)
client = Client(API_KEY, API_SECRET, testnet=True, tld='us')

print(f"BOT LIGADO - Modo Teste: {MODO_TESTE} - Par: {PAR}")

# Pega o preço inicial como referência
preco_inicial = float(client.get_symbol_ticker(symbol=PAR)['price'])
preco_referencia = preco_inicial
tem_posicao = False
preco_compra = 0

print(f"Preço inicial do BTC: {preco_inicial}")

while True:
    try:
        preco_atual = float(client.get_symbol_ticker(symbol=PAR)['price'])
        variacao = (preco_atual - preco_referencia) / preco_referencia

        print(f"Preço: {preco_atual:.2f} | Variação: {variacao*100:.2f}% | Posição: {tem_posicao}")

        # 1. REGRA DE COMPRA: caiu 2% e não tem posição
        if not tem_posicao and variacao <= -QUEDA_PARA_COMPRAR:
            print(f"🟢 COMPROU! Caiu {variacao*100:.2f}%")
            if not MODO_TESTE:
                # Ordem real de R$ 25
                client.order_market_buy(symbol=PAR, quoteOrderQty=VALOR_POR_COMPRA)
            
            preco_compra = preco_atual
            tem_posicao = True
            preco_referencia = preco_atual

        # 2. REGRA DE VENDA COM LUCRO: subiu 3% depois da compra
        elif tem_posicao and preco_atual >= preco_compra * (1 + SUBIDA_PARA_VENDER):
            lucro = VALOR_POR_COMPRA * SUBIDA_PARA_VENDER
            print(f"🔵 VENDEU COM LUCRO! +${lucro:.2f}")
            if not MODO_TESTE:
                # Vende tudo que comprou
                saldo = client.get_asset_balance(asset='BTC')
                client.order_market_sell(symbol=PAR, quantity=float(saldo['free']))
            
            tem_posicao = False
            preco_referencia = preco_atual

        # 3. REGRA DE STOP LOSS: caiu 5% depois da compra, para pra não perder tudo
        elif tem_posicao and preco_atual <= preco_compra * (1 - STOP_LOSS):
            print(f"🔴 STOP LOSS! Perdeu 5%. Parando pra te proteger.")
            if not MODO_TESTE:
                saldo = client.get_asset_balance(asset='BTC')
                client.order_market_sell(symbol=PAR, quantity=float(saldo['free']))
            
            tem_posicao = False
            preco_referencia = preco_atual

        time.sleep(60)  # Espera 1 minuto e verifica de novo

    except Exception as e:
        print(f"Erro: {e}")
        time.sleep(60)
