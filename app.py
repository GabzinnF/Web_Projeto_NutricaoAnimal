from functools import wraps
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


@app.before_request
def carregar_usuario_logado():
    """Executa antes de cada requisição, lê o JWT da sessão e salva em g.current_user."""
    token = session.get("access_token")
    if token:
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
            g.current_user = {
                "email": payload.get("email"),
                "nome": payload.get("nome"),
                "id": payload.get("sub"),
            }
        except Exception as e:
            print(f"Erro ao decodificar token: {e}")
            g.current_user = None
    else:
        g.current_user = None


@app.context_processor
def injetar_current_user():
    return dict(current_user=g.current_user)


def login_required(f):
    @wraps(f)
    def verificar_login(*args, **kwargs):
        if not session.get("access_token"):
            flash("Faça login para acessar.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)

    return verificar_login


def pegar_lista(dados, chave):
    if isinstance(dados, dict):
        return dados.get(chave, [])
    if isinstance(dados, list):
        return dados
    return []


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


def mostrar_resposta_api(resultado_tuple, msg_padrao_sucesso="Operação realizada!"):
    """Trata o retorno (dados_json, status_code) vindo de enviar_api."""
    dados, status = resultado_tuple
    if not isinstance(dados, dict):
        dados = {}
    if status in [200, 201]:
        flash(dados.get("msg", msg_padrao_sucesso), "success")
        return True
    flash(dados.get("msg", "Não foi possível concluir a operação."), "danger")
    return False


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
    password = request.form.get("form_senha", "")

    if not email or not password:
        flash("Preencha todos os campos.", "danger")
        return render_template("login.html")

    response = api_post("/api/login", {"email": email, "senha": password})
    if response is None:
        flash("Não foi possível conectar na API. Verifique se ela está rodando.", "danger")
        return render_template("login.html")

    try:
        data = response.json()
    except ValueError:
        data = {}

    if response.status_code == 200:
        session["access_token"] = data.get("access_token")
        flash("Login realizado com sucesso!", "success")
        return redirect(url_for("dashboard"))

    flash(data.get("msg", "Credenciais inválidas."), "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    """Remove o token da sessão do usuário e desloga."""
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
        resultado = cadastrar_usuario(dados)
        if mostrar_resposta_api(resultado, "Cadastro realizado com sucesso!"):
            return redirect(url_for("login"))
    except requests.exceptions.RequestException:
        flash("Erro ao conectar com a API.", "danger")

    return render_template("cadastro.html")


@app.route("/dashboard")
@login_required
def dashboard():
    try:
        dados = carregar_dados()

        # Ordena do mais recente para o mais antigo para pegar os últimos itens
        ultimas_leituras = list(reversed(dados["leituras"]))[:5]
        ultimos_alertas = list(reversed(dados["alertas"]))[:5]

        return render_template(
            "dashboard.html",
            total_galpoes=len(dados["galpoes"]),
            total_blocos=len(dados["blocos"]),
            total_setores=len(dados["setores"]),
            total_insumos=len(dados["insumos"]),
            total_sensores=len(dados["sensores"]),
            total_alertas=len(dados["alertas"]),
            total_leituras=len(dados["leituras"]),
            ultimas_leituras=ultimas_leituras,
            ultimos_alertas=ultimos_alertas,
        )
    except requests.exceptions.RequestException as e:
        flash("Não foi possível atualizar os dados.", "danger")
        print(e)
        return render_template(
            "dashboard.html",
            total_galpoes=0,
            total_blocos=0,
            total_setores=0,
            total_insumos=0,
            total_sensores=0,
            total_alertas=0,
            total_leituras=0,
            ultimas_leituras=[],
            ultimos_alertas=[],
        )


@app.route("/galpoes", methods=["GET", "POST"])
@login_required
def galpoes():
    if request.method == "POST":
        try:
            id_editar = request.form.get("form_id_galpao_editar", "").strip()
            status = request.form.get("form_status", "Ativo").strip()

            if id_editar:
                resultado = put_galpao(id_editar, status)
                if mostrar_resposta_api(resultado, "Galpão atualizado!"):
                    return redirect(url_for("galpoes"))
            else:
                nome = request.form.get("form_nome", "").strip()
                descricao = request.form.get("form_descricao", "").strip()
                resp = api_post(
                    "/api/cadastrar_galpoes",
                    {"nome": nome, "descricao": descricao, "status": status},
                )
                if resp is None:
                    flash("Erro ao conectar com a API.", "danger")
                else:
                    try:
                        corpo = resp.json()
                    except ValueError:
                        corpo = {}
                    if mostrar_resposta_api((corpo, resp.status_code), "Galpão cadastrado!"):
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
        try:
            nome = request.form.get("form_nome", "").strip()
            id_galpao = request.form.get("form_id_galpao", "").strip()
            resp = api_post(
                "/api/cadastrar_blocos",
                {"id_galpao": id_galpao, "nome": nome},
            )
            if resp is None:
                flash("Erro ao conectar com a API.", "danger")
            else:
                try:
                    corpo = resp.json()
                except ValueError:
                    corpo = {}
                if mostrar_resposta_api((corpo, resp.status_code), "Bloco cadastrado!"):
                    return redirect(url_for("blocos"))
        except requests.exceptions.RequestException as e:
            print(e)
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
    try:
        if request.method == "POST":
            nome_setor = (
                request.form.get("form_nome")
                or request.form.get("form_nome_setor")
                or request.form.get("form_nome_sensor")
                or ""
            ).strip()

            resultado = post_setor(
                nome_setor,
                request.form.get("form_id_insumo"),
                request.form.get("form_id_bloco"),
                request.form.get("form_capacidade"),
                request.form.get("form_quantidade_atual", 0),
            )

            if mostrar_resposta_api(resultado, "Setor cadastrado!"):
                return redirect(url_for("setores"))

        return render_template("setores.html", **carregar_dados())

    except requests.exceptions.RequestException:
        flash("Erro ao carregar setores.", "danger")
        return render_template("setores.html", **dados_vazios())


@app.route("/insumos", methods=["GET", "POST"])
@login_required
def insumos():
    try:
        if request.method == "POST":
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

            if mostrar_resposta_api(resultado, "Insumo cadastrado!"):
                return redirect(url_for("insumos"))

        return render_template("insumos.html", **carregar_dados())

    except requests.exceptions.RequestException:
        flash("Erro ao carregar insumos.", "danger")
        return render_template("insumos.html", **dados_vazios())


@app.route("/sensores", methods=["GET", "POST"])
@login_required
def sensores():
    try:
        if request.method == "POST":
            id_setor = request.form.get("form_id_setor") or request.form.get("form_nome_sensor")
            resultado = post_sensor(id_setor)

            if mostrar_resposta_api(resultado, "Sensor vinculado com sucesso!"):
                return redirect(url_for("sensores"))

        dados = carregar_dados()

        setores_por_id = {
            str(s.get("id_setor") or s.get("id")): s for s in dados["setores"]
        }

        for sensor in dados["sensores"]:
            setor = setores_por_id.get(str(sensor.get("id_setor")))
            quantidade = float((setor or {}).get("quantidade_atual") or 0)
            sensor["status_sensor"] = "Ativo" if quantidade > 0 else "Inativo"

        return render_template("sensores.html", **dados)

    except requests.exceptions.RequestException:
        flash("Erro ao carregar sensores.", "danger")
        return render_template("sensores.html", **dados_vazios())


@app.route("/leituras")
@login_required
def leituras():
    try:
        return render_template("leituras.html", **carregar_dados())
    except requests.exceptions.RequestException:
        flash("Erro ao carregar leituras.", "danger")
        return render_template("leituras.html", **dados_vazios())


@app.route("/alertas")
@login_required
def alertas():
    try:
        dados = carregar_dados()

        ativos = [
            a for a in dados["alertas"]
            if a.get("status_") != "RESOLVIDO"
        ]

        resolvidos = [
            a for a in dados["alertas"]
            if a.get("status_") == "RESOLVIDO"
        ]

        return render_template(
            "alertas.html",
            total_ativos=len(ativos),
            total_resolvidos=len(resolvidos),
            **dados,
        )
    except requests.exceptions.RequestException:
        flash("Erro ao carregar alertas.", "danger")
        return render_template(
            "alertas.html",
            **dados_vazios(),
            total_ativos=0,
            total_resolvidos=0,
        )


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5007)