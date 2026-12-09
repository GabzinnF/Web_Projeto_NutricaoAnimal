import os
from dotenv import load_dotenv
from flask import session
import requests

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://10.135.232.17:5000").rstrip("/")


def get_headers():
    """Gera o cabeçalho padrão com o Token JWT, se existir na sessão."""
    token = session.get("access_token")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def api_post(endpoint, payload):
    endpoint = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    url = f"{API_BASE_URL}{endpoint}"
    try:
        resposta = requests.post(url, json=payload, headers=get_headers(), timeout=10)
        return resposta
    except requests.exceptions.RequestException as e:
        print(f"Erro de comunicação com a API [POST {endpoint}]: {e}")
        return None


def api_put(endpoint, payload):
    endpoint = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    url = f"{API_BASE_URL}{endpoint}"
    try:
        resposta = requests.put(url, json=payload, headers=get_headers(), timeout=10)
        return resposta
    except requests.exceptions.RequestException as e:
        print(f"Erro de comunicação com a API [PUT {endpoint}]: {e}")
        return None


def api_get(endpoint):
    endpoint = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    url = f"{API_BASE_URL}{endpoint}"
    try:
        return requests.get(url, headers=get_headers(), timeout=10)
    except requests.exceptions.RequestException as e:
        print(f"Erro de comunicação com a API [GET {endpoint}]: {e}")
        return None