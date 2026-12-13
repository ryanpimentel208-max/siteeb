import json
import threading
import time
from pathlib import Path
from typing import Any

from entregar_patente import ServicoEntregaPatente, _extrair_id_role

BASE_DIR = Path("/app/storage")
ARQUIVO_COINS = BASE_DIR / "dados" / "coins_sistema.json"
ARQUIVO_HISTORICO = BASE_DIR / "dados" / "historico_patentes.json"

COINS_DIARIOS_VALOR = 10
COINS_DIARIOS_INTERVALO_SEG = 86400
CUSTO_TIRAR_CDP = 500
CUSTO_SUBIR_PATENTE = 1000


class GerenciadorCoins:
    """Gerencia saldo de coins, resgate diário de 10 coins e compras da loja."""

    def __init__(self, arquivo: Path = ARQUIVO_COINS) -> None:
        self._arquivo = Path(arquivo)
        self._lock = threading.RLock()
        self._usuarios: dict[str, dict[str, Any]] = {}
        self.carregar()

    def carregar(self) -> None:
        with self._lock:
            if not self._arquivo.exists():
                self._usuarios = {}
                return
            try:
                dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
                self._usuarios = dados if isinstance(dados, dict) else {}
            except Exception:
                self._usuarios = {}

    def salvar(self) -> None:
        with self._lock:
            self._arquivo.parent.mkdir(parents=True, exist_ok=True)
            self._arquivo.write_text(
                json.dumps(self._usuarios, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    @staticmethod
    def _chave_usuario(user_id: int | str | None, username: str = "") -> str:
        uid_str = str(user_id or "").strip()
        if uid_str and uid_str != "0":
            return f"uid:{uid_str}"
        nick_limpo = str(username or "").strip().lower()
        return f"nick:{nick_limpo}" if nick_limpo else ""

    def _obter_ou_criar_locked(
        self, user_id: int | str | None, username: str = ""
    ) -> dict[str, Any] | None:
        chave = self._chave_usuario(user_id, username)
        if not chave:
            return None

        # Migra registro antigo por nick se agora tivermos uid
        nick_limpo = str(username or "").strip().lower()
        chave_nick = f"nick:{nick_limpo}" if nick_limpo else ""
        if chave.startswith("uid:") and chave_nick and chave_nick in self._usuarios and chave not in self._usuarios:
            self._usuarios[chave] = self._usuarios.pop(chave_nick)

        registro = self._usuarios.get(chave)
        if not isinstance(registro, dict):
            registro = {
                "user_id": int(user_id) if str(user_id or "").isdigit() else None,
                "username": str(username or ""),
                "saldo": 0,
                "ultimo_resgate_diario": 0,
            }
            self._usuarios[chave] = registro
        else:
            if str(user_id or "").isdigit():
                registro["user_id"] = int(user_id)
            if username:
                registro["username"] = str(username)
            registro["saldo"] = int(registro.get("saldo") or 0)
            registro["ultimo_resgate_diario"] = int(registro.get("ultimo_resgate_diario") or 0)

        return registro

    def obter_status_usuario(
        self, user_id: int | str | None, username: str = ""
    ) -> dict[str, Any]:
        with self._lock:
            agora = int(time.time())
            reg = self._obter_ou_criar_locked(user_id, username)
            if not reg:
                return {
                    "saldo": 0,
                    "pode_resgatar_diario": False,
                    "restante_diario_segundos": 0,
                    "valor_diario": COINS_DIARIOS_VALOR,
                    "custo_tirar_cdp": CUSTO_TIRAR_CDP,
                    "custo_subir_patente": CUSTO_SUBIR_PATENTE,
                }

            ultimo = int(reg.get("ultimo_resgate_diario") or 0)
            proximo_em = ultimo + COINS_DIARIOS_INTERVALO_SEG if ultimo > 0 else 0
            restante = max(0, proximo_em - agora) if ultimo > 0 else 0
            pode = ultimo <= 0 or agora >= proximo_em

            return {
                "saldo": int(reg.get("saldo") or 0),
                "pode_resgatar_diario": pode,
                "restante_diario_segundos": restante,
                "proximo_diario_em": proximo_em,
                "valor_diario": COINS_DIARIOS_VALOR,
                "custo_tirar_cdp": CUSTO_TIRAR_CDP,
                "custo_subir_patente": CUSTO_SUBIR_PATENTE,
            }

    def resgatar_diario(
        self, user_id: int | str | None, username: str = ""
    ) -> tuple[bool, dict[str, Any] | str]:
        with self._lock:
            agora = int(time.time())
            reg = self._obter_ou_criar_locked(user_id, username)
            if not reg:
                return False, "Operador não identificado."

            ultimo = int(reg.get("ultimo_resgate_diario") or 0)
            proximo_em = ultimo + COINS_DIARIOS_INTERVALO_SEG
            if ultimo > 0 and agora < proximo_em:
                restante = proximo_em - agora
                h = restante // 3600
                m = (restante % 3600) // 60
                s = restante % 60
                return (
                    False,
                    f"Você já resgatou os {COINS_DIARIOS_VALOR} coins diários. Próximo em {h:02d}h {m:02d}m {s:02d}s.",
                )

            reg["saldo"] = int(reg.get("saldo") or 0) + COINS_DIARIOS_VALOR
            reg["ultimo_resgate_diario"] = agora
            self.salvar()

            status = self.obter_status_usuario(user_id, username)
            status["mensagem"] = f"+{COINS_DIARIOS_VALOR} coins resgatados! Saldo atual: {status['saldo']}."
            return True, status

    def adicionar_coins(
        self, user_id: int | str | None, username: str, quantidade: int
    ) -> int:
        with self._lock:
            reg = self._obter_ou_criar_locked(user_id, username)
            if not reg:
                return 0
            reg["saldo"] = max(0, int(reg.get("saldo") or 0) + int(quantidade))
            self.salvar()
            return int(reg["saldo"])

    def descontar_coins(
        self, user_id: int | str | None, username: str, custo: int
    ) -> tuple[bool, int | str]:
        with self._lock:
            reg = self._obter_ou_criar_locked(user_id, username)
            if not reg:
                return False, "Operador não identificado."
            saldo_atual = int(reg.get("saldo") or 0)
            if saldo_atual < int(custo):
                return False, f"Coins insuficientes ({saldo_atual}/{int(custo)} coins)."
            reg["saldo"] = saldo_atual - int(custo)
            self.salvar()
            return True, int(reg["saldo"])

    def comprar_item(
        self,
        item_id: str,
        operador: dict[str, Any],
        servico_promocao: ServicoEntregaPatente,
        remover_cdp_fn: Any = None,
    ) -> tuple[bool, dict[str, Any] | str]:
        uid = operador.get("user_id")
        uid_int = int(uid) if str(uid or "").isdigit() else 0
        username = str(operador.get("username") or "").strip()

        if item_id == "tirar_cdp":
            ok_saldo, res_saldo = self.descontar_coins(uid_int, username, CUSTO_TIRAR_CDP)
            if not ok_saldo:
                return False, str(res_saldo)

            if not callable(remover_cdp_fn):
                self.adicionar_coins(uid_int, username, CUSTO_TIRAR_CDP)
                return False, "Serviço de CDP indisponível."

            ok_cdp, msg_cdp = remover_cdp_fn(uid_int, username, horas=None)
            if not ok_cdp:
                # Reembolsa caso não houvesse CDP ativo ou houvesse erro
                self.adicionar_coins(uid_int, username, CUSTO_TIRAR_CDP)
                return False, msg_cdp

            return True, {
                "item": "tirar_cdp",
                "saldo_coins": int(res_saldo),
                "mensagem": f"Compra concluída (-{CUSTO_TIRAR_CDP} coins): {msg_cdp}",
            }

        if item_id == "subir_patente":
            if not servico_promocao.api_key:
                return False, "ROBLOX_API_KEY ausente nas variáveis de ambiente."

            if not uid_int and username:
                info_user = servico_promocao.cliente.resolver_usuario_por_username(username)
                uid_int = int((info_user or {}).get("user_id") or 0)
                if info_user and info_user.get("username"):
                    username = str(info_user["username"])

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
            cargo_anterior = str(
                (role_atual_info or {}).get("nome") or operador.get("patente") or ""
            )

            proximo = servico_promocao._proximo_cargo(rank_atual, cargos)
            if not proximo:
                return False, "Você já está no rank mais alto do grupo."

            ok_saldo, res_saldo = self.descontar_coins(uid_int, username, CUSTO_SUBIR_PATENTE)
            if not ok_saldo:
                return False, str(res_saldo)

            try:
                servico_promocao._atribuir_cargo_cloud(uid_int, proximo)
            except Exception as exc:
                self.adicionar_coins(uid_int, username, CUSTO_SUBIR_PATENTE)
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

            resultado_promo = {
                "username": username,
                "user_id": uid_int,
                "sucesso": True,
                "cargo_anterior": cargo_anterior,
                "novo_cargo": novo_cargo,
                "novo_rank": novo_rank,
            }

            return True, {
                "item": "subir_patente",
                "username": username,
                "user_id": uid_int,
                "cargo_anterior": cargo_anterior,
                "novo_cargo": novo_cargo,
                "novo_rank": novo_rank,
                "saldo_coins": int(res_saldo),
                "resultado": resultado_promo,
                "mensagem": f"Promoção direta concluída (-{CUSTO_SUBIR_PATENTE} coins)! {username} agora é {novo_cargo}.",
            }

        return False, "Item da loja inválido."


class BancoHistoricoPatentes:
    """Banco JSON em ordem crescente (primeira patente embaixo, mais recente no topo)."""

    def __init__(self, arquivo: Path = ARQUIVO_HISTORICO) -> None:
        self._arquivo = Path(arquivo)
        self._lock = threading.RLock()
        self._registros: list[dict[str, Any]] = []
        self.carregar()

    def carregar(self) -> None:
        with self._lock:
            if not self._arquivo.exists():
                self._registros = []
                return
            try:
                dados = json.loads(self._arquivo.read_text(encoding="utf-8"))
                self._registros = dados if isinstance(dados, list) else []
            except Exception:
                self._registros = []

    def salvar(self) -> None:
        with self._lock:
            self._arquivo.parent.mkdir(parents=True, exist_ok=True)
            self._arquivo.write_text(
                json.dumps(self._registros, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

    def registrar_promocao(
        self,
        username: str,
        user_id: int | str | None = None,
        cargo_anterior: str = "",
        novo_cargo: str = "",
        novo_rank: int = 0,
        origem: str = "PROMOCAO",
        timestamp: int | None = None,
    ) -> dict[str, Any]:
        nome = str(username or "").strip()
        destino = str(novo_cargo or "").strip()
        with self._lock:
            seq = len(self._registros) + 1
            entrada = {
                "seq": seq,
                "user_id": int(user_id) if str(user_id or "").isdigit() else None,
                "username": nome,
                "cargo_anterior": str(cargo_anterior or "").strip(),
                "novo_cargo": destino,
                "novo_rank": int(novo_rank or 0),
                "origem": str(origem or "PROMOCAO"),
                "registrado_em": int(timestamp or time.time()),
            }
            self._registros.append(entrada)
            self.salvar()
            return entrada

    def sincronizar_com_estado(self, estado: dict[str, Any] | None) -> None:
        """Garante que membros com patente conhecida tenham ao menos sua patente base no histórico."""
        if not isinstance(estado, dict):
            return
        membros = estado.get("membros") if isinstance(estado.get("membros"), list) else []
        with self._lock:
            alterou = False
            nomes_existentes = {
                str(r.get("username") or "").strip().lower() for r in self._registros
            }
            for m in membros:
                if not isinstance(m, dict):
                    continue
                nick = str(m.get("username") or "").strip()
                patente = str(m.get("cargo_nome") or "").strip()
                if not nick or not patente:
                    continue
                if nick.lower() not in nomes_existentes:
                    self._registros.append({
                        "seq": len(self._registros) + 1,
                        "user_id": int(m["user_id"]) if str(m.get("user_id") or "").isdigit() else None,
                        "username": nick,
                        "cargo_anterior": "",
                        "novo_cargo": patente,
                        "novo_rank": int(m.get("rank") or 0),
                        "origem": "ESTADO_INICIAL",
                        "registrado_em": int(time.time()),
                    })
                    nomes_existentes.add(nick.lower())
                    alterou = True
            if alterou:
                self.salvar()

    def listar_ordem_crescente(self) -> list[dict[str, Any]]:
        """Retorna do mais antigo (1ª patente, último da lista visual) ao mais recente (topo)."""
        with self._lock:
            ordenada = sorted(
                self._registros,
                key=lambda item: (
                    int(item.get("registrado_em") or 0),
                    int(item.get("seq") or 0),
                ),
            )
            # Inverte para que a 1ª patente fique embaixo e a mais recente fique em cima
            return list(reversed(ordenada))


gerenciador_coins = GerenciadorCoins()
banco_historico = BancoHistoricoPatentes()