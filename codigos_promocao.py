import json
import secrets
import threading
import time
from pathlib import Path
from typing import Any

from entregar_patente import ServicoEntregaPatente, _extrair_id_role

BASE_DIR = Path(__file__).resolve().parent / "storage"
ARQUIVO_CODIGOS = BASE_DIR / "dados" / "codigos_promocao.json"

TIPOS_CODIGO_VALIDOS = ("promover", "tirar_cdp", "dar_coins")


class GerenciadorCodigosPromocao:
    """Gerencia criação, persistência, limpeza de expirados/esgotados e resgate de códigos."""

    def __init__(self, arquivo: Path = ARQUIVO_CODIGOS) -> None:
        self._arquivo = Path(arquivo)
        self._lock = threading.RLock()
        self._codigos: dict[str, dict[str, Any]] = {}
        self.carregar()
        self.limpar_inativos(salvar_se_alterar=True)

    def carregar(self) -> None:
        with self._lock:
            if not self._arquivo.exists():
                self._codigos = {}
                return
            try:
                dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
                self._codigos = dados if isinstance(dados, dict) else {}
            except Exception:
                self._codigos = {}

    def salvar(self) -> None:
        with self._lock:
            self._arquivo.parent.mkdir(parents=True, exist_ok=True)
            self._arquivo.write_text(
                json.dumps(self._codigos, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    @staticmethod
    def _normalizar_codigo(codigo: str) -> str:
        return "".join(ch for ch in str(codigo or "").strip().upper() if ch.isalnum())

    @staticmethod
    def _esta_expirado_ou_esgotado(item: dict[str, Any], agora: int) -> bool:
        usos = int(item.get("usos_realizados") or 0)
        limite = int(item.get("limite_resgate") or 1)
        expira_em = int(item.get("expira_em") or 0)
        expirado = expira_em > 0 and agora >= expira_em
        esgotado = usos >= limite
        return expirado or esgotado

    def limpar_inativos(self, agora: int | None = None, salvar_se_alterar: bool = True) -> bool:
        with self._lock:
            now = int(time.time()) if agora is None else int(agora)
            chaves_remover = [
                chave
                for chave, item in self._codigos.items()
                if not isinstance(item, dict) or self._esta_expirado_ou_esgotado(item, now)
            ]
            if not chaves_remover:
                return False
            for chave in chaves_remover:
                self._codigos.pop(chave, None)
            if salvar_se_alterar:
                self.salvar()
            return True

    def _enriquecer_item(self, item: dict[str, Any], agora: int | None = None) -> dict[str, Any]:
        now = int(time.time()) if agora is None else int(agora)
        copia = dict(item)
        usos = int(copia.get("usos_realizados") or 0)
        limite = int(copia.get("limite_resgate") or 1)
        expira_em = int(copia.get("expira_em") or 0)
        restante_seg = max(0, expira_em - now)
        expirado = expira_em > 0 and now >= expira_em
        esgotado = usos >= limite
        tipo = str(copia.get("tipo_codigo") or "promover").strip().lower()
        if tipo not in TIPOS_CODIGO_VALIDOS:
            tipo = "promover"

        copia["tipo_codigo"] = tipo
        copia["restante_segundos"] = restante_seg
        copia["usos_restantes"] = max(0, limite - usos)
        copia["expirado"] = expirado
        copia["esgotado"] = esgotado
        copia["ativo"] = not expirado and not esgotado
        return copia

    def listar_codigos(self) -> list[dict[str, Any]]:
        with self._lock:
            agora = int(time.time())
            self.limpar_inativos(agora=agora, salvar_se_alterar=True)
            lista = [
                self._enriquecer_item(item, agora)
                for item in self._codigos.values()
                if isinstance(item, dict)
            ]
            lista.sort(key=lambda c: int(c.get("criado_em") or 0), reverse=True)
            return lista

    def contar_disponiveis(self) -> int:
        return sum(1 for c in self.listar_codigos() if c.get("ativo"))

    def gerar_codigo(
        self,
        criado_por: str,
        limite_resgate: int,
        duracao_segundos: int,
        tipo_codigo: str = "promover",
        bloquear_cdp: bool = True,
        cdp_remover_tudo: bool = True,
        cdp_horas_remover: int = 0,
        quantidade_coins: int = 0,
    ) -> tuple[bool, dict[str, Any] | str]:
        if int(limite_resgate) < 1:
            return False, "O limite de resgate deve ser de pelo menos 1."
        if int(duracao_segundos) < 10:
            return False, "O tempo ativado deve ser de pelo menos 10 segundos."

        tipo = str(tipo_codigo or "promover").strip().lower()
        if tipo not in TIPOS_CODIGO_VALIDOS:
            return False, "Tipo de código inválido."

        horas_cdp = max(0, int(cdp_horas_remover or 0))
        tirar_tudo = bool(cdp_remover_tudo)
        if tipo == "tirar_cdp" and not tirar_tudo and horas_cdp < 1:
            return False, "Informe quantas horas de CDP remover ou escolha tirar tudo."

        coins_qtd = int(quantidade_coins or 0)
        if tipo == "dar_coins" and coins_qtd < 1:
            return False, "Informe uma quantidade de coins válida (>= 1)."

        with self._lock:
            agora = int(time.time())
            self.limpar_inativos(agora=agora, salvar_se_alterar=False)

            codigo_formatado = ""
            chave_norm = ""

            for _ in range(20):
                candidato = f"EB-{secrets.token_hex(3).upper()}"
                norm = self._normalizar_codigo(candidato)
                if norm and norm not in self._codigos:
                    codigo_formatado = candidato
                    chave_norm = norm
                    break

            if not chave_norm:
                return False, "Não foi possível gerar um código único."

            registro: dict[str, Any] = {
                "codigo": codigo_formatado,
                "criado_por": str(criado_por or "Operador"),
                "criado_em": agora,
                "duracao_segundos": int(duracao_segundos),
                "expira_em": agora + int(duracao_segundos),
                "limite_resgate": int(limite_resgate),
                "usos_realizados": 0,
                "tipo_codigo": tipo,
                "bloquear_cdp": bool(bloquear_cdp),
                "cdp_remover_tudo": tirar_tudo,
                "cdp_horas_remover": horas_cdp,
                "quantidade_coins": coins_qtd,
                "resgatados_por": [],
            }
            self._codigos[chave_norm] = registro
            self.salvar()
            return True, self._enriquecer_item(registro, agora)

    def _finalizar_uso_e_limpar(self, chave_norm: str, item: dict[str, Any], agora: int) -> None:
        item["usos_realizados"] = int(item.get("usos_realizados") or 0) + 1
        if self._esta_expirado_ou_esgotado(item, agora):
            self._codigos.pop(chave_norm, None)
        else:
            self._codigos[chave_norm] = item
        self.salvar()

    def resgatar_codigo_promocao(
        self,
        codigo_raw: str,
        operador: dict[str, Any],
        servico_promocao: ServicoEntregaPatente,
        cdp_bloqueio_fn: Any = None,
        remover_cdp_fn: Any = None,
        creditar_coins_fn: Any = None,
    ) -> tuple[bool, dict[str, Any] | str]:
        chave_norm = self._normalizar_codigo(codigo_raw)
        if not chave_norm:
            return False, "Informe um código válido."

        username = str(operador.get("username") or "").strip()
        user_id_raw = operador.get("user_id")
        if not username and not user_id_raw:
            return False, "Operador não identificado na sessão."

        with self._lock:
            agora = int(time.time())
            self.limpar_inativos(agora=agora, salvar_se_alterar=True)

            item = self._codigos.get(chave_norm)
            if not isinstance(item, dict):
                return False, "Código inexistente, expirado ou esgotado."

            enriquecido = self._enriquecer_item(item, agora)
            if enriquecido["expirado"]:
                self._codigos.pop(chave_norm, None)
                self.salvar()
                return False, "Este código já expirou."
            if enriquecido["esgotado"]:
                self._codigos.pop(chave_norm, None)
                self.salvar()
                return False, "Este código já atingiu o limite de resgates."

            tipo = enriquecido["tipo_codigo"]
            user_id = user_id_raw
            if not user_id and username:
                info_user = servico_promocao.cliente.resolver_usuario_por_username(username)
                user_id = (info_user or {}).get("user_id")
                if info_user and info_user.get("username"):
                    username = str(info_user["username"])

            uid_int = int(user_id) if str(user_id or "").isdigit() else 0

            if tipo == "dar_coins":
                qtd = int(item.get("quantidade_coins") or 0)
                if qtd < 1 or not callable(creditar_coins_fn):
                    return False, "Não foi possível creditar as coins deste código."
                novo_saldo = creditar_coins_fn(uid_int, username, qtd)

                resgatados = item.get("resgatados_por")
                if not isinstance(resgatados, list):
                    resgatados = []
                resgatados.append({
                    "user_id": uid_int,
                    "username": username,
                    "tipo_codigo": "dar_coins",
                    "quantidade_coins": qtd,
                    "resgatado_em": agora,
                })
                item["resgatados_por"] = resgatados
                self._finalizar_uso_e_limpar(chave_norm, item, agora)

                return True, {
                    "codigo": item["codigo"],
                    "tipo_codigo": "dar_coins",
                    "username": username,
                    "user_id": uid_int,
                    "quantidade_coins": qtd,
                    "saldo_coins": novo_saldo,
                    "mensagem": f"Código resgatado! Você recebeu +{qtd} coins (Saldo: {novo_saldo}).",
                }

            if tipo == "tirar_cdp":
                if not callable(remover_cdp_fn):
                    return False, "Serviço de CDP indisponível."
                tirar_tudo = bool(item.get("cdp_remover_tudo", True))
                horas_remover = int(item.get("cdp_horas_remover") or 0)
                ok_cdp, msg_cdp = remover_cdp_fn(
                    uid_int,
                    username,
                    horas=None if tirar_tudo else horas_remover,
                )
                if not ok_cdp:
                    return False, msg_cdp

                resgatados = item.get("resgatados_por")
                if not isinstance(resgatados, list):
                    resgatados = []
                resgatados.append({
                    "user_id": uid_int,
                    "username": username,
                    "tipo_codigo": "tirar_cdp",
                    "cdp_remover_tudo": tirar_tudo,
                    "cdp_horas_remover": horas_remover,
                    "resgatado_em": agora,
                })
                item["resgatados_por"] = resgatados
                self._finalizar_uso_e_limpar(chave_norm, item, agora)

                return True, {
                    "codigo": item["codigo"],
                    "tipo_codigo": "tirar_cdp",
                    "username": username,
                    "user_id": uid_int,
                    "mensagem": msg_cdp or f"CDP atualizado para {username} via código {item['codigo']}.",
                }

            if bool(item.get("bloquear_cdp", True)) and callable(cdp_bloqueio_fn):
                bloqueado, motivo_cdp = cdp_bloqueio_fn(username)
                if bloqueado:
                    return False, motivo_cdp

            if not servico_promocao.api_key:
                return False, "ROBLOX_API_KEY ausente nas variáveis de ambiente."

            if not uid_int:
                return False, "Usuário não encontrado no Roblox."

            membership = servico_promocao.cliente.buscar_membership_usuario(uid_int)
            if not membership or not membership.get("membership_id"):
                return False, "Você não é membro do grupo na Cloud API."

            cargos = servico_promocao._listar_cargos()
            mapa_cargos_por_id = {
                _extrair_id_role(c.get("role_id")): c for c in cargos
            }
            role_atual_id = _extrair_id_role(membership.get("role_id"))
            role_atual_info = mapa_cargos_por_id.get(role_atual_id)
            rank_atual = int(
                (role_atual_info or {}).get("rank")
                if role_atual_info is not None
                else (operador.get("rank") or 0)
            )
            cargo_anterior = str((role_atual_info or {}).get("nome") or operador.get("patente") or "")

            proximo = servico_promocao._proximo_cargo(rank_atual, cargos)
            if not proximo:
                return False, "Você já está no rank mais alto do grupo."

            try:
                servico_promocao._atribuir_cargo_cloud(uid_int, proximo)
            except Exception as exc:
                return False, f"Falha ao promover na Cloud API: {exc}"

            novo_cargo = str(proximo["nome"])
            novo_rank = int(proximo["rank"])
            novo_role_id = _extrair_id_role(proximo.get("role_id"))

            servico_promocao._sincronizar_cache_membros({
                uid_int: {
                    "username": username,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                    "novo_role_id": novo_role_id,
                }
            })

            resgatados = item.get("resgatados_por")
            if not isinstance(resgatados, list):
                resgatados = []
            resgatados.append({
                "user_id": uid_int,
                "username": username,
                "tipo_codigo": "promover",
                "novo_cargo": novo_cargo,
                "novo_rank": novo_rank,
                "resgatado_em": agora,
            })
            item["resgatados_por"] = resgatados
            self._finalizar_uso_e_limpar(chave_norm, item, agora)

            return True, {
                "codigo": item["codigo"],
                "tipo_codigo": "promover",
                "username": username,
                "user_id": uid_int,
                "cargo_anterior": cargo_anterior,
                "novo_cargo": novo_cargo,
                "novo_rank": novo_rank,
                "mensagem": f"Código resgatado! {username} promovido para {novo_cargo}.",
                "resultado": {
                    "username": username,
                    "user_id": uid_int,
                    "sucesso": True,
                    "cargo_anterior": cargo_anterior,
                    "novo_cargo": novo_cargo,
                    "novo_rank": novo_rank,
                },
            }


gerenciador_codigos = GerenciadorCodigosPromocao()
