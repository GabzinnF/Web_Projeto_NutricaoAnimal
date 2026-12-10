from functools import wraps
import random
from flask import Flask, flash, g, redirect, render_template, request, session, url_for
import jwt
import requests
from rotas import api_post
from routes import (
    cadastrar_usuario,
    get_alertas,
    get_bloco,
    get_galpoes,
    get_insumo,
    get_leitura,
    get_sensor,
    get_setor,
    post_insumo,
    post_sensor,
    post_setor,
    put_galpao,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = "leite_ia"


def sortear_valor():
    # Sorteia temperatura ou umidade entre 1 e 80 quando não é digitado
    return random.randint(1, 80)


@app.before_request
def carregar_usuario_logado():
    token = session.get("access_token")
    g.current_user = None
    if token:
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
            g.current_user = {
                "id": payload.get("sub"),
                "nome": payload.get("nome"),
                "email": payload.get("email"),
            }
        except Exception:
            g.current_user = None


@app.context_processor
def injetar_usuario():
    return {"current_user": g.current_user}


def login_required(funcao):
    @wraps(funcao)
    def wrapper(*args, **kwargs):
        if not session.get("access_token"):
            flash("Faça login para acessar.", "warning")
            return redirect(url_for("login"))
        return funcao(*args, **kwargs)

    return wrapper


def pegar_lista(dados, chave):
    if isinstance(dados, dict):
        return dados.get(chave, [])
    return dados if isinstance(dados, list) else []


def dados_vazios():
    return {
        "galpoes": [],
        "blocos": [],
        "setores": [],
        "insumos": [],
        "sensores": [],
        "leituras": [],
        "alertas": [],
    }


def carregar_dados():
    try:
        return {
            "galpoes": pegar_lista(get_galpoes(), "Galpoes"),
            "blocos": pegar_lista(get_bloco(), "Blocos"),
            "setores": pegar_lista(get_setor(), "Setores"),
            "insumos": pegar_lista(get_insumo(), "Insumos"),
            "sensores": pegar_lista(get_sensor(), "Sensores"),
            "leituras": pegar_lista(get_leitura(), "Leitura"),
            "alertas": pegar_lista(get_alertas(), "Alerta"),
        }
    except requests.exceptions.RequestException:
        return dados_vazios()


def mostrar_resposta(resultado, msg_sucesso="Operação realizada!"):
    dados, status = resultado
    dados = dados if isinstance(dados, dict) else {}
    if status in [200, 201]:
        flash(dados.get("msg", msg_sucesso), "success")
        return True
    flash(dados.get("msg", "Erro na operação."), "danger")
    return False


def enviar_json_api(endpoint, payload, msg_sucesso):
    resp = api_post(endpoint, payload)
    if resp is None:
        flash("Não foi possível conectar na API.", "danger")
        return False
    try:
        corpo = resp.json()
    except ValueError:
        corpo = {}
    return mostrar_resposta((corpo, resp.status_code), msg_sucesso)


@app.route("/")
def home():
    if session.get("access_token"):
        return redirect(url_for("dashboard"))
    return render_template("home.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("form_email", "").strip()
    senha = request.form.get("form_senha", "")
    if not email or not senha:
        flash("Preencha e-mail e senha.", "danger")
        return render_template("login.html")

    resp = api_post("/api/login", {"email": email, "senha": senha})
    if resp is None:
        flash("Não foi possível conectar na API.", "danger")
        return render_template("login.html")

    try:
        data = resp.json()
    except ValueError:
        data = {}

    if resp.status_code == 200:
        session["access_token"] = data.get("access_token")
        flash("Login realizado com sucesso!", "success")
        return redirect(url_for("dashboard"))

    flash(data.get("msg", "E-mail ou senha inválidos."), "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/cadastrar", methods=["GET", "POST"])
def cadastrar():
    if request.method == "GET":
        return render_template("cadastro.html")

    dados = {
        "nome": request.form.get("form_nome", "").strip(),
        "cpf": request.form.get("form_cpf", "").strip(),
        "email": request.form.get("form_email", "").strip(),
        "senha": request.form.get("form_senha", ""),
    }

    try:
        if mostrar_resposta(cadastrar_usuario(dados), "Cadastro realizado!"):
            return redirect(url_for("login"))
    except requests.exceptions.RequestException:
        flash("Erro ao conectar com a API.", "danger")

    return render_template("cadastro.html")


@app.route("/dashboard")
@login_required
def dashboard():
    dados = carregar_dados()
    return render_template(
        "dashboard.html",
        total_galpoes=len(dados["galpoes"]),
        total_blocos=len(dados["blocos"]),
        total_setores=len(dados["setores"]),
        total_insumos=len(dados["insumos"]),
        total_sensores=len(dados["sensores"]),
        total_alertas=len(dados["alertas"]),
        total_leituras=len(dados["leituras"]),
        ultimas_leituras=list(reversed(dados["leituras"]))[:5],
        ultimos_alertas=list(reversed(dados["alertas"]))[:5],
    )


@app.route("/galpoes", methods=["GET", "POST"])
@login_required
def galpoes():
    if request.method == "POST":
        id_editar = request.form.get("form_id_galpao_editar", "").strip()
        status = request.form.get("form_status", "Ativo").strip()

        try:
            if id_editar:
                if mostrar_resposta(put_galpao(id_editar, status), "Galpão atualizado!"):
                    return redirect(url_for("galpoes"))
            else:
                payload = {
                    "nome": request.form.get("form_nome", "").strip(),
                    "descricao": request.form.get("form_descricao", "").strip(),
                    "status": status,
                }
                if enviar_json_api("/api/cadastrar_galpoes", payload, "Galpão cadastrado!"):
                    return redirect(url_for("galpoes"))
        except requests.exceptions.RequestException:
            flash("Erro ao salvar galpão.", "danger")

    dados = carregar_dados()
    return render_template(
        "galpoes.html",
        total_blocos=len(dados["blocos"]),
        galpoes=dados["galpoes"],
    )


@app.route("/blocos", methods=["GET", "POST"])
@login_required
def blocos():
    if request.method == "POST":
        payload = {
            "id_galpao": request.form.get("form_id_galpao", "").strip(),
            "nome": request.form.get("form_nome", "").strip(),
        }
        try:
            if enviar_json_api("/api/cadastrar_blocos", payload, "Bloco cadastrado!"):
                return redirect(url_for("blocos"))
        except requests.exceptions.RequestException:
            flash("Erro ao cadastrar bloco.", "danger")

    dados = carregar_dados()
    return render_template(
        "blocos.html",
        galpoes=dados["galpoes"],
        blocos=dados["blocos"],
        total_blocos=len(dados["blocos"]),
    )


@app.route("/setores", methods=["GET", "POST"])
@login_required
def setores():
    if request.method == "POST":
        nome_setor = (
            request.form.get("form_nome")
            or request.form.get("form_nome_setor")
            or ""
        ).strip()
        try:
            resultado = post_setor(
                nome_setor,
                request.form.get("form_id_insumo"),
                request.form.get("form_id_bloco"),
                request.form.get("form_capacidade"),
                request.form.get("form_quantidade_atual", 0),
            )
            if mostrar_resposta(resultado, "Setor cadastrado!"):
                return redirect(url_for("setores"))
        except requests.exceptions.RequestException:
            flash("Erro ao cadastrar setor.", "danger")

    return render_template("setores.html", **carregar_dados())


@app.route("/insumos", methods=["GET", "POST"])
@login_required
def insumos():
    if request.method == "POST":
        try:
            resultado = post_insumo(
                request.form.get("form_nome"),
                request.form.get("form_tipo"),
                request.form.get("form_umidade_max"),
                request.form.get("form_umidade_min"),
                request.form.get("form_temperatura_max"),
                request.form.get("form_temperatura_min"),
                request.form.get("form_quantidade"),
                request.form.get("form_unidade_medida"),
            )
            if mostrar_resposta(resultado, "Insumo cadastrado!"):
                return redirect(url_for("insumos"))
        except requests.exceptions.RequestException:
            flash("Erro ao cadastrar insumo.", "danger")

    return render_template("insumos.html", **carregar_dados())


@app.route("/sensores", methods=["GET", "POST"])
@login_required
def sensores():
    if request.method == "POST":
        id_setor = request.form.get("form_id_setor")
        try:
            if mostrar_resposta(post_sensor(id_setor), "Sensor vinculado!"):
                return redirect(url_for("sensores"))
        except requests.exceptions.RequestException:
            flash("Erro ao cadastrar sensor.", "danger")

    dados = carregar_dados()
    setores_por_id = {
        str(s.get("id_setor") or s.get("id")): s for s in dados["setores"]
    }
    for sensor in dados["sensores"]:
        setor = setores_por_id.get(str(sensor.get("id_setor")))
        qtd = float((setor or {}).get("quantidade_atual") or 0)
        sensor["status_sensor"] = "Ativo" if qtd > 0 else "Inativo"

    return render_template("sensores.html", **dados)


@app.route("/leituras", methods=["GET", "POST"])
@login_required
def leituras():
    if request.method == "POST":
        id_sensor = request.form.get("form_id_sensor", "").strip()
        temp_digitada = request.form.get("form_temperatura", "").strip()
        umid_digitada = request.form.get("form_umidade", "").strip()

        temperatura = float(temp_digitada) if temp_digitada else float(sortear_valor())
        umidade = float(umid_digitada) if umid_digitada else float(sortear_valor())

        payload = {
            "id_sensor": id_sensor,
            "valor_leitura_temperatura": temperatura,
            "valor_leitura_umidade": umidade,
        }
        msg = f"Leitura registrada! Temp: {temperatura} Graus | Umidade: {umidade}%"
        try:
            if enviar_json_api("/api/cadastrar_leituras", payload, msg):
                return redirect(url_for("leituras"))
        except requests.exceptions.RequestException:
            flash("Erro ao registrar leitura.", "danger")

    return render_template("leituras.html", **carregar_dados())


@app.route("/alertas")
@login_required
def alertas():
    dados = carregar_dados()
    total_alerta = sum(1 for a in dados["alertas"] if a.get("status_") == "Alerta")
    total_normal = sum(1 for a in dados["alertas"] if a.get("status_") == "Normal")

    return render_template(
        "alertas.html",
        total_ativos=total_alerta,
        total_resolvidos=total_normal,
        **dados,
    )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5007)