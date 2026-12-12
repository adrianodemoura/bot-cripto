# Bot de negociação de criptomoedas na Binance
import os
import requests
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