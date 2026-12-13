import time
from typing import Any
import requests

from barramento_roblox import barramento


class RobloxGrupoClient:
    """Consulta grupo, cargos, membros e audit log usando Roblox Open Cloud v2."""

    CLOUD_BASE = "https://apis.roblox.com/cloud/v2"
    USERS_API = "https://users.roblox.com/v1"

    def __init__(
        self,
        group_id: int | str,
        api_key: str | None = None,
        delay: float = 0.2,
    ) -> None:
        self.group_id = int(group_id)
        self.api_key = (api_key or "").strip() or None
        self.delay = delay

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "QG-Central-Backend/1.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
        if self.api_key:
            self.session.headers["x-api-key"] = self.api_key

    def _get_cloud(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.CLOUD_BASE}/{path.lstrip('/')}"
        while True:
            resp = self.session.get(url, params=params, timeout=20)
            if resp.status_code == 429:
                time.sleep(2.0)
                continue
            resp.raise_for_status()
            if self.delay > 0:
                time.sleep(self.delay)
            return resp.json()

    def resolver_usuario_por_username(self, username: str) -> dict[str, Any] | None:
        nome = (username or "").strip()
        if not nome:
            return None

        url = f"{self.USERS_API}/usernames/users"
        payload = {"usernames": [nome], "excludeBannedUsers": False}
        resp = requests.post(url, json=payload, headers={"Accept": "application/json"}, timeout=15)
        if resp.status_code == 429:
            time.sleep(2.0)
            resp = requests.post(url, json=payload, headers={"Accept": "application/json"}, timeout=15)
        resp.raise_for_status()

        dados = resp.json().get("data") or []
        if not dados:
            return None

        item = dados[0]
        return {
            "user_id": int(item["id"]),
            "username": item.get("name") or nome,
            "display_name": item.get("displayName") or nome,
        }

    def resolver_usuarios_por_ids(self, user_ids: list[int]) -> dict[int, dict[str, Any]]:
        resultado: dict[int, dict[str, Any]] = {}
        ids_validos = [int(uid) for uid in user_ids if str(uid).isdigit()]
        if not ids_validos:
            return resultado

        url = f"{self.USERS_API}/users"
        for i in range(0, len(ids_validos), 100):
            lote = ids_validos[i : i + 100]
            payload = {"userIds": lote, "excludeBannedUsers": False}
            resp = requests.post(url, json=payload, headers={"Accept": "application/json"}, timeout=15)
            if resp.status_code == 429:
                time.sleep(2.0)
                resp = requests.post(url, json=payload, headers={"Accept": "application/json"}, timeout=15)
            resp.raise_for_status()

            for item in resp.json().get("data") or []:
                uid = int(item["id"])
                resultado[uid] = {
                    "user_id": uid,
                    "username": item.get("name"),
                    "display_name": item.get("displayName"),
                }
        return resultado

    def buscar_informacoes_grupo(self) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        dados_grupo = self._get_cloud(f"groups/{self.group_id}")

        cargos_brutos: list[dict[str, Any]] = []
        page_token: str | None = None

        while True:
            params: dict[str, Any] = {"maxPageSize": 100}
            if page_token:
                params["pageToken"] = page_token

            dados_roles = self._get_cloud(f"groups/{self.group_id}/roles", params=params)
            itens_roles = (
                dados_roles.get("groupRoles")
                or dados_roles.get("roles")
                or []
            )
            cargos_brutos.extend(itens_roles)

            page_token = dados_roles.get("nextPageToken")
            if not page_token:
                break

        cargos: list[dict[str, Any]] = []
        vistos: set[str] = set()
        for r in cargos_brutos:
            role_path = str(r.get("path") or r.get("id") or "")
            role_id_str = role_path.split("/")[-1]
            role_id_val = int(role_id_str) if role_id_str.isdigit() else role_id_str
            nome_cargo = str(r.get("displayName") or r.get("name") or "").strip()
            rank_val = int(r.get("rank") or 0)
            chave = f"{role_id_val}:{rank_val}:{nome_cargo.lower()}"
            if chave in vistos:
                continue
            vistos.add(chave)

            cargos.append({
                "path": r.get("path") or f"groups/{self.group_id}/roles/{role_id_str}",
                "role_id": role_id_val,
                "nome": nome_cargo,
                "rank": rank_val,
                "member_count": r.get("memberCount"),
            })
        cargos.sort(key=lambda c: c["rank"])

        grupo = {
            "id": self.group_id,
            "path": dados_grupo.get("path"),
            "nome": dados_grupo.get("displayName") or dados_grupo.get("name"),
            "descricao": dados_grupo.get("description"),
            "contagem_membros": dados_grupo.get("memberCount"),
            "publico_entrada": dados_grupo.get("publicMembersAllowed"),
        }
        return grupo, cargos

    def buscar_membership_usuario(self, user_id: int) -> dict[str, Any] | None:
        page_token: str | None = None
        alvo_user = f"users/{int(user_id)}"

        while True:
            params: dict[str, Any] = {
                "maxPageSize": 20,
                "filter": f"user=='{alvo_user}'",
            }
            if page_token:
                params["pageToken"] = page_token

            pagina = self._get_cloud(f"groups/{self.group_id}/memberships", params=params)
            itens = pagina.get("groupMemberships") or []
            if itens:
                item = itens[0]
                membership_path = str(item.get("path") or item.get("id") or "")
                membership_id = membership_path.split("/")[-1] if membership_path else ""
                role_path = str(item.get("role") or "")
                role_id_str = role_path.split("/")[-1] if role_path else ""
                return {
                    "membership_id": membership_id,
                    "membership_path": item.get("path"),
                    "role_path": role_path,
                    "role_id": int(role_id_str) if role_id_str.isdigit() else role_id_str,
                }

            page_token = pagina.get("nextPageToken")
            if not page_token:
                break

        return None

    def buscar_todos_membros(self) -> list[dict[str, Any]]:
        membros_brutos: list[dict[str, Any]] = []
        page_token: str | None = None

        while True:
            params: dict[str, Any] = {"maxPageSize": 100}
            if page_token:
                params["pageToken"] = page_token

            pagina = self._get_cloud(f"groups/{self.group_id}/memberships", params=params)
            itens = pagina.get("groupMemberships") or []
            membros_brutos.extend(itens)

            page_token = pagina.get("nextPageToken")
            if not page_token:
                break

        user_ids: list[int] = []
        for item in membros_brutos:
            uid_str = str(item.get("user") or "").split("/")[-1]
            if uid_str.isdigit():
                user_ids.append(int(uid_str))

        perfis = self.resolver_usuarios_por_ids(user_ids)
        membros: list[dict[str, Any]] = []

        for item in membros_brutos:
            uid_str = str(item.get("user") or "").split("/")[-1]
            uid = int(uid_str) if uid_str.isdigit() else uid_str
            role_id_str = str(item.get("role") or "").split("/")[-1]
            perfil = perfis.get(uid, {}) if isinstance(uid, int) else {}

            membros.append({
                "user_id": uid,
                "username": perfil.get("username"),
                "display_name": perfil.get("display_name"),
                "cargo_id": int(role_id_str) if role_id_str.isdigit() else role_id_str,
                "cargo_nome": None,
                "rank": None,
            })

        return membros

    def buscar_registro_grupo(self, limite_paginas: int = 10) -> list[dict[str, Any]]:
        registros: list[dict[str, Any]] = []
        page_token: str | None = None
        paginas = 0

        while paginas < limite_paginas:
            params: dict[str, Any] = {"maxPageSize": 100}
            if page_token:
                params["pageToken"] = page_token

            try:
                pagina = self._get_cloud(f"groups/{self.group_id}/audit-logs", params=params)
            except requests.HTTPError as exc:
                if exc.response is not None and exc.response.status_code in (400, 401, 403, 404):
                    break
                raise

            for evento in pagina.get("groupAuditLogItems") or []:
                registros.append({
                    "acao": evento.get("action"),
                    "data": evento.get("createTime"),
                    "autor": evento.get("actor"),
                    "detalhes": evento.get("description"),
                })

            page_token = pagina.get("nextPageToken")
            paginas += 1
            if not page_token:
                break

        return registros

    def sincronizar_tudo(self) -> dict[str, Any]:
        grupo, cargos = self.buscar_informacoes_grupo()
        membros = self.buscar_todos_membros()
        registro = self.buscar_registro_grupo()

        mapa_cargos = {str(c["role_id"]): c for c in cargos}
        for m in membros:
            cargo = mapa_cargos.get(str(m.get("cargo_id")))
            if cargo:
                m["cargo_nome"] = cargo["nome"]
                m["rank"] = cargo["rank"]

        return barramento.publicar(
            grupo=grupo,
            cargos=cargos,
            membros=membros,
            registro_auditoria=registro,
        )