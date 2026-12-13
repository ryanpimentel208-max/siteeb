import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from dotenv import load_dotenv
load_dotenv()
BASE_DIR = Path("/app/storage")
ARQUIVO_ESTADO = BASE_DIR / "dados" / "estado_grupo.json"


class BarramentoGrupo:
    """Canal central para compartilhar os dados do Roblox entre arquivos e módulos."""

    def __init__(self, caminho_arquivo: Path = ARQUIVO_ESTADO) -> None:
        self._caminho = Path(caminho_arquivo)
        self._lock = threading.RLock()
        self._ouvintes: list[Callable[[dict[str, Any]], None]] = []
        self._estado: dict[str, Any] = {
            "atualizado_em": None,
            "grupo": {},
            "cargos": [],
            "membros": [],
            "registro_auditoria": [],
            "cdp": [],
        }

    def inscrever(self, callback: Callable[[dict[str, Any]], None]) -> None:
        """Registra uma função para ser chamada sempre que novos dados chegarem."""
        with self._lock:
            self._ouvintes.append(callback)

    def publicar(
        self,
        grupo: dict[str, Any],
        cargos: list[dict[str, Any]],
        membros: list[dict[str, Any]],
        registro_auditoria: list[dict[str, Any]],
        cdp: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Atualiza o estado em memória, grava o JSON no disco e avisa os ouvintes."""
        with self._lock:
            cdp_preservado = (
                list(cdp)
                if isinstance(cdp, list)
                else list(self._estado.get("cdp") or [])
            )
            self._estado = {
                "atualizado_em": datetime.now(timezone.utc).isoformat(),
                "grupo": grupo,
                "cargos": cargos,
                "membros": membros,
                "registro_auditoria": registro_auditoria,
                "cdp": cdp_preservado,
            }
            self._salvar_disco()
            callbacks = list(self._ouvintes)
            snapshot = self.obter_estado()

        for cb in callbacks:
            cb(snapshot)

        return snapshot

    def obter_estado(self) -> dict[str, Any]:
        """Retorna uma cópia segura do estado completo."""
        with self._lock:
            if not isinstance(self._estado.get("cdp"), list):
                self._estado["cdp"] = []
            return json.loads(json.dumps(self._estado))

    def obter_membro_por_nome(self, nickname: str) -> dict[str, Any] | None:
        """Busca um membro pelo username ou displayName (sem diferenciar maiúsculas)."""
        alvo = nickname.strip().lower()
        if not alvo:
            return None
        with self._lock:
            for membro in self._estado["membros"]:
                user = (membro.get("username") or "").lower()
                display = (membro.get("display_name") or "").lower()
                if alvo in (user, display):
                    return dict(membro)
        return None

    def _salvar_disco(self) -> None:
        self._caminho.parent.mkdir(parents=True, exist_ok=True)
        with self._caminho.open("w", encoding="utf-8") as f:
            json.dump(self._estado, f, ensure_ascii=False, indent=2)

    def salvar_disco(self) -> None:
        """Salva o estado atual em disco de forma thread-safe."""
        with self._lock:
            self._salvar_disco()

    def carregar_disco(self) -> dict[str, Any]:
        """Carrega o último snapshot salvo em disco, se existir."""
        with self._lock:
            if self._caminho.exists():
                with self._caminho.open("r", encoding="utf-8") as f:
                    carregado = json.load(f)
                if isinstance(carregado, dict):
                    if not isinstance(carregado.get("cdp"), list):
                        carregado["cdp"] = []
                    self._estado = carregado
            return self.obter_estado()


barramento = BarramentoGrupo()