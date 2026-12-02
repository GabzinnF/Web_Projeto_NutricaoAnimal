from flask import g, session
import requests
import os
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = 'http://10.135.232.21:5003'

def get_headers():
    """Gera o cabeçalho padrão com o Token JWT, se existir na sessão."""
    token = session.get('access_token')
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}

def api_post(endpoint, payload):
    """
        Metodo genérico para requisições POST para a API.
    """
    url = f"{API_BASE_URL}{endpoint}"

    try:
        # timeout=10: Se a API não responder em 10 segundos, cancela!
        resposta = requests.post(url, json=payload, headers=get_headers(),timeout=5)
        print(f"rota:{endpoint} - status_code:{resposta}")
        return resposta
    # Captura QUALQUER erro de rede (Sem internet, API caiu, Timeout)
    except requests.exceptions.RequestException as e:
        print(f"Erro de comunicação com a API [POST {endpoint}]: {e}")
        return None  # Retorna Nulo de forma silenciosa para o app.py tratar

def api_get(endpoint):
    """
        Método genérico para requisições GET para a API.
    """
    url = f"{API_BASE_URL}{endpoint}"
    try:
        return requests.get(url, headers=get_headers(), timeout=2)
    except requests.exceptions.RequestException as e:
        print(f"Erro de comunicação com a API [GET {endpoint}]:{e}")
        return None


