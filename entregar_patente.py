import os
import time
import unicodedata
from pathlib import Path
from typing import Any
import requests

from barramento_roblox import barramento
from roblox_api import RobloxGrupoClient

from dotenv import load_dotenv
load_dotenv()
BASE_DIR = Path("/app/storage")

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


def _extrair_id_role(valor: Any) -> str:
    texto = str(valor or "").strip()
    if not texto:
        return ""
    if "/" in texto:
        return texto.rsplit("/", 1)[-1].strip()
    return texto


class ServicoEntregaPatente:
    """Gerencia a fila de militares (até 15) e alterações de cargo via Roblox Open Cloud v2."""

    CLOUD_BASE = "https://apis.roblox.com/cloud/v2"
    LIMITE_MILITARES = 15

    def __init__(self, group_id: int | str, api_key: str | None = None) -> None:
        self.group_id = int(group_id)
        self.api_key = (api_key or "").strip()
        self.fila: list[dict[str, Any]] = []
        self.cliente = RobloxGrupoClient(group_id=self.group_id, api_key=self.api_key)

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "QG-Central-Backend/1.0",
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        if self.api_key:
            self.session.headers["x-api-key"] = self.api_key

    def incluir_militar(self, nickname: str) -> tuple[bool, str]:
        nome_limpo = (nickname or "").strip()
        if not nome_limpo:
            return False, "Digite um nickname."

        if len(self.fila) >= self.LIMITE_MILITARES:
            return False, f"Limite de {self.LIMITE_MILITARES} militares atingido."

        if any((m.get("username") or "").lower() == nome_limpo.lower() for m in self.fila):
            return False, "Militar já está na lista."

        membro_cache = barramento.obter_membro_por_nome(nome_limpo)
        usuario = (
            self.cliente.resolver_usuario_por_username(nome_limpo)
            if not membro_cache
            else None
        )

        user_id = (membro_cache or {}).get("user_id") or (usuario or {}).get("user_id")
        username_oficial = (
            (membro_cache or {}).get("username")
            or (usuario or {}).get("username")
            or nome_limpo
        )

        self.fila.append({
            "user_id": user_id,
            "username": username_oficial,
            "cargo_atual_id": (membro_cache or {}).get("cargo_id"),
            "cargo_atual_nome": (membro_cache or {}).get("cargo_nome"),
            "rank_atual": int((membro_cache or {}).get("rank") or 0),
        })
        return True, f"{username_oficial} incluído ({len(self.fila)}/{self.LIMITE_MILITARES})."

    def remover_militar(self, username: str) -> None:
        alvo = (username or "").strip().lower()
        self.fila = [m for m in self.fila if (m.get("username") or "").lower() != alvo]

    def limpar_fila(self) -> None:
        self.fila.clear()

    def _listar_cargos(self) -> list[dict[str, Any]]:
        _, cargos = self.cliente.buscar_informacoes_grupo()
        lista = list(cargos or [])
        lista.sort(key=lambda c: int(c.get("rank") or 0))
        return lista

    def _proximo_cargo(
        self, rank_atual: int, cargos: list[dict[str, Any]]
    ) -> dict[str, Any] | None:
        superiores = [
            c for c in cargos if int(c.get("rank") or 0) > int(rank_atual or 0)
        ]
        if not superiores:
            return None
        superiores.sort(key=lambda c: int(c.get("rank") or 0))
        return superiores[0]

    def _resolver_cargo_alvo(
        self,
        cargo_informado: str,
        cargos: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        alvo = (cargo_informado or "").strip()
        if not alvo:
            return None

        alvo_lower = alvo.lower()

        for c in cargos:
            role_id = _extrair_id_role(c.get("role_id"))
            path = str(c.get("path") or "").strip()
            nome = str(c.get("nome") or "").strip()
            rank_num = str(c.get("rank") or "").strip()

            if alvo == role_id or alvo == path or alvo_lower == nome.lower():
                return c
            if path and path.lower().endswith(f"/roles/{alvo_lower}"):
                return c
            if alvo.isdigit() and rank_num == alvo:
                return c

        return None

    def _atribuir_cargo_cloud(self, user_id: int, cargo: dict[str, Any]) -> None:
        membership = self.cliente.buscar_membership_usuario(int(user_id))
        if not membership or not membership.get("membership_id"):
            raise RuntimeError("Não é membro do grupo na Cloud API.")

        membership_id = membership["membership_id"]
        role_path = str(cargo.get("path") or "").strip()
        if not role_path:
            role_id = _extrair_id_role(cargo.get("role_id"))
            role_path = f"groups/{self.group_id}/roles/{role_id}"

        url_assign = (
            f"{self.CLOUD_BASE}/groups/{self.group_id}/memberships/{membership_id}:assignRole"
        )
        resp = self.session.post(url_assign, json={"role": role_path}, timeout=20)
        resp.raise_for_status()

    def _atualizar_cdp_em_estado(
        self,
        estado: dict[str, Any],
        atualizacoes_por_user_id: dict[int, dict[str, Any]],
    ) -> None:
        agora = int(time.time())
        cdp_lista = estado.get("cdp")
        if not isinstance(cdp_lista, list):
            cdp_lista = []

        por_chave: dict[str, dict[str, Any]] = {}
        for item in cdp_lista:
            if not isinstance(item, dict):
                continue
            uid_str = str(item.get("user_id") or "").strip()
            nick_str = str(item.get("username") or "").strip().lower()
            chave = f"id:{uid_str}" if uid_str and uid_str != "0" else f"nick:{nick_str}"
            if chave != "nick:":
                por_chave[chave] = dict(item)

        for uid, info in atualizacoes_por_user_id.items():
            nick = str(info.get("username") or "").strip()
            patente_bruta = str(info.get("novo_cargo") or "").strip()
            chave = f"id:{uid}" if uid > 0 else f"nick:{nick.lower()}"
            cap = _obter_capitacao_patente(patente_bruta)

            if not cap:
                por_chave.pop(chave, None)
                continue

            patente_oficial, horas = cap
            duracao_seg = horas * 3600
            por_chave[chave] = {
                "user_id": int(uid),
                "username": nick,
                "patente": patente_oficial,
                "horas_exigidas": horas,
                "inicio_em": agora,
                "fim_em": agora + duracao_seg,
            }

        enriquecida: list[dict[str, Any]] = []
        for _, reg in por_chave.items():
            fim_em = int(reg.get("fim_em") or agora)
            restante = max(0, fim_em - agora)
            reg["restante_segundos"] = restante
            reg["em_cdp"] = restante > 0
            reg["restante_formatado"] = _formatar_tempo_restante(restante)
            enriquecida.append(reg)

        estado["cdp"] = enriquecida

    def _sincronizar_cache_membros(
        self, atualizacoes_por_user_id: dict[int, dict[str, Any]]
    ) -> None:
        if not atualizacoes_por_user_id:
            return
        estado_atual = barramento.obter_estado()
        membros_atualizados = [dict(m) for m in (estado_atual.get("membros") or []) if isinstance(m, dict)]

        uids_encontrados: set[int] = set()
        for m in membros_atualizados:
            try:
                uid = int(m.get("user_id") or 0)
            except (TypeError, ValueError):
                uid = 0
            if uid in atualizacoes_por_user_id:
                info = atualizacoes_por_user_id[uid]
                m["cargo_nome"] = info["novo_cargo"]
                m["cargo_id"] = info["novo_role_id"]
                m["rank"] = info["novo_rank"]
                uids_encontrados.add(uid)

        for uid, info in atualizacoes_por_user_id.items():
            if uid not in uids_encontrados and info.get("username"):
                membros_atualizados.append({
                    "user_id": uid,
                    "username": info["username"],
                    "cargo_nome": info["novo_cargo"],
                    "cargo_id": info["novo_role_id"],
                    "rank": info["novo_rank"],
                })

        barramento.publicar(
            grupo=estado_atual.get("grupo") or {},
            cargos=estado_atual.get("cargos") or [],
            membros=membros_atualizados,
            registro_auditoria=estado_atual.get("registro_auditoria") or [],
        )

        estado_pos = barramento.obter_estado()
        if isinstance(estado_pos, dict):
            self._atualizar_cdp_em_estado(estado_pos, atualizacoes_por_user_id)
            salvar_fn = getattr(barramento, "salvar_disco", None)
            if callable(salvar_fn):
                try:
                    salvar_fn()
                except Exception:
                    pass

    def alterar_cargo_lote(
        self,
        nicks: list[str],
        cargo_informado: str,
        acao: str = "promover",
    ) -> list[dict[str, Any]]:
        if not self.api_key:
            raise ValueError("ROBLOX_API_KEY ausente nas variáveis de ambiente.")

        cargos = self._listar_cargos()
        cargo_alvo = self._resolver_cargo_alvo(cargo_informado, cargos)
        if not cargo_alvo:
            raise ValueError(f"Cargo '{cargo_informado}' não encontrado no grupo.")

        resultados: list[dict[str, Any]] = []
        cache_updates: dict[int, dict[str, Any]] = {}

        for nick_bruto in nicks:
            nick = (nick_bruto or "").strip()
            if not nick:
                continue

            membro_cache = barramento.obter_membro_por_nome(nick)
            user_info = (
                self.cliente.resolver_usuario_por_username(nick)
                if not membro_cache
                else None
            )
            user_id = (membro_cache or {}).get("user_id") or (user_info or {}).get("user_id")
            username_oficial = (
                (user_info or {}).get("username")
                or (membro_cache or {}).get("username")
                or nick
            )

            if not user_id:
                resultados.append({
                    "username": username_oficial,
                    "sucesso": False,
                    "motivo": "Usuário não encontrado no Roblox.",
                })
                continue

            try:
                self._atribuir_cargo_cloud(int(user_id), cargo_alvo)
                novo_cargo = str(cargo_alvo.get("nome") or "")
                novo_rank = int(cargo_alvo.get("rank") or 0)
                novo_role_id = _extrair_id_role(cargo_alvo.get("role_id"))

                cache_updates[int(user_id)] = {
                    "username": username_oficial,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                    "novo_role_id": novo_role_id,
                }
                resultados.append({
                    "username": username_oficial,
                    "user_id": int(user_id),
                    "sucesso": True,
                    "acao": acao,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                })
            except Exception as exc:
                resultados.append({
                    "username": username_oficial,
                    "user_id": int(user_id),
                    "sucesso": False,
                    "motivo": str(exc),
                })

        self._sincronizar_cache_membros(cache_updates)
        return resultados

    def promover_todos(self) -> list[dict[str, Any]]:
        if not self.fila:
            return []

        if not self.api_key:
            raise ValueError("ROBLOX_API_KEY ausente nas variáveis de ambiente.")

        cargos = self._listar_cargos()
        mapa_cargos_por_id: dict[str, dict[str, Any]] = {}
        for c in cargos:
            rid = _extrair_id_role(c.get("role_id"))
            if rid:
                mapa_cargos_por_id[rid] = c

        resultados: list[dict[str, Any]] = []
        cache_updates: dict[int, dict[str, Any]] = {}

        for militar in list(self.fila):
            username = militar.get("username") or ""
            user_id = militar.get("user_id")

            if not user_id:
                user_info = self.cliente.resolver_usuario_por_username(username)
                user_id = (user_info or {}).get("user_id")
                if user_info and user_info.get("username"):
                    username = user_info["username"]

            if not user_id:
                resultados.append({
                    "username": username,
                    "sucesso": False,
                    "motivo": "Usuário não encontrado no Roblox.",
                })
                continue

            membership = self.cliente.buscar_membership_usuario(int(user_id))
            if not membership or not membership.get("membership_id"):
                resultados.append({
                    "username": username,
                    "sucesso": False,
                    "motivo": "Não é membro do grupo na Cloud API.",
                })
                continue

            role_atual_id = _extrair_id_role(membership.get("role_id"))
            role_atual_info = mapa_cargos_por_id.get(role_atual_id)
            rank_atual = int(
                (role_atual_info or {}).get("rank")
                if role_atual_info is not None
                else (militar.get("rank_atual") or 0)
            )

            proximo = self._proximo_cargo(rank_atual, cargos)
            if not proximo:
                resultados.append({
                    "username": username,
                    "sucesso": False,
                    "motivo": "Já está no rank mais alto.",
                })
                continue

            try:
                self._atribuir_cargo_cloud(int(user_id), proximo)
                novo_cargo = str(proximo["nome"])
                novo_rank = int(proximo["rank"])
                novo_role_id = _extrair_id_role(proximo.get("role_id"))

                cache_updates[int(user_id)] = {
                    "username": username,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                    "novo_role_id": novo_role_id,
                }
                resultados.append({
                    "username": username,
                    "user_id": int(user_id),
                    "sucesso": True,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                })
            except Exception as exc:
                resultados.append({
                    "username": username,
                    "user_id": int(user_id),
                    "sucesso": False,
                    "motivo": str(exc),
                })

        self._sincronizar_cache_membros(cache_updates)
        self.limpar_fila()
        return resultados


if __name__ == "__main__":
    api_key = os.getenv("ROBLOX_API_KEY")
    group_id = os.getenv("ROBLOX_GROUP_ID", "")

    if group_id:
        servico = ServicoEntregaPatente(group_id=group_id, api_key=api_key)