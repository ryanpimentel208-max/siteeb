import hashlib
import hmac
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse
from dotenv import load_dotenv

load_dotenv()
from barramento_roblox import barramento


BASE_DIR = Path("/app/storage")
ARQUIVO_SESSOES = BASE_DIR / "sessoes_roblox.json"

TEMPO_DESAFIO_SEGUNDOS = 600
TEMPO_OAUTH_STATE_SEGUNDOS = 600
TEMPO_SESSAO_SEGUNDOS = 86400 * 7
NOME_COOKIE_SESSAO = "qg_session_id"
GROUP_ID_PADRAO = 214138500

ROBLOX_OAUTH_AUTHORIZE_URL = "https://apis.roblox.com/oauth/v1/authorize"
ROBLOX_OAUTH_TOKEN_URL = "https://apis.roblox.com/oauth/v1/token"
ROBLOX_OAUTH_USERINFO_URL = "https://apis.roblox.com/oauth/v1/userinfo"


def _ler_api_key_env() -> str:
    return (os.getenv("ROBLOX_API_KEY") or "").strip()


def _ler_group_id_env() -> int:
    bruto = (os.getenv("ROBLOX_GROUP_ID") or "").strip()

    if bruto.isdigit():
        return int(bruto)

    return GROUP_ID_PADRAO


def _ler_oauth_client_id_env() -> str:
    return (os.getenv("ROBLOX_OAUTH_CLIENT_ID") or "").strip()


def _ler_oauth_client_secret_env() -> str:
    return (os.getenv("ROBLOX_OAUTH_CLIENT_SECRET") or "").strip()


def _ler_oauth_redirect_uri_env() -> str | None:
    val = (os.getenv("ROBLOX_OAUTH_REDIRECT_URI") or "").strip()
    return val or None


def _ler_oauth_scopes_env() -> str:
    val = (os.getenv("ROBLOX_OAUTH_SCOPES") or "").strip()
    return val or "openid profile"


def _http_get_json(
    url: str,
    api_key: str | None = None,
    bearer_token: str | None = None,
) -> dict[str, Any]:
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json",
    }

    if api_key:
        headers["x-api-key"] = api_key

    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"

    req = urllib.request.Request(url, headers=headers)

    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_post_form_json(
    url: str,
    form_data: dict[str, str],
) -> dict[str, Any]:
    corpo = urllib.parse.urlencode(form_data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=corpo,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def obter_avatar_roblox(user_id: int) -> str | None:
    try:
        url = (
            "https://thumbnails.roblox.com/v1/users/avatar-headshot"
            f"?userIds={int(user_id)}&size=150x150&format=Png&isCircular=false"
        )

        dados = _http_get_json(url)
        itens = dados.get("data") or []

        if itens and itens[0].get("state") == "Completed" and itens[0].get("imageUrl"):
            return str(itens[0]["imageUrl"])

    except Exception:
        pass

    return None


class AutenticacaoRoblox:
    """Verifica contas Roblox, atualiza cargos e persiste sessões."""

    def __init__(
        self,
        arquivo_sessoes: Path = ARQUIVO_SESSOES,
        segredo_assinatura: str | None = None,
        api_key: str | None = None,
        group_id: int | None = None,
        oauth_client_id: str | None = None,
        oauth_client_secret: str | None = None,
        oauth_redirect_uri: str | None = None,
        oauth_scopes: str | None = None,
    ) -> None:
        self.arquivo_sessoes = arquivo_sessoes

        self.segredo = (
            segredo_assinatura
            or os.getenv("AUTH_SESSION_SECRET")
            or secrets.token_hex(32)
        )

        self.api_key = (api_key or _ler_api_key_env()).strip() or None

        self.group_id = (
            int(group_id)
            if group_id is not None
            else _ler_group_id_env()
        )

        self.oauth_client_id = (
            oauth_client_id if oauth_client_id is not None else _ler_oauth_client_id_env()
        ).strip()
        self.oauth_client_secret = (
            oauth_client_secret
            if oauth_client_secret is not None
            else _ler_oauth_client_secret_env()
        ).strip()
        self.oauth_redirect_uri = (
            oauth_redirect_uri
            if oauth_redirect_uri is not None
            else (_ler_oauth_redirect_uri_env() or "")
        ).strip()
        self.oauth_scopes = (
            oauth_scopes if oauth_scopes is not None else _ler_oauth_scopes_env()
        ).strip() or "openid profile"

        self.desafios: dict[str, dict[str, Any]] = {}
        self.estados_oauth: dict[str, dict[str, Any]] = {}
        self.sessoes: dict[str, dict[str, Any]] = {}

        self._carregar_sessoes()

    def oauth2_configurado(self) -> bool:
        return bool(self.oauth_client_id and self.oauth_client_secret)

    def _resolver_redirect_uri(self, handler: Any) -> str:
        if self.oauth_redirect_uri:
            return self.oauth_redirect_uri

        proto = (
            str(handler.headers.get("X-Forwarded-Proto") or "")
            .split(",")[0]
            .strip()
        )
        if not proto:
            proto = "https" if getattr(handler.connection, "certfile", None) else "http"

        host = (
            str(
                handler.headers.get("X-Forwarded-Host")
                or handler.headers.get("Host")
                or "localhost:8000"
            )
            .split(",")[0]
            .strip()
        )
        return f"{proto}://{host}/api/auth/oauth2/callback"

    def _limpar_estados_oauth_expirados(self) -> None:
        agora = int(time.time())
        expirados = [
            st
            for st, item in self.estados_oauth.items()
            if int(item.get("expira_em", 0)) <= agora
        ]
        for st in expirados:
            del self.estados_oauth[st]

    def criar_url_autorizacao_oauth2(
        self, handler: Any
    ) -> tuple[bool, str]:
        if not self.oauth2_configurado():
            return (
                False,
                "ROBLOX_OAUTH_CLIENT_ID ou ROBLOX_OAUTH_CLIENT_SECRET não configurados.",
            )

        self._limpar_estados_oauth_expirados()

        agora = int(time.time())
        state = secrets.token_urlsafe(24)
        nonce = secrets.token_urlsafe(16)
        redirect_uri = self._resolver_redirect_uri(handler)

        self.estados_oauth[state] = {
            "criado_em": agora,
            "expira_em": agora + TEMPO_OAUTH_STATE_SEGUNDOS,
            "redirect_uri": redirect_uri,
        }

        params = {
            "client_id": self.oauth_client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": self.oauth_scopes,
            "state": state,
            "nonce": nonce,
        }
        return True, f"{ROBLOX_OAUTH_AUTHORIZE_URL}?{urllib.parse.urlencode(params)}"

    def _criar_sessao_para_usuario(
        self,
        uid: int,
        nick: str,
        display_name: str,
        avatar_oauth: str | None = None,
    ) -> dict[str, Any]:
        dados_grupo = self.obter_rank_no_grupo(uid, nick)
        avatar_url = obter_avatar_roblox(uid) or avatar_oauth

        agora = int(time.time())
        expira_em = agora + TEMPO_SESSAO_SEGUNDOS

        nonce = secrets.token_hex(24)

        assinatura = hmac.new(
            self.segredo.encode("utf-8"),
            f"{uid}:{nonce}:{agora}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[:16]

        session_id = f"{nonce}.{assinatura}"

        operador: dict[str, Any] = {
            "user_id": uid,
            "username": nick,
            "display_name": display_name or nick,
            "patente": dados_grupo["patente"],
            "rank": dados_grupo["rank"],
            "no_grupo": dados_grupo["no_grupo"],
            "verificado_em": agora,
            "cargo_sincronizado_em": agora,
            "expira_em": expira_em,
        }

        if avatar_url:
            operador["avatar_url"] = avatar_url

        self._carregar_sessoes()

        ids_antigos = [
            sid
            for sid, dados in self.sessoes.items()
            if isinstance(dados, dict)
            and int(dados.get("user_id") or 0) == uid
        ]

        for sid_antigo in ids_antigos:
            del self.sessoes[sid_antigo]

        self.sessoes[session_id] = operador

        self._salvar_sessoes()

        return {
            "session_id": session_id,
            "expira_em": expira_em,
            "operador": operador,
        }

    def processar_callback_oauth2(
        self,
        code: str | None,
        state: str | None,
        redirect_uri_fallback: str,
    ) -> tuple[bool, dict[str, Any] | str]:
        if not self.oauth2_configurado():
            return (
                False,
                "ROBLOX_OAUTH_CLIENT_ID ou ROBLOX_OAUTH_CLIENT_SECRET não configurados.",
            )

        self._limpar_estados_oauth_expirados()

        codigo_limpo = (code or "").strip()
        estado_limpo = (state or "").strip()

        if not codigo_limpo:
            return False, "Código de autorização OAuth2 ausente."

        if not estado_limpo or estado_limpo not in self.estados_oauth:
            return False, "Estado OAuth2 inválido ou expirado. Tente logar novamente."

        item_estado = self.estados_oauth.pop(estado_limpo)
        redirect_uri = str(item_estado.get("redirect_uri") or redirect_uri_fallback)

        token_resp = _http_post_form_json(
            ROBLOX_OAUTH_TOKEN_URL,
            {
                "client_id": self.oauth_client_id,
                "client_secret": self.oauth_client_secret,
                "grant_type": "authorization_code",
                "code": codigo_limpo,
                "redirect_uri": redirect_uri,
            },
        )

        access_token = str(token_resp.get("access_token") or "").strip()
        if not access_token:
            return False, "Roblox não retornou access_token no OAuth2."

        userinfo = _http_get_json(
            ROBLOX_OAUTH_USERINFO_URL,
            bearer_token=access_token,
        )

        sub_str = str(userinfo.get("sub") or "").strip()
        if not sub_str.isdigit():
            return False, "Não foi possível obter o User ID do usuário via OAuth2."

        uid = int(sub_str)
        usuario_api = self._buscar_usuario_por_id(uid)

        nick = str(
            userinfo.get("preferred_username")
            or userinfo.get("username")
            or (usuario_api or {}).get("name")
            or uid
        ).strip()

        display_name = str(
            userinfo.get("name")
            or userinfo.get("nickname")
            or (usuario_api or {}).get("displayName")
            or nick
        ).strip()

        avatar_oauth = str(userinfo.get("picture") or "").strip() or None

        return True, self._criar_sessao_para_usuario(
            uid=uid,
            nick=nick,
            display_name=display_name,
            avatar_oauth=avatar_oauth,
        )

    def _carregar_sessoes(self) -> None:
        if not self.arquivo_sessoes.exists():
            self.sessoes = {}
            return

        try:
            bruto = json.loads(
                self.arquivo_sessoes.read_text(encoding="utf-8")
            )

            if isinstance(bruto, dict):
                agora = int(time.time())

                self.sessoes = {
                    sid: dados
                    for sid, dados in bruto.items()
                    if isinstance(dados, dict)
                    and int(dados.get("expira_em", 0)) > agora
                }

        except Exception:
            self.sessoes = {}

    def _salvar_sessoes(self) -> None:
        self.arquivo_sessoes.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.arquivo_sessoes.write_text(
            json.dumps(
                self.sessoes,
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    def _limpar_desafios_expirados(self) -> None:
        agora = int(time.time())

        expirados = [
            chave
            for chave, item in self.desafios.items()
            if int(item.get("expira_em", 0)) <= agora
        ]

        for chave in expirados:
            del self.desafios[chave]

    def _buscar_usuario_por_id(
        self,
        user_id: int,
    ) -> dict[str, Any] | None:
        try:
            dados = _http_get_json(
                f"https://users.roblox.com/v1/users/{int(user_id)}"
            )

        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise

        return {
            "id": int(dados["id"]),
            "name": dados.get("name") or str(user_id),
            "displayName": (
                dados.get("displayName")
                or dados.get("name")
                or str(user_id)
            ),
        }

    def buscar_usuario_roblox(
        self,
        identificador: str,
    ) -> dict[str, Any] | None:
        texto = (identificador or "").strip()

        if not texto:
            return None

        if texto.isdigit():
            return self._buscar_usuario_por_id(int(texto))

        payload = json.dumps({
            "usernames": [texto],
            "excludeBannedUsers": False,
        }).encode("utf-8")

        req = urllib.request.Request(
            "https://users.roblox.com/v1/usernames/users",
            data=payload,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=20) as resp:
            dados = json.loads(resp.read().decode("utf-8"))

        lista = dados.get("data") or []

        return lista[0] if lista else None

    def _ler_about_cloud_v2(self, user_id: int) -> str:
        perfil = _http_get_json(
            f"https://apis.roblox.com/cloud/v2/users/{int(user_id)}",
            api_key=self.api_key,
        )

        return str(perfil.get("about") or "")

    def obter_rank_no_grupo(
        self,
        user_id: int,
        username: str = "",
    ) -> dict[str, Any]:
        try:
            dados = _http_get_json(
                f"https://groups.roblox.com/v2/users/{int(user_id)}/groups/roles"
            )

            for item in dados.get("data") or []:
                grupo = item.get("group") or {}
                role = item.get("role") or {}

                if int(grupo.get("id", 0)) == self.group_id:
                    return {
                        "no_grupo": True,
                        "rank": int(role.get("rank", 0)),
                        "patente": str(
                            role.get("name") or "Membro do Grupo"
                        ),
                    }

        except Exception:
            pass

        estado = barramento.obter_estado()

        for m in estado.get("membros") or []:
            mesmo_id = str(m.get("user_id") or "") == str(user_id)

            mesmo_nome = (
                bool(username)
                and (m.get("username") or "").lower() == username.lower()
            )

            if mesmo_id or mesmo_nome:
                return {
                    "no_grupo": True,
                    "rank": int(m.get("rank") or 0),
                    "patente": m.get("cargo_nome") or "Membro do Grupo",
                }

        return {
            "no_grupo": False,
            "rank": 0,
            "patente": "Sem patente no grupo",
        }

    def sincronizar_cargo_operador(
        self,
        operador: dict[str, Any],
        session_id: str | None = None,
    ) -> dict[str, Any]:
        uid = int(operador.get("user_id") or 0)
        nick = str(operador.get("username") or "")

        if uid <= 0:
            return operador

        dados_grupo = self.obter_rank_no_grupo(uid, nick)

        nova_patente = dados_grupo["patente"]
        novo_rank = dados_grupo["rank"]
        novo_no_grupo = dados_grupo["no_grupo"]

        avatar_atual = (
            obter_avatar_roblox(uid)
            or operador.get("avatar_url")
        )

        mudou = (
            operador.get("patente") != nova_patente
            or int(operador.get("rank") or 0) != int(novo_rank)
            or bool(operador.get("no_grupo")) != bool(novo_no_grupo)
            or operador.get("avatar_url") != avatar_atual
        )

        operador["patente"] = nova_patente
        operador["rank"] = novo_rank
        operador["no_grupo"] = novo_no_grupo

        if avatar_atual:
            operador["avatar_url"] = avatar_atual

        operador["cargo_sincronizado_em"] = int(time.time())

        if mudou and session_id and session_id in self.sessoes:
            self.sessoes[session_id] = dict(operador)
            self._salvar_sessoes()

        return operador

    def gerar_desafio(
        self,
        identificador: str,
    ) -> tuple[bool, dict[str, Any] | str]:
        self._limpar_desafios_expirados()

        usuario = self.buscar_usuario_roblox(identificador)

        if not usuario:
            return False, "Usuário do Roblox não encontrado."

        uid = int(usuario["id"])
        nick = usuario.get("name") or identificador.strip()

        codigo = f"QG-{secrets.token_hex(3).upper()}"

        agora = int(time.time())
        expira_em = agora + TEMPO_DESAFIO_SEGUNDOS

        self.desafios[str(uid)] = {
            "user_id": uid,
            "username": nick,
            "display_name": usuario.get("displayName") or nick,
            "codigo": codigo,
            "criado_em": agora,
            "expira_em": expira_em,
        }

        return True, {
            "user_id": uid,
            "username": nick,
            "display_name": usuario.get("displayName") or nick,
            "codigo": codigo,
            "expira_em": expira_em,
            "instrucao": (
                f"Coloque {codigo} na descrição do perfil de {nick} no Roblox "
                "e clique em Verificar e Entrar."
            ),
        }

    def verificar_e_criar_sessao(
        self,
        identificador: str,
        codigo_informado: str | None = None,
    ) -> tuple[bool, dict[str, Any] | str]:
        self._limpar_desafios_expirados()

        usuario = self.buscar_usuario_roblox(identificador)

        if not usuario:
            return False, "Usuário do Roblox não encontrado."

        uid = int(usuario["id"])
        nick = usuario.get("name") or identificador.strip()

        chave = str(uid)
        desafio = self.desafios.get(chave)

        codigo = (
            (codigo_informado or "").strip()
            or (desafio or {}).get("codigo")
        )

        if not codigo:
            return False, (
                "Gere um código ou informe o código presente na descrição do perfil."
            )

        if desafio and int(desafio.get("expira_em", 0)) <= int(time.time()):
            del self.desafios[chave]

            return False, "Código expirado. Gere um novo código."

        about_raw = self._ler_about_cloud_v2(uid)

        about_sem_espacos = about_raw.replace(" ", "")
        codigo_sem_espacos = codigo.replace(" ", "")

        if codigo_sem_espacos.casefold() not in about_sem_espacos.casefold():
            trecho = about_raw.strip() or "(vazio)"

            return (
                False,
                f"Código {codigo} não encontrado na descrição de {nick}. "
                f"Descrição lida (Cloud v2 about): {trecho[:120]}",
            )

        self.desafios.pop(chave, None)

        return True, self._criar_sessao_para_usuario(
            uid=uid,
            nick=nick,
            display_name=usuario.get("displayName") or nick,
        )

    def obter_operador_por_session_id(
        self,
        session_id: str | None,
        atualizar_cargo_grupo: bool = False,
    ) -> dict[str, Any] | None:
        if not session_id:
            return None

        self._carregar_sessoes()

        sid = session_id.strip()
        operador = self.sessoes.get(sid)

        if not operador:
            return None

        if int(operador.get("expira_em", 0)) <= int(time.time()):
            self.encerrar_sessao(sid)
            return None

        copia = dict(operador)

        if atualizar_cargo_grupo:
            copia = self.sincronizar_cargo_operador(
                copia,
                session_id=sid,
            )

        return copia

    def encerrar_sessao(self, session_id: str | None) -> None:
        if not session_id:
            return

        self._carregar_sessoes()

        sid = session_id.strip()

        if sid in self.sessoes:
            del self.sessoes[sid]
            self._salvar_sessoes()


gerenciador_auth = AutenticacaoRoblox()


def extrair_session_id(headers: Any) -> str | None:
    if not headers:
        return None

    header_direto = headers.get("X-Session-Id")

    if header_direto and header_direto.strip():
        return header_direto.strip()

    cookie_header = headers.get("Cookie") or ""

    for parte in cookie_header.split(";"):
        nome, _, valor = parte.strip().partition("=")

        if nome.strip() == NOME_COOKIE_SESSAO and valor.strip():
            return valor.strip()

    return None


def cookie_sessao_header(
    session_id: str,
    max_age: int = TEMPO_SESSAO_SEGUNDOS,
) -> str:
    return (
        f"{NOME_COOKIE_SESSAO}={session_id}; Path=/; Max-Age={max_age}; "
        "HttpOnly; SameSite=Lax"
    )


def cookie_limpar_sessao_header() -> str:
    return (
        f"{NOME_COOKIE_SESSAO}=; Path=/; Max-Age=0; "
        "HttpOnly; SameSite=Lax"
    )


def _responder_json(
    handler: Any,
    payload: dict[str, Any],
    status: int = 200,
    headers_extras: dict[str, str] | None = None,
) -> None:
    corpo = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    handler.send_response(status)

    handler.send_header(
        "Content-Type",
        "application/json; charset=utf-8",
    )

    handler.send_header(
        "Content-Length",
        str(len(corpo)),
    )

    for chave, valor in (headers_extras or {}).items():
        handler.send_header(chave, valor)

    handler.end_headers()
    handler.wfile.write(corpo)


def _redirecionar(
    handler: Any,
    destino: str,
    headers_extras: dict[str, str] | None = None,
) -> None:
    handler.send_response(302)
    handler.send_header("Location", destino)
    for chave, valor in (headers_extras or {}).items():
        handler.send_header(chave, valor)
    handler.end_headers()


def _ler_corpo_json(handler: Any) -> dict[str, Any]:
    tamanho = int(handler.headers.get("Content-Length") or 0)

    if tamanho <= 0:
        return {}

    bruto = handler.rfile.read(tamanho).decode("utf-8")

    if not bruto.strip():
        return {}

    dados = json.loads(bruto)

    return dados if isinstance(dados, dict) else {}


def atender_rota_auth_get(handler: Any) -> bool:
    parsed = urlparse(handler.path)
    caminho = parsed.path

    if caminho == "/api/auth/sessao":
        sid = extrair_session_id(handler.headers)

        operador = gerenciador_auth.obter_operador_por_session_id(
            sid,
            atualizar_cargo_grupo=True,
        )

        _responder_json(
            handler,
            {
                "ok": True,
                "autenticado": bool(operador),
                "operador": operador,
            },
            status=200,
        )

        return True

    if caminho == "/api/auth/oauth2/iniciar":
        ok, resultado = gerenciador_auth.criar_url_autorizacao_oauth2(handler)
        if not ok:
            query_erro = urllib.parse.urlencode({"oauth_erro": resultado})
            _redirecionar(handler, f"/login.html?{query_erro}")
            return True

        _redirecionar(handler, resultado)
        return True

    if caminho == "/api/auth/oauth2/callback":
        qs = parse_qs(parsed.query)
        erro_oauth = (qs.get("error") or [""])[0].strip()
        if erro_oauth:
            desc = (qs.get("error_description") or [erro_oauth])[0].strip()
            query_erro = urllib.parse.urlencode(
                {"oauth_erro": f"Falha no Roblox OAuth2: {desc}"}
            )
            _redirecionar(handler, f"/login.html?{query_erro}")
            return True

        codigo = (qs.get("code") or [""])[0]
        estado = (qs.get("state") or [""])[0]
        redirect_fallback = gerenciador_auth._resolver_redirect_uri(handler)

        try:
            ok, resultado = gerenciador_auth.processar_callback_oauth2(
                code=codigo,
                state=estado,
                redirect_uri_fallback=redirect_fallback,
            )
        except Exception as exc:
            query_erro = urllib.parse.urlencode(
                {"oauth_erro": f"Erro no callback OAuth2: {exc}"}
            )
            _redirecionar(handler, f"/login.html?{query_erro}")
            return True

        if not ok or not isinstance(resultado, dict):
            query_erro = urllib.parse.urlencode({"oauth_erro": str(resultado)})
            _redirecionar(handler, f"/login.html?{query_erro}")
            return True

        session_id = resultado["session_id"]
        _redirecionar(
            handler,
            "/index.html",
            headers_extras={
                "Set-Cookie": cookie_sessao_header(session_id),
            },
        )
        return True

    return False


def atender_rota_auth_post(handler: Any) -> bool:
    caminho = urlparse(handler.path).path

    rotas = (
        "/api/auth/desafio",
        "/api/auth/verificar",
        "/api/auth/logout",
    )

    if caminho not in rotas:
        return False

    try:
        corpo = _ler_corpo_json(handler)

    except Exception:
        _responder_json(
            handler,
            {"ok": False, "erro": "JSON inválido."},
            status=400,
        )
        return True

    if caminho == "/api/auth/desafio":
        usuario = str(corpo.get("usuario") or "").strip()

        if not usuario:
            _responder_json(
                handler,
                {
                    "ok": False,
                    "erro": "Informe o nickname ou User ID do Roblox.",
                },
                status=400,
            )
            return True

        try:
            ok, resultado = gerenciador_auth.gerar_desafio(usuario)

        except Exception as exc:
            _responder_json(
                handler,
                {
                    "ok": False,
                    "erro": f"Falha ao consultar Roblox: {exc}",
                },
                status=502,
            )
            return True

        if not ok:
            _responder_json(
                handler,
                {"ok": False, "erro": resultado},
                status=400,
            )
            return True

        _responder_json(
            handler,
            {"ok": True, **resultado},
            status=200,
        )

        return True

    if caminho == "/api/auth/verificar":
        usuario = str(corpo.get("usuario") or "").strip()
        codigo = str(corpo.get("codigo") or "").strip()

        if not usuario:
            _responder_json(
                handler,
                {
                    "ok": False,
                    "erro": "Informe o nickname ou User ID do Roblox.",
                },
                status=400,
            )
            return True

        try:
            ok, resultado = gerenciador_auth.verificar_e_criar_sessao(
                usuario,
                codigo,
            )

        except Exception as exc:
            _responder_json(
                handler,
                {
                    "ok": False,
                    "erro": f"Falha ao verificar perfil no Roblox: {exc}",
                },
                status=502,
            )
            return True

        if not ok:
            _responder_json(
                handler,
                {"ok": False, "erro": resultado},
                status=400,
            )
            return True

        session_id = resultado["session_id"]

        _responder_json(
            handler,
            {
                "ok": True,
                "session_id": session_id,
                "expira_em": resultado["expira_em"],
                "operador": resultado["operador"],
            },
            status=200,
            headers_extras={
                "Set-Cookie": cookie_sessao_header(session_id),
            },
        )

        return True

    if caminho == "/api/auth/logout":
        sid = extrair_session_id(handler.headers)

        gerenciador_auth.encerrar_sessao(sid)

        _responder_json(
            handler,
            {
                "ok": True,
                "autenticado": False,
                "operador": None,
            },
            status=200,
            headers_extras={
                "Set-Cookie": cookie_limpar_sessao_header(),
            },
        )

        return True

    return False
