# Bot de negociação de criptomoedas na Binance
import os
import requests
import json
from dotenv import load_dotenv

# Carrega o .env que está na mesma pasta do script
load_dotenv()

# Carrega variáveis de ambiente do arquivo .env
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Função para enviar mensagens para o Telegram
def enviar_telegram(msg):
    try:
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            print("Telegram não configurado")
            return
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": msg}, timeout=5)
    except Exception as e:
        print(f"Erro Telegram: {e}")

# Função para obter o caminho do arquivo de estado
def get_arquivo_estado():
    return os.path.join(os.path.dirname(__file__), "estado.json")

# Função para salvar o estado atual em um arquivo JSON
def salvar_estado(tem_posicao, preco_compra, quantidade_comprada, valor_investido, preco_referencia, ganho_realizado, ignorar_stop=False):
    estado = {
        "tem_posicao": tem_posicao,
        "preco_compra": preco_compra,
        "quantidade_comprada": quantidade_comprada,
        "valor_investido": valor_investido,
        "preco_referencia": preco_referencia,
        "ganho_realizado": ganho_realizado,
        "ignorar_stop": ignorar_stop
    }
    arquivo = get_arquivo_estado()
    tmp = arquivo + ".tmp"
    with open(tmp, "w") as f:
        json.dump(estado, f)
    os.replace(tmp, arquivo)
    print(f"💾 Estado salvo: posição={tem_posicao} compra=${preco_compra:.2f} ignorar_stop={ignorar_stop}")
    return estado

# Função para carregar o estado do arquivo JSON, ou recuperar da Binance se não existir
def carregar_estado(client=None, moeda_base="BTC", par="BTCUSDT"):
    arquivo = get_arquivo_estado()
    if os.path.exists(arquivo):
        try:
            with open(arquivo, "r") as f:
                e = json.load(f)
            # Garante que o campo existe mesmo se o arquivo for antigo
            if "ignorar_stop" not in e:
                e["ignorar_stop"] = False
            print(f"📂 Estado recuperado: {e}")
            return e
        except Exception as ex:
            print(f"Erro lendo estado.json: {ex}")

    if client is not None:
        try:
            saldo = client.get_asset_balance(asset=moeda_base)
            qtd = float(saldo['free']) + float(saldo['locked'])
            if qtd > 0.00001:
                print(f"⚠️ Achou {qtd} {moeda_base} na Binance sem arquivo! Recuperando...")
                preco_atual_tmp = float(client.get_symbol_ticker(symbol=par)['price'])
                estado = {
                    "tem_posicao": True,
                    "preco_compra": preco_atual_tmp,
                    "quantidade_comprada": qtd,
                    "valor_investido": qtd * preco_atual_tmp,
                    "preco_referencia": preco_atual_tmp,
                    "ganho_realizado": 0.0,
                    "ignorar_stop": False
                }
                salvar_estado(**estado)
                return estado
        except Exception as ex:
            print(f"Erro recuperando saldo Binance: {ex}")

    return {
        "tem_posicao": False,
        "preco_compra": 0,
        "quantidade_comprada": 0.0,
        "valor_investido": 0.0,
        "preco_referencia": 0,
        "ganho_realizado": 0.0,
        "ignorar_stop": False
    }