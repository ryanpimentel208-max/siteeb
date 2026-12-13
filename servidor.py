import json
import os
import threading
import time
import unicodedata
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from barramento_roblox import barramento
from codigos_promocao import gerenciador_codigos
from entregar_patente import ServicoEntregaPatente
from loja_e_historico import banco_historico, gerenciador_coins
from login import (
    atender_rota_auth_get,
    atender_rota_auth_post,
    extrair_session_id,
    gerenciador_auth,
)
from roblox_api import RobloxGrupoClient
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent / "storage"
ARQUIVO_FICHAS_PROMOCAO = BASE_DIR / "dados" / "fichas_promocao.json"
ARQUIVO_WL_CONCEDIDA = BASE_DIR / "dados" / "wl_concedida.json"
_LOCK_WL_CONCEDIDA = threading.RLock()

ARQUIVOS_PUBLICOS = {
    "/index.html",
    "/login.html",
    "/login.css",
    "/login.js",
    "/style.css",
    "/polish.css",
    "/fx.js",
    "/login-polish.css",
    "/mobile.css",
    "/script.js",
    "/image.png",
}

ROBLOX_API_KEY = (os.getenv("ROBLOX_API_KEY") or "").strip()
ROBLOX_GROUP_ID_RAW = (os.getenv("ROBLOX_GROUP_ID") or "").strip()

GROUP_ID: int | None = int(ROBLOX_GROUP_ID_RAW) if ROBLOX_GROUP_ID_RAW.isdigit() else None

cliente_roblox = (
    RobloxGrupoClient(group_id=GROUP_ID, api_key=ROBLOX_API_KEY or None)
    if GROUP_ID is not None
    else None
)

servico_promocao = (
    ServicoEntregaPatente(group_id=GROUP_ID, api_key=ROBLOX_API_KEY or None)
    if GROUP_ID is not None
    else None
)

CAPITACAO_HORAS: dict[str, int] = {
    "[RCT] Recruta": 2,
    "[SLD] Soldado": 4,
    "[CBO] Cabo": 8,
    "[T-SGT] Terceiro Sargento": 14,
    "[S-SGT] Segundo Sargento": 24,
    "[P-SGT] Primeiro Sargento": 36,
    "[SUB-TEN] Sub Tenente": 48,
    "[CDTE] Cadete": 64,
    "[ASAO] Aspirante a Oficial": 84,
    "[S-TEN] Segundo Tenente": 108,
    "[P-TEN] Primeiro Tenente": 136,
    "[CAP] Capitão": 176,
    "[MAJ] Major": 220,
    "[TEN-CEL] Tenente Coronel": 268,
    "[CEL] Coronel": 320,
    "[GE-BGD] General de Brigada": 376,
    "[GE-DVI] General de Divisão": 432,
    "[GE-EX] General de Exército": 488,
    "[EL] Elite": 544,
    "[AG-EL] Agente de Elite": 600,
    "[EL-SM] Elite Suprema": 650,
    "[SUB-CMD] Subcomandante": 700,
    "[CMD] Comandante": 726,
    "[COR] Corregedoria do exército": 750,
    "[MRH] Marechal": 834,
}


def _normalizar_patente(nome: str) -> str:
    texto = str(nome or "").strip().lower()
    texto = "".join(
        ch for ch in unicodedata.normalize("NFD", texto) if unicodedata.category(ch) != "Mn"
    )
    return " ".join(texto.split())


CAPITACAO_NORMALIZADA: dict[str, tuple[str, int]] = {
    _normalizar_patente(k): (k, v) for k, v in CAPITACAO_HORAS.items()
}


def _obter_capitacao_patente(patente: str) -> tuple[str, int] | None:
    norm = _normalizar_patente(patente)
    if not norm:
        return None
    if norm in CAPITACAO_NORMALIZADA:
        return CAPITACAO_NORMALIZADA[norm]
    for chave_norm, dados in CAPITACAO_NORMALIZADA.items():
        if chave_norm in norm or norm in chave_norm:
            return dados
    return None


def _formatar_tempo_restante(segundos: int) -> str:
    seg = max(0, int(segundos))
    h = seg // 3600
    m = (seg % 3600) // 60
    s = seg % 60
    return f"{h:02d}h {m:02d}m {s:02d}s"


def _obter_rank_operador(operador: dict[str, Any] | None) -> int:
    if not isinstance(operador, dict):
        return 0
    try:
        return int(operador.get("rank") or 0)
    except (TypeError, ValueError):
        return 0


def _carregar_wl_concedida() -> list[dict[str, Any]]:
    with _LOCK_WL_CONCEDIDA:
        if not ARQUIVO_WL_CONCEDIDA.exists():
            return []
        try:
            dados = json.loads(ARQUIVO_WL_CONCEDIDA.read_text(encoding="utf-8"))
            return dados if isinstance(dados, list) else []
        except Exception:
            return []


def _salvar_wl_concedida(lista: list[dict[str, Any]]) -> None:
    with _LOCK_WL_CONCEDIDA:
        ARQUIVO_WL_CONCEDIDA.parent.mkdir(parents=True, exist_ok=True)
        ARQUIVO_WL_CONCEDIDA.write_text(
            json.dumps(lista, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def _usuario_possui_wl_concedida(operador: dict[str, Any] | None) -> bool:
    if not isinstance(operador, dict):
        return False
    uid_str = str(operador.get("user_id") or "").strip()
    nick_lower = str(operador.get("username") or "").strip().lower()
    if not uid_str and not nick_lower:
        return False

    for item in _carregar_wl_concedida():
        if not isinstance(item, dict):
            continue
        item_uid = str(item.get("user_id") or "").strip()
        item_nick = str(item.get("username") or "").strip().lower()
        if (uid_str and uid_str != "0" and item_uid == uid_str) or (
            nick_lower and item_nick == nick_lower
        ):
            return True
    return False


def _conceder_wl_usuario(
    nickname: str, concedido_por: str
) -> tuple[bool, dict[str, Any] | str]:
    nome_limpo = str(nickname or "").strip()
    if not nome_limpo:
        return False, "Informe o nome da pessoa no Roblox."

    membro_cache = barramento.obter_membro_por_nome(nome_limpo)
    usuario_api = (
        cliente_roblox.resolver_usuario_por_username(nome_limpo)
        if not membro_cache and cliente_roblox is not None
        else None
    )

    uid_raw = (membro_cache or {}).get("user_id") or (usuario_api or {}).get("user_id")
    uid_int = int(uid_raw) if str(uid_raw or "").isdigit() else None
    username_oficial = str(
        (usuario_api or {}).get("username")
        or (membro_cache or {}).get("username")
        or nome_limpo
    ).strip()

    with _LOCK_WL_CONCEDIDA:
        lista = _carregar_wl_concedida()
        for item in lista:
            if not isinstance(item, dict):
                continue
            item_uid = item.get("user_id")
            item_nick = str(item.get("username") or "").strip().lower()
            if (uid_int and item_uid and int(item_uid) == uid_int) or (
                item_nick == username_oficial.lower()
            ):
                if uid_int and not item.get("user_id"):
                    item["user_id"] = uid_int
                item["username"] = username_oficial
                _salvar_wl_concedida(lista)
                return True, item

        registro = {
            "user_id": uid_int,
            "username": username_oficial,
            "concedido_por": str(concedido_por or "Operador"),
            "concedido_em": int(time.time()),
        }
        lista.insert(0, registro)
        _salvar_wl_concedida(lista)
        return True, registro


def _carregar_fichas_promocao() -> list[dict[str, Any]]:
    if not ARQUIVO_FICHAS_PROMOCAO.exists():
        return []
    try:
        dados = json.loads(ARQUIVO_FICHAS_PROMOCAO.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except Exception:
        return []


def _salvar_ficha_promocao(ficha: dict[str, Any]) -> None:
    fichas = _carregar_fichas_promocao()
    fichas.insert(0, ficha)
    ARQUIVO_FICHAS_PROMOCAO.parent.mkdir(parents=True, exist_ok=True)
    ARQUIVO_FICHAS_PROMOCAO.write_text(
        json.dumps(fichas, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _sincronizar_cdp_estado(salvar: bool = True) -> list[dict[str, Any]]:
    estado = barramento.obter_estado()
    if not isinstance(estado, dict):
        return []

    agora = int(time.time())
    cdp_atual = estado.get("cdp")
    if not isinstance(cdp_atual, list):
        cdp_atual = []

    membros = estado.get("membros") if isinstance(estado.get("membros"), list) else []
    membros_por_nick: dict[str, dict[str, Any]] = {}
    membros_por_uid: dict[str, dict[str, Any]] = {}
    for m in membros:
        if not isinstance(m, dict):
            continue
        uid_m = str(m.get("user_id") or "").strip()
        nick_m = str(m.get("username") or m.get("name") or "").strip().lower()
        if uid_m and uid_m != "0":
            membros_por_uid[uid_m] = m
        if nick_m:
            membros_por_nick[nick_m] = m

    por_chave: dict[str, dict[str, Any]] = {}
    for item in cdp_atual:
        if not isinstance(item, dict):
            continue
        copia = dict(item)
        uid_c = str(copia.get("user_id") or "").strip()
        nick_c = str(copia.get("username") or "").strip()
        membro_ref = membros_por_uid.get(uid_c) or membros_por_nick.get(nick_c.lower())
        if (not uid_c or uid_c == "0") and membro_ref:
            uid_ref = str(membro_ref.get("user_id") or "").strip()
            if uid_ref.isdigit():
                copia["user_id"] = int(uid_ref)
                uid_c = uid_ref
        if not nick_c and membro_ref:
            nick_c = str(membro_ref.get("username") or membro_ref.get("name") or "").strip()
            copia["username"] = nick_c

        chave = f"id:{uid_c}" if uid_c and uid_c != "0" else f"nick:{nick_c.lower()}"
        if chave != "nick:":
            por_chave[chave] = copia

    for m in membros:
        if not isinstance(m, dict):
            continue
        uid = str(m.get("user_id") or "").strip()
        nick = str(m.get("username") or m.get("name") or "").strip()
        patente = str(
            m.get("cargo_nome") or m.get("role_name") or m.get("patente") or ""
        ).strip()
        if not nick and not uid:
            continue

        chave = f"id:{uid}" if uid and uid != "0" else f"nick:{nick.lower()}"
        cap = _obter_capitacao_patente(patente)
        existente = por_chave.get(chave)

        if not cap:
            por_chave.pop(chave, None)
            continue

        patente_oficial, horas = cap
        duracao_seg = horas * 3600

        if not existente or _normalizar_patente(
            existente.get("patente") or ""
        ) != _normalizar_patente(patente_oficial):
            por_chave[chave] = {
                "user_id": int(uid)
                if uid.isdigit()
                else (existente.get("user_id") if existente else None),
                "username": nick or (existente.get("username") if existente else ""),
                "patente": patente_oficial,
                "horas_exigidas": horas,
                "inicio_em": agora,
                "fim_em": agora + duracao_seg,
            }
        else:
            if uid.isdigit():
                existente["user_id"] = int(uid)
            existente["username"] = nick or existente.get("username") or ""
            existente["patente"] = patente_oficial
            existente["horas_exigidas"] = horas
            if not existente.get("fim_em"):
                inicio = int(existente.get("inicio_em") or agora)
                existente["inicio_em"] = inicio
                existente["fim_em"] = inicio + duracao_seg

    lista_enriquecida: list[dict[str, Any]] = []
    for _, reg in por_chave.items():
        fim_em = int(reg.get("fim_em") or agora)
        restante = max(0, fim_em - agora)
        if restante <= 0:
            continue
        reg["restante_segundos"] = restante
        reg["em_cdp"] = True
        reg["restante_formatado"] = _formatar_tempo_restante(restante)
        lista_enriquecida.append(reg)

    estado["cdp"] = lista_enriquecida
    barramento.definir_cdp(lista_enriquecida)
    if salvar:
        salvar_fn = getattr(barramento, "salvar_disco", None)
        if callable(salvar_fn):
            try:
                salvar_fn()
            except Exception:
                pass

    return lista_enriquecida


def _verificar_bloqueio_cdp_por_nick(nick: str) -> tuple[bool, str]:
    alvo = str(nick or "").strip().lower()
    if not alvo:
        return False, ""
    lista_cdp = _sincronizar_cdp_estado(salvar=False)
    for item in lista_cdp:
        nome_cdp = str(item.get("username") or "").strip().lower()
        restante = int(item.get("restante_segundos") or 0)
        if nome_cdp == alvo and restante > 0:
            patente = item.get("patente") or "patente atual"
            tempo = _formatar_tempo_restante(restante)
            return (
                True,
                f"{item.get('username') or nick} está em CDP ({patente}) — resta {tempo}.",
            )
    return False, ""


def _remover_ou_reduzir_cdp(
    user_id: int | str | None, username: str = "", horas: int | None = None
) -> tuple[bool, str]:
    estado = barramento.obter_estado()
    if not isinstance(estado, dict):
        return False, "Estado do grupo indisponível."

    agora = int(time.time())
    cdp_lista = estado.get("cdp")
    if not isinstance(cdp_lista, list):
        cdp_lista = []

    uid_str = str(user_id or "").strip()
    nick_alvo = str(username or "").strip().lower()

    encontrou_ativo = False
    nova_lista: list[dict[str, Any]] = []

    for item in cdp_lista:
        if not isinstance(item, dict):
            continue
        item_uid = str(item.get("user_id") or "").strip()
        item_nick = str(item.get("username") or "").strip().lower()
        mesmo = (uid_str and uid_str != "0" and item_uid == uid_str) or (
            bool(nick_alvo) and item_nick == nick_alvo
        )
        fim_em = int(item.get("fim_em") or 0)
        restante = max(0, fim_em - agora)

        if mesmo and restante > 0:
            encontrou_ativo = True
            if horas is None:
                continue

            reducao_seg = max(1, int(horas)) * 3600
            novo_restante = max(0, restante - reducao_seg)
            if novo_restante <= 0:
                continue

            copia = dict(item)
            copia["fim_em"] = agora + novo_restante
            copia["restante_segundos"] = novo_restante
            copia["em_cdp"] = True
            copia["restante_formatado"] = _formatar_tempo_restante(novo_restante)
            nova_lista.append(copia)
        elif restante > 0:
            nova_lista.append(item)

    if not encontrou_ativo:
        return False, f"{username or 'Militar'} não possui CDP ativo no momento."

    estado["cdp"] = nova_lista
    barramento.definir_cdp(nova_lista)
    salvar_fn = getattr(barramento, "salvar_disco", None)
    if callable(salvar_fn):
        try:
            salvar_fn()
        except Exception:
            pass

    if horas is None:
        return True, f"CDP removido de {username or 'militar'}."
    return True, f"Removidas {horas}h de CDP de {username or 'militar'}."


def _registrar_resultados_no_historico(
    resultados: list[dict[str, Any]], origem: str = "PROMOCAO"
) -> None:
    for r in resultados:
        if not isinstance(r, dict) or not r.get("sucesso"):
            continue
        novo_cargo = str(r.get("novo_cargo") or "").strip()
        if not novo_cargo:
            continue
        banco_historico.registrar_promocao(
            username=str(r.get("username") or "").strip(),
            user_id=r.get("user_id"),
            cargo_anterior=str(r.get("cargo_anterior") or "").strip(),
            novo_cargo=novo_cargo,
            novo_rank=int(r.get("novo_rank") or 0),
            origem=origem,
        )


class HandlerSite(SimpleHTTPRequestHandler):
    """Servidor HTTP do painel de comando com autenticação e setores restritos por rank."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(Path(__file__).resolve().parent), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _enviar_json(
        self,
        payload: dict[str, Any],
        status: int = 200,
        headers_extras: dict[str, str] | None = None,
    ) -> None:
        corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        for chave, valor in (headers_extras or {}).items():
            self.send_header(chave, valor)
        self.end_headers()
        self.wfile.write(corpo)

    def _ler_corpo_json(self) -> dict[str, Any]:
        tamanho = int(self.headers.get("Content-Length") or 0)
        if tamanho <= 0:
            return {}
        bruto = self.rfile.read(tamanho).decode("utf-8")
        if not bruto.strip():
            return {}
        dados = json.loads(bruto)
        return dados if isinstance(dados, dict) else {}

    def _obter_operador_logado(
        self, atualizar_cargo_grupo: bool = False
    ) -> dict[str, Any] | None:
        sid = extrair_session_id(self.headers)
        return gerenciador_auth.obter_operador_por_session_id(
            sid,
            atualizar_cargo_grupo=atualizar_cargo_grupo,
        )

    def _eh_rank_alto_wl(self, operador: dict[str, Any] | None) -> bool:
        return _obter_rank_operador(operador) in (254, 255) or _obter_rank_operador(operador) >= 254

    def _tem_permissao_wl(self, operador: dict[str, Any] | None) -> bool:
        if not operador:
            return False
        if _obter_rank_operador(operador) >= 254:
            return True
        return _usuario_possui_wl_concedida(operador)

    def _tem_permissao_registros_promocao(self, operador: dict[str, Any] | None) -> bool:
        rank = _obter_rank_operador(operador)
        return 251 <= rank <= 255

    def _excluir_todos_dados_usuario(self, operador: dict[str, Any]) -> None:
        uid_str = str(operador.get("user_id") or "").strip()
        nick_lower = str(operador.get("username") or "").strip().lower()

        with gerenciador_coins._lock:
            chaves_remover = []
            for chave, reg in gerenciador_coins._usuarios.items():
                if not isinstance(reg, dict):
                    continue
                r_uid = str(reg.get("user_id") or "").strip()
                r_nick = str(reg.get("username") or "").strip().lower()
                if (uid_str and uid_str != "0" and r_uid == uid_str) or (
                    nick_lower and r_nick == nick_lower
                ):
                    chaves_remover.append(chave)
            for chave in chaves_remover:
                gerenciador_coins._usuarios.pop(chave, None)
            gerenciador_coins.salvar()

        with banco_historico._lock:
            banco_historico._registros = [
                reg
                for reg in banco_historico._registros
                if not (
                    isinstance(reg, dict)
                    and (
                        (uid_str and uid_str != "0" and str(reg.get("user_id") or "").strip() == uid_str)
                        or (nick_lower and str(reg.get("username") or "").strip().lower() == nick_lower)
                    )
                )
            ]
            banco_historico.salvar()

        estado = barramento.obter_estado()
        if isinstance(estado, dict):
            cdp_atual = estado.get("cdp") if isinstance(estado.get("cdp"), list) else []
            novo_cdp = [
                item
                for item in cdp_atual
                if not (
                    isinstance(item, dict)
                    and (
                        (uid_str and uid_str != "0" and str(item.get("user_id") or "").strip() == uid_str)
                        or (nick_lower and str(item.get("username") or "").strip().lower() == nick_lower)
                    )
                )
            ]
            estado["cdp"] = novo_cdp
            barramento.definir_cdp(novo_cdp)

        with _LOCK_WL_CONCEDIDA:
            lista_wl = [
                item
                for item in _carregar_wl_concedida()
                if not (
                    isinstance(item, dict)
                    and (
                        (uid_str and uid_str != "0" and str(item.get("user_id") or "").strip() == uid_str)
                        or (nick_lower and str(item.get("username") or "").strip().lower() == nick_lower)
                    )
                )
            ]
            _salvar_wl_concedida(lista_wl)

        if servico_promocao is not None:
            servico_promocao.fila = [
                m
                for m in servico_promocao.fila
                if not (
                    isinstance(m, dict)
                    and (
                        (uid_str and uid_str != "0" and str(m.get("user_id") or "").strip() == uid_str)
                        or (nick_lower and str(m.get("username") or "").strip().lower() == nick_lower)
                    )
                )
            ]

    def _registrar_log_wl(self, registro: dict[str, Any]) -> None:
        for nome_metodo in (
            "registrar_auditoria",
            "registrar_evento",
            "adicionar_auditoria",
            "registrar_log",
        ):
            fn = getattr(barramento, nome_metodo, None)
            if callable(fn):
                try:
                    fn(registro)
                    return
                except Exception:
                    pass

        estado = barramento.obter_estado()
        if isinstance(estado, dict):
            logs = estado.get("registro_auditoria")
            if not isinstance(logs, list):
                logs = []
                estado["registro_auditoria"] = logs
            logs.insert(0, registro)
            salvar_fn = getattr(barramento, "salvar_disco", None)
            if callable(salvar_fn):
                try:
                    salvar_fn()
                except Exception:
                    pass

    def _atualizar_sessoes_se_operador_alterado(
        self, resultados: list[dict[str, Any]]
    ) -> None:
        sucessos_por_uid: dict[int, dict[str, Any]] = {}
        for r in resultados:
            if r.get("sucesso") and r.get("user_id"):
                sucessos_por_uid[int(r["user_id"])] = r

        if not sucessos_por_uid:
            return

        alterou = False
        for _, sessao in gerenciador_auth.sessoes.items():
            uid = int(sessao.get("user_id") or 0)
            if uid in sucessos_por_uid:
                info = sucessos_por_uid[uid]
                sessao["patente"] = info.get("novo_cargo") or sessao.get("patente")
                sessao["rank"] = int(info.get("novo_rank") or sessao.get("rank") or 0)
                alterou = True

        if alterou:
            gerenciador_auth._salvar_sessoes()

    def _payload_painel(
        self,
        atualizar_cargo_grupo: bool = False,
        operador_ja_resolvido: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        _sincronizar_cdp_estado(salvar=True)
        estado = barramento.obter_estado()
        banco_historico.sincronizar_com_estado(estado)
        fila = list(servico_promocao.fila) if servico_promocao else []
        operador = (
            operador_ja_resolvido
            if operador_ja_resolvido is not None
            else self._obter_operador_logado(atualizar_cargo_grupo=atualizar_cargo_grupo)
        )
        if operador is not None:
            operador = dict(operador)
            operador["wl_concedida"] = _usuario_possui_wl_concedida(operador)
            operador["pode_wl"] = self._tem_permissao_wl(operador)
            operador["pode_conceder_wl"] = self._eh_rank_alto_wl(operador)
            operador["pode_registros_promocao"] = self._tem_permissao_registros_promocao(operador)

        codigos_lista = gerenciador_codigos.listar_codigos()
        coins_status = gerenciador_coins.obter_status_usuario(
            (operador or {}).get("user_id"),
            (operador or {}).get("username") or "",
        )
        historico_lista = banco_historico.listar_ordem_crescente()
        fichas_lista = (
            _carregar_fichas_promocao()
            if self._tem_permissao_registros_promocao(operador)
            else []
        )
        wl_concedidos_lista = (
            _carregar_wl_concedida() if self._eh_rank_alto_wl(operador) else []
        )
        return {
            "ok": True,
            "autenticado": bool(operador),
            "operador": operador,
            "group_id": GROUP_ID,
            "estado": estado,
            "fila_promocao": fila,
            "codigos_disponiveis": gerenciador_codigos.contar_disponiveis(),
            "codigos": codigos_lista,
            "coins": coins_status,
            "historico_patentes": historico_lista,
            "fichas_promocao": fichas_lista,
            "wl_concedidos": wl_concedidos_lista,
        }

    def do_GET(self) -> None:
        caminho = urlparse(self.path).path

        if atender_rota_auth_get(self):
            return

        if ".." in caminho or "%" in caminho:
            self._enviar_json({"ok": False, "erro": "Caminho inválido."}, status=400)
            return

        if (
            caminho.startswith("/api/")
            and not caminho.startswith("/api/auth/")
            and caminho not in ("/api/estado", "/api/sincronizar")
        ):
            self._enviar_json({"ok": False, "erro": "Rota não encontrada."}, status=404)
            return

        if not caminho.startswith("/api/") and caminho not in ARQUIVOS_PUBLICOS and caminho != "/":
            self._enviar_json({"ok": False, "erro": "Arquivo não encontrado."}, status=404)
            return

        if caminho in ("/", "/index.html"):
            if self._obter_operador_logado(atualizar_cargo_grupo=True) is None:
                self.send_response(302)
                self.send_header("Location", "/login.html")
                self.end_headers()
                return
            if caminho == "/":
                self.path = "/index.html"

        if caminho == "/api/estado":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if operador is None:
                self._enviar_json(
                    {"ok": False, "erro": "Sessão não autenticada."},
                    status=401,
                )
                return
            self._enviar_json(
                self._payload_painel(
                    atualizar_cargo_grupo=False, operador_ja_resolvido=operador
                ),
                status=200,
            )
            return

        if caminho == "/api/sincronizar":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if operador is None:
                self._enviar_json(
                    {"ok": False, "erro": "Sessão não autenticada."},
                    status=401,
                )
                return
            if cliente_roblox is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return
            try:
                cliente_roblox.sincronizar_tudo()
                _sincronizar_cdp_estado(salvar=True)
                self._enviar_json(
                    self._payload_painel(
                        atualizar_cargo_grupo=True, operador_ja_resolvido=operador
                    ),
                    status=200,
                )
            except Exception as exc:
                self._enviar_json(
                    {"ok": False, "erro": f"Falha ao sincronizar com o Roblox: {exc}"},
                    status=502,
                )
            return

        super().do_GET()

    def do_POST(self) -> None:
        if atender_rota_auth_post(self):
            return

        caminho = urlparse(self.path).path

        if (
            caminho.startswith("/api/")
            and self._obter_operador_logado(atualizar_cargo_grupo=False) is None
        ):
            self._enviar_json(
                {"ok": False, "erro": "Sessão não autenticada. Faça login em /login.html."},
                status=401,
            )
            return

        try:
            corpo = self._ler_corpo_json()
        except Exception:
            self._enviar_json({"ok": False, "erro": "JSON inválido."}, status=400)
            return

        if caminho == "/api/usuario/excluir-dados":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=False)
            if not operador:
                self._enviar_json({"ok": False, "erro": "Sessão não autenticada."}, status=401)
                return
            self._excluir_todos_dados_usuario(operador)
            sid = extrair_session_id(self.headers)
            if sid and sid in gerenciador_auth.sessoes:
                gerenciador_auth.sessoes.pop(sid, None)
                gerenciador_auth._salvar_sessoes()
            self._enviar_json(
                {"ok": True, "mensagem": "Todos os seus dados armazenados foram excluídos."},
                status=200,
            )
            return

        if caminho == "/api/coins/diario":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=False)
            if not operador:
                self._enviar_json({"ok": False, "erro": "Sessão não autenticada."}, status=401)
                return

            ok, res = gerenciador_coins.resgatar_diario(
                operador.get("user_id"), operador.get("username") or ""
            )
            if not ok:
                self._enviar_json({"ok": False, "erro": res}, status=400)
                return

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["mensagem"] = res.get("mensagem") or "Coins diários resgatados."
            self._enviar_json(payload, status=200)
            return

        if caminho == "/api/coins/comprar":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if not operador:
                self._enviar_json({"ok": False, "erro": "Sessão não autenticada."}, status=401)
                return

            if servico_promocao is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return

            item_id = str(corpo.get("item") or "").strip().lower()
            ok, res = gerenciador_coins.comprar_item(
                item_id=item_id,
                operador=operador,
                servico_promocao=servico_promocao,
                remover_cdp_fn=_remover_ou_reduzir_cdp,
            )
            if not ok:
                self._enviar_json({"ok": False, "erro": res}, status=400)
                return

            if res.get("resultado"):
                self._atualizar_sessoes_se_operador_alterado([res["resultado"]])
                _registrar_resultados_no_historico([res["resultado"]], origem="LOJA_COINS")
                operador = self._obter_operador_logado(atualizar_cargo_grupo=True) or operador

            self._registrar_log_wl({
                "autor_username": operador.get("username") or "Operador",
                "acao": f"LOJA_COINS -> {res.get('mensagem')}",
            })

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["mensagem"] = res.get("mensagem") or "Compra concluída."
            self._enviar_json(payload, status=200)
            return

        if caminho == "/api/wl/conceder":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if not self._eh_rank_alto_wl(operador):
                self._enviar_json(
                    {"ok": False, "erro": "Acesso restrito a rank 254 e 255."},
                    status=403,
                )
                return

            nickname = str(corpo.get("nickname") or corpo.get("username") or "").strip()
            ok, res = _conceder_wl_usuario(
                nickname=nickname,
                concedido_por=str((operador or {}).get("username") or "Operador"),
            )
            if not ok or not isinstance(res, dict):
                self._enviar_json({"ok": False, "erro": str(res)}, status=400)
                return

            self._registrar_log_wl({
                "autor_username": (operador or {}).get("username") or "Operador",
                "acao": f"CONCEDER_WL -> {res.get('username')}",
            })

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["concedido"] = res
            payload["mensagem"] = f"Acesso ao painel de WL concedido para {res.get('username')}."
            self._enviar_json(payload, status=200)
            return

        if caminho == "/api/codigos/gerar":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if not self._tem_permissao_wl(operador):
                self._enviar_json(
                    {"ok": False, "erro": "Acesso restrito a rank 254, 255 ou WL concedida."},
                    status=403,
                )
                return

            tipo_codigo = str(corpo.get("tipo_codigo") or "promover").strip().lower()
            try:
                limite_resgate = int(corpo.get("limite_resgate") or 0)
            except (TypeError, ValueError):
                limite_resgate = 0

            try:
                tempo_valor = int(corpo.get("tempo_ativado") or 0)
            except (TypeError, ValueError):
                tempo_valor = 0

            unidade = str(corpo.get("unidade_tempo") or "minutos").strip().lower()
            multiplicadores = {
                "segundos": 1,
                "minutos": 60,
                "horas": 3600,
                "dias": 86400,
            }
            duracao_segundos = tempo_valor * multiplicadores.get(unidade, 60)
            bloquear_cdp = bool(corpo.get("bloquear_cdp", True))
            cdp_remover_tudo = bool(corpo.get("cdp_remover_tudo", True))

            try:
                cdp_horas_remover = int(corpo.get("cdp_horas_remover") or 0)
            except (TypeError, ValueError):
                cdp_horas_remover = 0

            try:
                quantidade_coins = int(corpo.get("quantidade_coins") or 0)
            except (TypeError, ValueError):
                quantidade_coins = 0

            ok, res = gerenciador_codigos.gerar_codigo(
                criado_por=str(operador.get("username") or "Operador"),
                limite_resgate=limite_resgate,
                duracao_segundos=duracao_segundos,
                tipo_codigo=tipo_codigo,
                bloquear_cdp=bloquear_cdp,
                cdp_remover_tudo=cdp_remover_tudo,
                cdp_horas_remover=cdp_horas_remover,
                quantidade_coins=quantidade_coins,
            )
            if not ok:
                self._enviar_json({"ok": False, "erro": res}, status=400)
                return

            self._registrar_log_wl({
                "autor_username": operador.get("username") or "Operador",
                "acao": f"GERAR_CODIGO [{res['tipo_codigo']}] -> {res['codigo']} (limite {res['limite_resgate']})",
            })

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["codigo_gerado"] = res
            payload["mensagem"] = f"Código {res['codigo']} gerado com sucesso."
            self._enviar_json(payload, status=200)
            return

        if caminho == "/api/codigos/resgatar":
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if not operador:
                self._enviar_json(
                    {"ok": False, "erro": "Sessão não autenticada."},
                    status=401,
                )
                return

            if servico_promocao is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return

            codigo_raw = str(corpo.get("codigo") or "").strip()
            ok, res = gerenciador_codigos.resgatar_codigo_promocao(
                codigo_raw=codigo_raw,
                operador=operador,
                servico_promocao=servico_promocao,
                cdp_bloqueio_fn=_verificar_bloqueio_cdp_por_nick,
                remover_cdp_fn=_remover_ou_reduzir_cdp,
                creditar_coins_fn=gerenciador_coins.adicionar_coins,
            )
            if not ok:
                self._enviar_json({"ok": False, "erro": res}, status=400)
                return

            if res.get("resultado"):
                self._atualizar_sessoes_se_operador_alterado([res["resultado"]])
                _registrar_resultados_no_historico([res["resultado"]], origem="CODIGO")
                operador = self._obter_operador_logado(atualizar_cargo_grupo=True) or operador

            self._registrar_log_wl({
                "autor_username": res["username"],
                "acao": f"RESGATOU_CODIGO ({res['codigo']}) -> {res.get('mensagem')}",
            })

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["resgate"] = res
            payload["mensagem"] = res.get("mensagem") or "Código resgatado com sucesso!"
            self._enviar_json(payload, status=200)
            return

        if caminho in ("/api/wl/promover", "/api/wl/rebaixar"):
            operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
            if not self._tem_permissao_wl(operador):
                self._enviar_json(
                    {"ok": False, "erro": "Acesso restrito a rank 254, 255 ou WL concedida."},
                    status=403,
                )
                return

            if servico_promocao is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return

            nicks_raw = corpo.get("nicks") or []
            if isinstance(nicks_raw, str):
                nicks = [
                    item.strip()
                    for item in nicks_raw.replace(",", "\n").splitlines()
                    if item.strip()
                ]
            else:
                nicks = [str(item).strip() for item in nicks_raw if str(item).strip()]

            rank_escolhido = str(corpo.get("rank") or "").strip()
            if not nicks or not rank_escolhido:
                self._enviar_json(
                    {"ok": False, "erro": "Informe os nicks e escolha o rank."},
                    status=400,
                )
                return

            acao = "promover" if caminho == "/api/wl/promover" else "rebaixar"
            try:
                resultados = servico_promocao.alterar_cargo_lote(
                    nicks=nicks,
                    cargo_informado=rank_escolhido,
                    acao=acao,
                )
            except Exception as exc:
                self._enviar_json(
                    {"ok": False, "erro": f"Falha na operação em lote: {exc}"},
                    status=502,
                )
                return

            self._atualizar_sessoes_se_operador_alterado(resultados)
            if acao == "promover":
                _registrar_resultados_no_historico(resultados, origem="WL_PROMOVER")
            _sincronizar_cdp_estado(salvar=True)

            sucessos = [r for r in resultados if r.get("sucesso")]
            falhas = [r for r in resultados if not r.get("sucesso")]

            acao_log = "PROMOVER_LOTE_WL" if acao == "promover" else "REBAIXAR_LOTE_WL"
            self._registrar_log_wl({
                "autor_username": operador.get("username") or "Operador",
                "acao": f"{acao_log} -> {rank_escolhido} ({', '.join(nicks)})",
            })

            payload = self._payload_painel(
                atualizar_cargo_grupo=False, operador_ja_resolvido=operador
            )
            payload["resultados"] = resultados
            resumo = (
                f"{'Promoção' if acao == 'promover' else 'Rebaixamento'} em lote: "
                f"{len(sucessos)} sucesso(s), {len(falhas)} falha(s)."
            )
            if falhas:
                detalhes = "; ".join(f"{f['username']}: {f['motivo']}" for f in falhas)
                resumo = f"{resumo} ({detalhes})"
            payload["mensagem"] = resumo
            self._enviar_json(payload, status=200)
            return

        if caminho.startswith("/api/promocao/") and not self._tem_permissao_wl(
            self._obter_operador_logado(atualizar_cargo_grupo=True)
        ):
            self._enviar_json(
                {"ok": False, "erro": "Acesso restrito a rank 254, 255 ou WL concedida."},
                status=403,
            )
            return

        if caminho == "/api/promocao/incluir":
            if servico_promocao is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return
            nickname = str(corpo.get("nickname") or "").strip()
            bloqueado, motivo_cdp = _verificar_bloqueio_cdp_por_nick(nickname)
            if bloqueado:
                self._enviar_json(
                    {
                        "ok": False,
                        "erro": motivo_cdp,
                        "mensagem": motivo_cdp,
                        "fila_promocao": list(servico_promocao.fila),
                    },
                    status=400,
                )
                return
            try:
                ok, mensagem = servico_promocao.incluir_militar(nickname)
            except Exception as exc:
                self._enviar_json(
                    {"ok": False, "erro": f"Falha ao incluir militar: {exc}"},
                    status=502,
                )
                return
            self._enviar_json(
                {
                    "ok": ok,
                    "mensagem": mensagem,
                    "fila_promocao": list(servico_promocao.fila),
                },
                status=200 if ok else 400,
            )
            return

        if caminho == "/api/promocao/remover":
            if servico_promocao is None:
                self._enviar_json(
                    {"ok": False, "erro": "ROBLOX_GROUP_ID não configurado."},
                    status=400,
                )
                return
            username = str(corpo.get("username") or "").strip()
            servico_promocao.remover_militar(username)
            self._enviar_json(
                {
                    "ok": True,
                    "fila_promocao": list(servico_promocao.fila),
                },
                status=200,
            )
            return

        if caminho == "/api/promocao/confirmar":
            if servico_promocao is None:
                self._enviar_json(
                    {
                        "ok": False,
                        "erro": "ROBLOX_API_KEY / ROBLOX_GROUP_ID não configurados.",
                    },
                    status=400,
                )
                return

            modalidade_treino = str(corpo.get("modalidade_treino") or "").strip()
            comprovante_data_url = str(corpo.get("comprovante_data_url") or "").strip()
            comprovante_nome = str(corpo.get("comprovante_nome") or "comprovante.png").strip()
            observacoes = str(corpo.get("observacoes") or "").strip()

            if not modalidade_treino:
                self._enviar_json(
                    {"ok": False, "erro": "A Modalidade do Treino é obrigatória."},
                    status=400,
                )
                return

            if not comprovante_data_url.startswith("data:image/"):
                self._enviar_json(
                    {"ok": False, "erro": "O Comprovante Visual (Print) é obrigatório."},
                    status=400,
                )
                return

            for item in list(servico_promocao.fila):
                nick_fila = item if isinstance(item, str) else str(item.get("username") or "")
                bloqueado, motivo_cdp = _verificar_bloqueio_cdp_por_nick(nick_fila)
                if bloqueado:
                    self._enviar_json(
                        {"ok": False, "erro": motivo_cdp},
                        status=400,
                    )
                    return
            try:
                operador_antes = self._obter_operador_logado(atualizar_cargo_grupo=True) or {}
                resultados = servico_promocao.promover_todos()
                self._atualizar_sessoes_se_operador_alterado(resultados)
                _registrar_resultados_no_historico(resultados, origem="DESPACHO")
                _sincronizar_cdp_estado(salvar=True)

                promovidos_sucesso = [
                    {
                        "user_id": r.get("user_id"),
                        "username": r.get("username"),
                        "cargo_anterior": r.get("cargo_anterior") or "",
                        "novo_cargo": r.get("novo_cargo") or "",
                        "novo_rank": r.get("novo_rank") or 0,
                    }
                    for r in resultados
                    if isinstance(r, dict) and r.get("sucesso")
                ]

                if promovidos_sucesso:
                    _salvar_ficha_promocao({
                        "id": f"FICHA-{int(time.time() * 1000)}",
                        "registrado_em": int(time.time()),
                        "instrutor_user_id": operador_antes.get("user_id"),
                        "instrutor_username": operador_antes.get("username") or "Operador",
                        "instrutor_patente": operador_antes.get("patente") or "",
                        "instrutor_avatar_url": operador_antes.get("avatar_url") or "",
                        "modalidade_treino": modalidade_treino,
                        "observacoes": observacoes,
                        "comprovante_nome": comprovante_nome,
                        "comprovante_data_url": comprovante_data_url,
                        "promovidos": promovidos_sucesso,
                    })

                operador = self._obter_operador_logado(atualizar_cargo_grupo=True)
                payload = self._payload_painel(
                    atualizar_cargo_grupo=False, operador_ja_resolvido=operador
                )
                payload["resultados"] = resultados
                self._enviar_json(payload, status=200)
            except Exception as exc:
                self._enviar_json(
                    {"ok": False, "erro": f"Falha ao promover: {exc}"},
                    status=502,
                )
            return

        self._enviar_json({"ok": False, "erro": "Rota não encontrada."}, status=404)


def iniciar_servidor(porta: int = 8000) -> None:
    barramento.carregar_disco()
    gerenciador_codigos.limpar_inativos(salvar_se_alterar=True)
    _sincronizar_cdp_estado(salvar=True)
    if cliente_roblox is not None:
        try:
            cliente_roblox.sincronizar_tudo()
            _sincronizar_cdp_estado(salvar=True)
        except Exception as exc:
            print(f"[ERRO NA SINCRONIZAÇÃO INICIAL]: {type(exc).__name__} -> {exc}")
            if hasattr(exc, "response") and exc.response is not None:
                print(f"[URL]: {exc.response.url}")
                print(f"[STATUS]: {exc.response.status_code}")
                print(f"[BODY]: {exc.response.text}")

    banco_historico.sincronizar_com_estado(barramento.obter_estado())

    servidor = ThreadingHTTPServer(("0.0.0.0", porta), HandlerSite)
    print(f"Site rodando em http://0.0.0.0:{porta}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()


if __name__ == "__main__":
    iniciar_servidor(porta=int(os.environ.get("PORT", 8000)))
```[cite: 7]
