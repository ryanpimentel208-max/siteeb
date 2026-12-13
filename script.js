document.addEventListener("DOMContentLoaded", () => {
  const botoesNav = Array.from(document.querySelectorAll(".hud-navegacao button[data-rota]"));
  const secoes = Array.from(document.querySelectorAll("#conteudo-principal > section[data-pagina]"));
  const atalhos = Array.from(document.querySelectorAll("[data-atalho]"));

  const avatarLateral = document.querySelector(".operador-avatar");
  const avatarInicio = document.querySelector(".telemetria-avatar");
  const lblUsuario = document.getElementById("lbl-usuario");
  const lblPatente = document.getElementById("lbl-patente");
  const inicioLblUsuario = document.getElementById("inicio-lbl-usuario");
  const inicioLblPatente = document.getElementById("inicio-lbl-patente");
  const inicioTempoRestante = document.getElementById("inicio-tempo-restante");
  const btnSair = document.getElementById("btn-sair");

  const itemNavWl = document.getElementById("item-nav-wl");
  const secaoWl = document.getElementById("pagina-wl");
  const wlPromoverNicks = document.getElementById("wl-promover-nicks");
  const wlPromoverRank = document.getElementById("wl-promover-rank");
  const btnWlPromover = document.getElementById("btn-wl-promover");
  const wlRebaixarNicks = document.getElementById("wl-rebaixar-nicks");
  const wlRebaixarRank = document.getElementById("wl-rebaixar-rank");
  const btnWlRebaixar = document.getElementById("btn-wl-rebaixar");
  const wlStatus = document.getElementById("wl-status");

  const itemNavGeradorCodigo = document.getElementById("item-nav-gerador-codigo");
  const secaoGerarCodigo = document.getElementById("pagina-gerar-codigo");
  const formResgatarCodigo = document.getElementById("form-resgatar-codigo");
  const inputCodigo = document.getElementById("input-codigo");
  const btnResgatarCodigo = document.getElementById("btn-resgatar-codigo");
  const statusResgateCodigo = document.getElementById("status-resgate-codigo");

  const formGerarCodigo = document.getElementById("form-gerar-codigo");
  const selectTipoCodigo = document.getElementById("select-tipo-codigo");
  const inputLimiteResgate = document.getElementById("input-limite-resgate");
  const inputTempoAtivado = document.getElementById("input-tempo-ativado");
  const selectUnidadeTempo = document.getElementById("select-unidade-tempo");
  const opcoesCodigoPromover = document.getElementById("opcoes-codigo-promover");
  const selectBloquearCdp = document.getElementById("select-bloquear-cdp");
  const opcoesCodigoCdp = document.getElementById("opcoes-codigo-cdp");
  const selectModoCdpCodigo = document.getElementById("select-modo-cdp-codigo");
  const campoHorasCdpCodigo = document.getElementById("campo-horas-cdp-codigo");
  const inputHorasCdpCodigo = document.getElementById("input-horas-cdp-codigo");
  const opcoesCodigoCoins = document.getElementById("opcoes-codigo-coins");
  const inputCoinsCodigo = document.getElementById("input-coins-codigo");
  const btnGerarCodigoPromocao = document.getElementById("btn-gerar-codigo-promocao");
  const caixaCodigoGerado = document.getElementById("resultado-codigo-gerado");
  const textoCodigoGerado = document.getElementById("texto-codigo-gerado");
  const btnCopiarCodigoGerado = document.getElementById("btn-copiar-codigo-gerado");
  const statusGerarCodigo = document.getElementById("status-gerar-codigo");
  const listaCodigosGerados = document.getElementById("lista-codigos-gerados");

  const saldoCoinsAtual = document.getElementById("saldo-coins-atual");
  const timerDiarioCoins = document.getElementById("timer-diario-coins");
  const btnResgatarDiario = document.getElementById("btn-resgatar-diario");
  const btnComprarTirarCdp = document.getElementById("btn-comprar-tirar-cdp");
  const btnComprarSubirPatente = document.getElementById("btn-comprar-subir-patente");
  const statusLojaCoins = document.getElementById("status-loja-coins");

  const listaHistoricoPatentes = document.getElementById("lista-historico-patentes");
  const inputBuscaHistorico = document.getElementById("input-busca-historico");

  const inputBusca = document.getElementById("input-busca");
  const btnSom = document.getElementById("btn-som");
  const btnAtualizar = document.getElementById("btn-atualizar");
  const btnTemaEscuro = document.getElementById("btn-tema-escuro");
  const btnTemaClaro = document.getElementById("btn-tema-claro");
  const btnTemaSistema = document.getElementById("btn-tema-sistema");

  const listaCdp = document.getElementById("lista-cdp");
  const inputBuscaCdp = document.getElementById("input-busca-cdp");

  const inputNickname = document.getElementById("input-nickname-militar");
  const btnAdicionarMilitar = document.getElementById("btn-adicionar-militar");
  const listaMilitares = document.getElementById("lista-militares-selecionados");
  const contadorMilitares = document.getElementById("contador-militares");
  const formEntregarPatente = document.getElementById("form-entregar-patente");
  const btnPromover = document.getElementById("btn-promover");

  const metricaPromocoes = document.getElementById("metrica-promocoes");
  const metricaCdp = document.getElementById("metrica-cdp");
  const metricaCodigos = document.getElementById("metrica-codigos");
  const listaAtividades = document.getElementById("lista-atividades-recentes");

  const hudLateral = document.getElementById("hud-lateral");
  const btnAbrirHud = document.getElementById("btn-abrir-hud");
  const btnFecharHud = document.getElementById("btn-fechar-hud");

  const mediaSistemaEscuro = window.matchMedia("(prefers-color-scheme: dark)");
  let modoTema = localStorage.getItem("qg_tema") || "sistema";
  let somMutado = true;
  let filaLocal = [];
  let ranksGrupoCache = [];
  let cdpCache = [];
  let codigosCache = [];
  let codigosDisponiveisCache = 0;
  let historicoCache = [];
  let coinsCache = {
    saldo: 0,
    pode_resgatar_diario: true,
    restante_diario_segundos: 0,
    proximo_diario_em: 0,
    custo_tirar_cdp: 500,
    custo_subir_patente: 1000,
  };
  let operadorAtual = null;
  let groupIdAtual = null;
  let redirecionandoParaLogin = false;

  const avisoStatus = document.createElement("span");
  avisoStatus.style.fontSize = "0.8rem";
  avisoStatus.style.color = "#34d399";
  avisoStatus.style.minHeight = "1.1em";
  if (listaMilitares && listaMilitares.parentNode) {
    listaMilitares.parentNode.insertBefore(avisoStatus, listaMilitares.nextSibling);
  }

  function irParaLogin() {
    if (redirecionandoParaLogin) return;
    redirecionandoParaLogin = true;
    localStorage.removeItem("qg_operador_roblox");
    if (!window.location.pathname.endsWith("/login.html")) {
      window.location.replace("login.html");
    }
  }

  function setStatus(msg, erro = false) {
    avisoStatus.textContent = msg || "";
    avisoStatus.style.color = erro ? "#fca5a5" : "#34d399";
  }

  function setWlStatus(msg, erro = false) {
    if (!wlStatus) return;
    wlStatus.textContent = msg || "";
    wlStatus.classList.toggle("erro", Boolean(erro && msg));
  }

  function setLojaStatus(msg, erro = false) {
    if (!statusLojaCoins) return;
    statusLojaCoins.textContent = msg || "";
    statusLojaCoins.classList.toggle("erro", Boolean(erro && msg));
  }

  function definirMenuMobileAberto(aberto) {
    if (!hudLateral) return;
    hudLateral.classList.toggle("aberto-mobile", Boolean(aberto));
    document.body.classList.toggle("menu-mobile-aberto", Boolean(aberto));
  }

  if (btnAbrirHud) {
    btnAbrirHud.addEventListener("click", () => definirMenuMobileAberto(true));
  }
  if (btnFecharHud) {
    btnFecharHud.addEventListener("click", () => definirMenuMobileAberto(false));
  }

  function possuiAcessoWl(operador) {
    if (!operador) return false;
    const patente = String(operador.patente || "").toUpperCase();
    return (
      patente.includes("[SUB-CR]") ||
      patente.includes("[CR]") ||
      patente.includes("SUB-CRIADOR") ||
      patente.includes("SUB CRIADOR") ||
      patente.includes("CRIADOR")
    );
  }

  function abrirTela(rota) {
    if ((rota === "wl" || rota === "gerar-codigo") && !possuiAcessoWl(operadorAtual)) {
      rota = "inicio";
    }

    const existeSecao = secoes.some((sec) => sec.dataset.pagina === rota);
    const destino = existeSecao ? rota : "inicio";

    secoes.forEach((sec) => {
      const ativa = sec.dataset.pagina === destino;
      sec.hidden = !ativa;
      sec.classList.toggle("ativa", ativa);
      sec.style.display = ativa ? "flex" : "none";

      if (ativa) {
        sec.classList.remove("animando-entrada");
        void sec.offsetWidth;
        sec.classList.add("animando-entrada");
      }
    });

    botoesNav.forEach((btn) => {
      btn.classList.toggle("ativo", btn.dataset.rota === destino);
    });

    definirMenuMobileAberto(false);

    if (destino === "cdp") {
      renderizarListaCdp(cdpCache);
    } else if (destino === "wl") {
      carregarRanksCompletosDoGrupo();
    } else if (destino === "gerar-codigo") {
      atualizarCamposGeradorPorTipo();
      renderizarCodigosEmitidos(codigosCache);
    } else if (destino === "coins") {
      renderizarCoins();
    } else if (destino === "historico-patentes") {
      renderizarHistoricoPatentes(historicoCache);
    }
  }

  function aplicarPermissaoWl(operador) {
    const liberado = possuiAcessoWl(operador);
    if (itemNavWl) itemNavWl.hidden = !liberado;
    if (!liberado && secaoWl && secaoWl.classList.contains("ativa")) {
      abrirTela("inicio");
    }
    if (itemNavGeradorCodigo) itemNavGeradorCodigo.hidden = !liberado;
    if (!liberado && secaoGerarCodigo && secaoGerarCodigo.classList.contains("ativa")) {
      abrirTela("inicio");
    }
  }

  function resolverUrlAvatar(operador) {
    if (!operador) return "";
    if (operador.avatar_url) return String(operador.avatar_url);
    const uid = operador.user_id || operador.id;
    if (!uid) return "";
    return (
      "https://thumbnails.roblox.com/v1/users/avatar-headshot" +
      `?userIds=${encodeURIComponent(uid)}&size=150x150&format=Png&isCircular=false`
    );
  }

  async function definirAvatarElemento(container, url, altTexto) {
    if (!container || !url) return;

    let img = container.querySelector("img");
    if (!img) {
      img = document.createElement("img");
      img.style.width = "100%";
      img.style.height = "100%";
      img.style.objectFit = "cover";
      img.style.borderRadius = "inherit";
      img.style.display = "block";
      container.innerHTML = "";
      container.appendChild(img);
    }

    img.alt = altTexto || "Avatar";

    if (url.includes("thumbnails.roblox.com/v1/users/avatar-headshot")) {
      try {
        const resp = await fetch(url);
        if (resp.ok) {
          const dados = await resp.json().catch(() => ({}));
          const item = Array.isArray(dados.data) ? dados.data[0] : null;
          if (item && item.state === "Completed" && item.imageUrl) {
            if (img.src !== item.imageUrl) img.src = item.imageUrl;
            return;
          }
        }
      } catch (_) {}
    }

    if (img.src !== url) img.src = url;
  }

  function aplicarOperadorNaHud(operador) {
    if (!operador) return;
    operadorAtual = operador;
    const nome = operador.username || operador.display_name || "Operador";
    const patente = operador.patente || "Conectado";

    if (lblUsuario) lblUsuario.textContent = nome;
    if (lblPatente) lblPatente.textContent = patente;
    if (inicioLblUsuario) inicioLblUsuario.textContent = nome;
    if (inicioLblPatente) inicioLblPatente.textContent = patente;

    const urlAvatar = resolverUrlAvatar(operador);
    if (urlAvatar) {
      definirAvatarElemento(avatarLateral, urlAvatar, nome);
      definirAvatarElemento(avatarInicio, urlAvatar, nome);
    }

    aplicarPermissaoWl(operador);
    renderizarListaCdp(cdpCache);
  }

  async function exigirSessaoAntesDoPainel() {
    try {
      const resp = await fetch("/api/auth/sessao", { credentials: "same-origin" });
      if (resp.status === 401) {
        irParaLogin();
        return false;
      }

      const dados = await resp.json().catch(() => ({}));
      if (resp.ok && dados.ok && dados.autenticado && dados.operador) {
        localStorage.setItem("qg_operador_roblox", JSON.stringify(dados.operador));
        aplicarOperadorNaHud(dados.operador);
        return true;
      }
    } catch (_) {}

    irParaLogin();
    return false;
  }

  if (btnSair) {
    btnSair.addEventListener("click", async () => {
      try {
        await fetch("/api/auth/logout", {
          method: "POST",
          credentials: "same-origin",
        });
      } catch (_) {}
      irParaLogin();
    });
  }

  botoesNav.forEach((btn) => {
    btn.addEventListener("click", () => abrirTela(btn.dataset.rota));
  });

  atalhos.forEach((btn) => {
    btn.addEventListener("click", () => abrirTela(btn.dataset.atalho));
  });

  abrirTela("inicio");

  function filtrarBotoes(termo) {
    const filtro = termo.trim().toLowerCase();

    botoesNav.forEach((btn) => {
      const li = btn.closest("li");
      if (!li || li.hidden) return;
      const textoBotao = btn.textContent.toLowerCase();
      const rotaBotao = (btn.dataset.rota || "").toLowerCase();
      const corresponde =
        !filtro || textoBotao.includes(filtro) || rotaBotao.includes(filtro);
      li.classList.toggle("oculto", !corresponde);
    });
  }

  if (inputBusca) {
    inputBusca.addEventListener("input", (e) => filtrarBotoes(e.target.value));
    inputBusca.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        const primeiroVisivel = botoesNav.find((btn) => {
          const li = btn.closest("li");
          return li && !li.hidden && !li.classList.contains("oculto");
        });
        if (primeiroVisivel) {
          e.preventDefault();
          abrirTela(primeiroVisivel.dataset.rota);
          inputBusca.value = "";
          filtrarBotoes("");
        }
      } else if (e.key === "Escape") {
        inputBusca.value = "";
        filtrarBotoes("");
        inputBusca.blur();
      }
    });
  }

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      if (inputBusca) {
        inputBusca.focus();
        inputBusca.select();
      }
    }
  });

  function aplicarTema(novoModo) {
    modoTema = novoModo;
    localStorage.setItem("qg_tema", novoModo);

    const usarClaro =
      novoModo === "claro"
        ? true
        : novoModo === "escuro"
        ? false
        : !mediaSistemaEscuro.matches;

    document.body.classList.toggle("tema-claro", usarClaro);
    document.documentElement.setAttribute("data-tema", usarClaro ? "claro" : "escuro");

    [btnTemaEscuro, btnTemaClaro, btnTemaSistema].forEach((btn) => {
      if (btn) btn.classList.remove("tema-ativo");
    });

    if (novoModo === "escuro" && btnTemaEscuro) btnTemaEscuro.classList.add("tema-ativo");
    if (novoModo === "claro" && btnTemaClaro) btnTemaClaro.classList.add("tema-ativo");
    if (novoModo === "sistema" && btnTemaSistema) btnTemaSistema.classList.add("tema-ativo");
  }

  if (btnTemaEscuro) btnTemaEscuro.addEventListener("click", () => aplicarTema("escuro"));
  if (btnTemaClaro) btnTemaClaro.addEventListener("click", () => aplicarTema("claro"));
  if (btnTemaSistema) btnTemaSistema.addEventListener("click", () => aplicarTema("sistema"));

  mediaSistemaEscuro.addEventListener("change", () => {
    if (modoTema === "sistema") aplicarTema("sistema");
  });

  aplicarTema(modoTema);

  function atualizarEstadoSom() {
    if (!btnSom) return;
    btnSom.classList.toggle("mutado", somMutado);
    btnSom.setAttribute("aria-pressed", String(!somMutado));
  }

  if (btnSom) {
    btnSom.addEventListener("click", () => {
      somMutado = !somMutado;
      atualizarEstadoSom();
    });
    atualizarEstadoSom();
  }

  if (btnAtualizar) {
    btnAtualizar.addEventListener("click", async () => {
      try {
        const resp = await fetch("/api/sincronizar", { credentials: "same-origin" });
        if (resp.status === 401) {
          irParaLogin();
          return;
        }
        const dados = await resp.json();
        if (dados.ok) {
          renderizarTudo(dados);
          setStatus("Sincronizado.");
        } else if (dados.erro) {
          setStatus(dados.erro, true);
        }
      } catch (_) {
        window.location.reload();
      }
    });
  }

  function formatarSegundosCdp(seg) {
    const total = Math.max(0, Math.floor(Number(seg) || 0));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    return `${String(h).padStart(2, "0")}h ${String(m).padStart(2, "0")}m ${String(s).padStart(2, "0")}s`;
  }

  function calcularRestanteDiario() {
    const prox = Number(coinsCache.proximo_diario_em || 0);
    if (prox > 0) {
      return Math.max(0, prox - Math.floor(Date.now() / 1000));
    }
    return Math.max(0, Number(coinsCache.restante_diario_segundos) || 0);
  }

  function renderizarCoins() {
    const saldo = Number(coinsCache.saldo || 0);
    if (saldoCoinsAtual) saldoCoinsAtual.textContent = String(saldo);

    const restante = calcularRestanteDiario();
    const disponivel = restante <= 0;

    if (btnResgatarDiario) {
      btnResgatarDiario.disabled = !disponivel;
      btnResgatarDiario.textContent = disponivel
        ? "RESGATAR 10 COINS"
        : `AGUARDE (${formatarSegundosCdp(restante)})`;
    }

    if (timerDiarioCoins) {
      timerDiarioCoins.textContent = disponivel
        ? "Disponível para resgate agora."
        : `Próximo resgate em ${formatarSegundosCdp(restante)}.`;
    }

    if (btnComprarTirarCdp) {
      btnComprarTirarCdp.disabled = saldo < Number(coinsCache.custo_tirar_cdp || 500);
    }
    if (btnComprarSubirPatente) {
      btnComprarSubirPatente.disabled = saldo < Number(coinsCache.custo_subir_patente || 1000);
    }
  }

  if (btnResgatarDiario) {
    btnResgatarDiario.addEventListener("click", async () => {
      btnResgatarDiario.disabled = true;
      setLojaStatus("Resgatando coins diários...");
      try {
        const resp = await fetch("/api/coins/diario", {
          method: "POST",
          credentials: "same-origin",
        });
        if (resp.status === 401) {
          irParaLogin();
          return;
        }
        const dados = await resp.json().catch(() => ({}));
        if (!resp.ok || !dados.ok) {
          throw new Error(dados.erro || "Falha ao resgatar coins diários.");
        }
        renderizarTudo(dados);
        setLojaStatus(dados.mensagem || "+10 coins resgatados!");
      } catch (err) {
        setLojaStatus(err.message, true);
      } finally {
        renderizarCoins();
      }
    });
  }

  async function executarCompraLoja(itemId) {
    if (btnComprarTirarCdp) btnComprarTirarCdp.disabled = true;
    if (btnComprarSubirPatente) btnComprarSubirPatente.disabled = true;
    setLojaStatus("Processando compra...");

    try {
      const resp = await fetch("/api/coins/comprar", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ item: itemId }),
      });
      if (resp.status === 401) {
        irParaLogin();
        return;
      }
      const dados = await resp.json().catch(() => ({}));
      if (!resp.ok || !dados.ok) {
        throw new Error(dados.erro || "Falha na compra.");
      }
      renderizarTudo(dados);
      setLojaStatus(dados.mensagem || "Compra realizada com sucesso!");
    } catch (err) {
      setLojaStatus(err.message, true);
    } finally {
      renderizarCoins();
    }
  }

  if (btnComprarTirarCdp) {
    btnComprarTirarCdp.addEventListener("click", () => executarCompraLoja("tirar_cdp"));
  }
  if (btnComprarSubirPatente) {
    btnComprarSubirPatente.addEventListener("click", () => executarCompraLoja("subir_patente"));
  }

  function renderizarHistoricoPatentes(lista = historicoCache) {
    if (!listaHistoricoPatentes) return;
    const itens = Array.isArray(lista) ? lista : [];
    const termo = (inputBuscaHistorico ? inputBuscaHistorico.value : "").trim().toLowerCase();

    const filtrados = itens.filter((item) => {
      if (!termo) return true;
      const nome = String(item.username || "").toLowerCase();
      const cargo = String(item.novo_cargo || "").toLowerCase();
      return nome.includes(termo) || cargo.includes(termo);
    });

    listaHistoricoPatentes.innerHTML = "";
    if (!filtrados.length) {
      const p = document.createElement("p");
      p.className = "arquivo-vazio";
      p.textContent = termo
        ? "Nenhum registro encontrado para esse filtro."
        : "Nenhum registro de promoção arquivado até o momento.";
      listaHistoricoPatentes.appendChild(p);
      return;
    }

    const ul = document.createElement("ul");
    ul.className = "lista-historico-crescente";

    filtrados.forEach((item, idx) => {
      const li = document.createElement("li");
      li.className = "item-historico-patente";
      const posicaoAsc = filtrados.length - idx;
      const nick = item.username || "Militar";
      const cargo = item.novo_cargo || "Patente";
      const anterior = item.cargo_anterior ? `${item.cargo_anterior} → ` : "";
      const dataStr = item.registrado_em
        ? new Date(Number(item.registrado_em) * 1000).toLocaleString("pt-BR")
        : "";
      li.innerHTML = `
        <span class="historico-ordem">#${posicaoAsc}</span>
        <div class="historico-info">
          <strong>${nick}</strong>
          <span>${anterior}${cargo}</span>
        </div>
        <span class="historico-data">${dataStr}</span>
      `;
      ul.appendChild(li);
    });

    listaHistoricoPatentes.appendChild(ul);
  }

  if (inputBuscaHistorico) {
    inputBuscaHistorico.addEventListener("input", () => renderizarHistoricoPatentes(historicoCache));
  }

  function atualizarCamposGeradorPorTipo() {
    const tipo = selectTipoCodigo ? selectTipoCodigo.value : "promover";

    if (opcoesCodigoPromover) {
      opcoesCodigoPromover.hidden = true;
    }
    if (opcoesCodigoCdp) {
      opcoesCodigoCdp.hidden = tipo !== "tirar_cdp";
    }
    if (opcoesCodigoCoins) {
      opcoesCodigoCoins.hidden = tipo !== "dar_coins";
    }
    if (campoHorasCdpCodigo && selectModoCdpCodigo) {
      const mostrarHoras = tipo === "tirar_cdp" && selectModoCdpCodigo.value === "horas";
      campoHorasCdpCodigo.hidden = !mostrarHoras;
    }
  }

  if (selectTipoCodigo) {
    selectTipoCodigo.addEventListener("change", atualizarCamposGeradorPorTipo);
  }
  if (selectModoCdpCodigo) {
    selectModoCdpCodigo.addEventListener("change", atualizarCamposGeradorPorTipo);
  }
  atualizarCamposGeradorPorTipo();

  function extrairRanksDoEstado(estado = {}) {
    const mapa = new Map();

    const adicionarRank = (item, idx = 0) => {
      if (!item) return;
      let id = "";
      let nome = "";
      let rank = 0;

      if (typeof item === "string") {
        nome = item.trim();
        id = nome;
        rank = idx + 1;
      } else {
        id = String(item.id ?? item.role_id ?? item.cargo_id ?? item.nome ?? item.name ?? "").trim();
        nome = String(item.nome ?? item.name ?? item.role_name ?? item.cargo_nome ?? "").trim();
        rank = Number(item.rank ?? idx + 1);
      }

      if (!nome) return;
      const chave = `${rank}:${nome.toLowerCase()}`;
      if (!mapa.has(chave)) {
        mapa.set(chave, {
          id: id || nome,
          nome,
          rank: Number.isFinite(rank) ? rank : 0,
        });
      }
    };

    const candidatos =
      estado.cargos || estado.roles || estado.ranks || estado.lista_cargos || [];
    if (Array.isArray(candidatos)) {
      candidatos.forEach((c, idx) => adicionarRank(c, idx));
    }

    (estado.membros || []).forEach((m, idx) => {
      const nome = String(m.cargo_nome || m.role_name || m.patente || "").trim();
      const rank = Number(m.rank ?? 0);
      if (nome || rank > 0) {
        adicionarRank(
          {
            id: m.cargo_id ?? m.role_id ?? nome,
            nome: nome || `Rank ${rank}`,
            rank,
          },
          idx
        );
      }
    });

    return Array.from(mapa.values()).sort((a, b) => a.rank - b.rank);
  }

  async function carregarRanksCompletosDoGrupo() {
    const gid = groupIdAtual || (operadorAtual && operadorAtual.group_id);
    if (!gid) return;
    try {
      const resp = await fetch(`https://groups.roblox.com/v1/groups/${gid}/roles`);
      if (!resp.ok) return;
      const dados = await resp.json().catch(() => ({}));
      const roles = Array.isArray(dados.roles) ? dados.roles : [];
      if (!roles.length) return;

      const mapa = new Map();
      ranksGrupoCache.forEach((r) => mapa.set(`${r.rank}:${r.nome.toLowerCase()}`, r));
      roles.forEach((role) => {
        const nome = String(role.name || "").trim();
        const rank = Number(role.rank ?? 0);
        const id = String(role.id ?? nome).trim();
        if (!nome) return;
        mapa.set(`${rank}:${nome.toLowerCase()}`, { id, nome, rank });
      });

      ranksGrupoCache = Array.from(mapa.values()).sort((a, b) => a.rank - b.rank);
      popularSelectRanks(wlPromoverRank, ranksGrupoCache, "Escolha o novo rank...");
      popularSelectRanks(wlRebaixarRank, ranksGrupoCache, "Escolha o rank inferior...");
    } catch (_) {}
  }

  function popularSelectRanks(selectEl, ranks, placeholder) {
    if (!selectEl) return;
    const valorAnterior = selectEl.value;
    selectEl.innerHTML = "";

    const optInicial = document.createElement("option");
    optInicial.value = "";
    optInicial.textContent = ranks.length ? placeholder : "Nenhum rank carregado do grupo";
    selectEl.appendChild(optInicial);

    ranks.forEach((r) => {
      const opt = document.createElement("option");
      opt.value = r.id || r.nome;
      opt.dataset.nome = r.nome;
      opt.textContent = r.rank ? `[${r.rank}] ${r.nome}` : r.nome;
      selectEl.appendChild(opt);
    });

    if (valorAnterior) selectEl.value = valorAnterior;
  }

  function preencherRanksWl(estado = {}) {
    const ranks = extrairRanksDoEstado(estado);
    if (ranks.length > 0) {
      const mapa = new Map();
      ranksGrupoCache.forEach((r) => mapa.set(`${r.rank}:${r.nome.toLowerCase()}`, r));
      ranks.forEach((r) => mapa.set(`${r.rank}:${r.nome.toLowerCase()}`, r));
      ranksGrupoCache = Array.from(mapa.values()).sort((a, b) => a.rank - b.rank);
    }
    popularSelectRanks(wlPromoverRank, ranksGrupoCache, "Escolha o novo rank...");
    popularSelectRanks(wlRebaixarRank, ranksGrupoCache, "Escolha o rank inferior...");
    carregarRanksCompletosDoGrupo();
  }

  function parsearNicks(texto) {
    return String(texto || "")
      .split(/[\n,;]+/)
      .map((n) => n.trim())
      .filter(Boolean);
  }

  async function executarAcaoWl(tipo, nicks, rankValor) {
    const endpoint = tipo === "promover" ? "/api/wl/promover" : "/api/wl/rebaixar";
    let resp;
    try {
      resp = await fetch(endpoint, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nicks, rank: rankValor }),
      });
    } catch (_) {
      throw new Error(
        `Sem conexão com o servidor (${endpoint}): verifique se o servidor.py está rodando em http://127.0.0.1:8000.`
      );
    }

    if (resp.status === 401) {
      irParaLogin();
      return null;
    }

    const dados = await resp.json().catch(() => ({}));
    if (!resp.ok || !dados.ok) {
      throw new Error(
        dados.erro || dados.mensagem || `Falha HTTP ${resp.status} na operação em lote.`
      );
    }
    return dados;
  }

  if (btnWlPromover) {
    btnWlPromover.addEventListener("click", async () => {
      const nicks = parsearNicks(wlPromoverNicks ? wlPromoverNicks.value : "");
      const rank = wlPromoverRank ? wlPromoverRank.value : "";

      if (!nicks.length) {
        setWlStatus("Informe pelo menos um nick para promover.", true);
        return;
      }
      if (!rank) {
        setWlStatus("Selecione o novo rank para promover.", true);
        return;
      }

      btnWlPromover.disabled = true;
      setWlStatus(`Promovendo ${nicks.length} militar(es) em lote...`);

      try {
        const dados = await executarAcaoWl("promover", nicks, rank);
        if (!dados) return;
        renderizarTudo(dados);
        if (wlPromoverNicks) wlPromoverNicks.value = "";
        setWlStatus(dados.mensagem || "Promoção em lote concluída.");
      } catch (err) {
        setWlStatus(err.message, true);
      } finally {
        btnWlPromover.disabled = false;
      }
    });
  }

  if (btnWlRebaixar) {
    btnWlRebaixar.addEventListener("click", async () => {
      const nicks = parsearNicks(wlRebaixarNicks ? wlRebaixarNicks.value : "");
      const rank = wlRebaixarRank ? wlRebaixarRank.value : "";

      if (!nicks.length) {
        setWlStatus("Informe pelo menos um nick para rebaixar.", true);
        return;
      }
      if (!rank) {
        setWlStatus("Selecione o rank inferior para rebaixar.", true);
        return;
      }

      btnWlRebaixar.disabled = true;
      setWlStatus(`Rebaixando ${nicks.length} militar(es) em lote...`);

      try {
        const dados = await executarAcaoWl("rebaixar", nicks, rank);
        if (!dados) return;
        renderizarTudo(dados);
        if (wlRebaixarNicks) wlRebaixarNicks.value = "";
        setWlStatus(dados.mensagem || "Rebaixamento em lote concluído.");
      } catch (err) {
        setWlStatus(err.message, true);
      } finally {
        btnWlRebaixar.disabled = false;
      }
    });
  }

  function renderizarCodigosEmitidos(lista = codigosCache) {
    if (!listaCodigosGerados) return;
    const itens = Array.isArray(lista) ? lista : [];
    listaCodigosGerados.innerHTML = "";

    if (!itens.length) {
      const vazio = document.createElement("li");
      vazio.className = "log-vazio";
      vazio.textContent = "Nenhum código gerado até o momento.";
      listaCodigosGerados.appendChild(vazio);
      return;
    }

    itens.forEach((c) => {
      const li = document.createElement("li");
      li.className = "item-codigo-emitido";
      const statusTxt = c.ativo ? "ATIVO" : c.expirado ? "EXPIRADO" : "ESGOTADO";
      const usosTxt = `${c.usos_realizados || 0}/${c.limite_resgate || 1}`;
      let detalheTipo = "TIPO: SUBIR PATENTE";
      if (c.tipo_codigo === "tirar_cdp") {
        detalheTipo = c.cdp_remover_tudo
          ? "TIPO: TIRAR CDP (TUDO)"
          : `TIPO: TIRAR CDP (${c.cdp_horas_remover || 0}H)`;
      } else if (c.tipo_codigo === "dar_coins") {
        detalheTipo = `TIPO: DAR COINS (+${c.quantidade_coins || 0})`;
      }
      li.textContent = `${c.codigo} • ${statusTxt} • ${detalheTipo} • Usos: ${usosTxt} • Por: ${c.criado_por || "-"}`;
      listaCodigosGerados.appendChild(li);
    });
  }

  if (btnCopiarCodigoGerado && textoCodigoGerado) {
    btnCopiarCodigoGerado.addEventListener("click", async () => {
      const cod = textoCodigoGerado.textContent.trim();
      if (!cod) return;
      try {
        await navigator.clipboard.writeText(cod);
        btnCopiarCodigoGerado.textContent = "COPIADO";
        setTimeout(() => {
          btnCopiarCodigoGerado.textContent = "COPIAR";
        }, 1500);
      } catch (_) {}
    });
  }

  if (formGerarCodigo) {
    formGerarCodigo.addEventListener("submit", async (e) => {
      e.preventDefault();
      const tipoCodigo = selectTipoCodigo ? selectTipoCodigo.value : "promover";
      const limite = Number(inputLimiteResgate ? inputLimiteResgate.value : 1);
      const tempo = Number(inputTempoAtivado ? inputTempoAtivado.value : 30);
      const unidade = selectUnidadeTempo ? selectUnidadeTempo.value : "minutos";
      const bloquearCdp = selectBloquearCdp ? selectBloquearCdp.value === "sim" : true;
      const cdpRemoverTudo =
        tipoCodigo === "tirar_cdp" && selectModoCdpCodigo
          ? selectModoCdpCodigo.value === "tudo"
          : true;
      const cdpHorasRemover =
        tipoCodigo === "tirar_cdp" && !cdpRemoverTudo && inputHorasCdpCodigo
          ? Number(inputHorasCdpCodigo.value || 0)
          : 0;
      const quantidadeCoins =
        tipoCodigo === "dar_coins" && inputCoinsCodigo
          ? Number(inputCoinsCodigo.value || 0)
          : 0;

      if (!Number.isFinite(limite) || limite < 1) {
        if (statusGerarCodigo) {
          statusGerarCodigo.textContent = "Informe um limite de resgate válido (>= 1).";
          statusGerarCodigo.classList.add("erro");
        }
        return;
      }
      if (!Number.isFinite(tempo) || tempo < 1) {
        if (statusGerarCodigo) {
          statusGerarCodigo.textContent = "Informe um tempo ativado válido (>= 1).";
          statusGerarCodigo.classList.add("erro");
        }
        return;
      }

      if (btnGerarCodigoPromocao) btnGerarCodigoPromocao.disabled = true;
      if (statusGerarCodigo) {
        statusGerarCodigo.textContent = "Gerando código...";
        statusGerarCodigo.classList.remove("erro");
      }

      try {
        const resp = await fetch("/api/codigos/gerar", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            tipo_codigo: tipoCodigo,
            limite_resgate: limite,
            tempo_ativado: tempo,
            unidade_tempo: unidade,
            bloquear_cdp: bloquearCdp,
            cdp_remover_tudo: cdpRemoverTudo,
            cdp_horas_remover: cdpHorasRemover,
            quantidade_coins: quantidadeCoins,
          }),
        });
        if (resp.status === 401) {
          irParaLogin();
          return;
        }
        const dados = await resp.json().catch(() => ({}));
        if (!resp.ok || !dados.ok) {
          throw new Error(dados.erro || "Falha ao gerar código.");
        }
        renderizarTudo(dados);
        if (dados.codigo_gerado && caixaCodigoGerado && textoCodigoGerado) {
          textoCodigoGerado.textContent = dados.codigo_gerado.codigo;
          caixaCodigoGerado.hidden = false;
        }
        if (statusGerarCodigo) {
          statusGerarCodigo.textContent = dados.mensagem || "Código gerado com sucesso.";
          statusGerarCodigo.classList.remove("erro");
        }
      } catch (err) {
        if (statusGerarCodigo) {
          statusGerarCodigo.textContent = err.message;
          statusGerarCodigo.classList.add("erro");
        }
      } finally {
        if (btnGerarCodigoPromocao) btnGerarCodigoPromocao.disabled = false;
      }
    });
  }

  if (formResgatarCodigo) {
    formResgatarCodigo.addEventListener("submit", async (e) => {
      e.preventDefault();
      const codigo = inputCodigo ? inputCodigo.value.trim() : "";
      if (!codigo) {
        if (statusResgateCodigo) {
          statusResgateCodigo.textContent = "Digite um código para resgatar.";
          statusResgateCodigo.classList.add("erro");
        }
        return;
      }

      if (btnResgatarCodigo) btnResgatarCodigo.disabled = true;
      if (statusResgateCodigo) {
        statusResgateCodigo.textContent = "Validando código...";
        statusResgateCodigo.classList.remove("erro");
      }

      try {
        const resp = await fetch("/api/codigos/resgatar", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ codigo }),
        });
        if (resp.status === 401) {
          irParaLogin();
          return;
        }
        const dados = await resp.json().catch(() => ({}));
        if (!resp.ok || !dados.ok) {
          throw new Error(dados.erro || "Falha ao resgatar código.");
        }
        renderizarTudo(dados);
        if (inputCodigo) inputCodigo.value = "";
        if (statusResgateCodigo) {
          statusResgateCodigo.textContent = dados.mensagem || "Código resgatado com sucesso!";
          statusResgateCodigo.classList.remove("erro");
        }
      } catch (err) {
        if (statusResgateCodigo) {
          statusResgateCodigo.textContent = err.message;
          statusResgateCodigo.classList.add("erro");
        }
      } finally {
        if (btnResgatarCodigo) btnResgatarCodigo.disabled = false;
      }
    });
  }

  function calcularRestanteCdp(item) {
    if (!item) return 0;
    if (typeof item.fim_em === "number" && item.fim_em > 0) {
      return Math.max(0, item.fim_em - Math.floor(Date.now() / 1000));
    }
    return Math.max(0, Number(item.restante_segundos) || 0);
  }

  function buscarCdpBloqueioPorNick(nick) {
    const alvo = String(nick || "").trim().toLowerCase();
    if (!alvo) return null;
    for (const item of cdpCache) {
      const nomeItem = String(item.username || "").trim().toLowerCase();
      const restante = calcularRestanteCdp(item);
      if (nomeItem === alvo && restante > 0) {
        return { item, restante };
      }
    }
    return null;
  }

  function renderizarListaCdp(lista = cdpCache) {
    const listaValida = Array.isArray(lista) ? lista : [];
    const ativosCount = listaValida.filter((item) => calcularRestanteCdp(item) > 0).length;

    if (metricaCdp) {
      metricaCdp.textContent = String(ativosCount);
    }

    if (inicioTempoRestante && operadorAtual) {
      const meuNome = String(operadorAtual.username || "").toLowerCase();
      const meuId = String(operadorAtual.user_id || "");
      const meuCdp = listaValida.find((item) => {
        const mesmoId = meuId && String(item.user_id || "") === meuId;
        const mesmoNick = meuNome && String(item.username || "").toLowerCase() === meuNome;
        return mesmoId || mesmoNick;
      });
      inicioTempoRestante.textContent = meuCdp
        ? formatarSegundosCdp(calcularRestanteCdp(meuCdp))
        : "00h 00m 00s";
    }

    if (!listaCdp) return;
    const termo = (inputBuscaCdp ? inputBuscaCdp.value : "").trim().toLowerCase();

    const filtrados = listaValida.filter((item) => {
      if (!termo) return true;
      const nome = String(item.username || "").toLowerCase();
      const patente = String(item.patente || "").toLowerCase();
      return nome.includes(termo) || patente.includes(termo);
    });

    listaCdp.innerHTML = "";
    if (!filtrados.length) {
      const vazio = document.createElement("p");
      vazio.className = "arquivo-vazio";
      vazio.textContent = termo
        ? "Nenhum militar em CDP corresponde à busca."
        : "Nenhum militar em CDP no momento.";
      listaCdp.appendChild(vazio);
      return;
    }

    filtrados.forEach((item) => {
      const restante = calcularRestanteCdp(item);
      const art = document.createElement("article");
      art.className = "cartao-cdp";
      if (restante <= 0) art.classList.add("cdp-concluido");

      const cab = document.createElement("div");
      cab.className = "cdp-cabecalho";

      const av = document.createElement("div");
      av.className = "cdp-avatar";
      av.setAttribute("aria-hidden", "true");

      const idBox = document.createElement("div");
      idBox.className = "cdp-identidade";

      const lblUser = document.createElement("label");
      lblUser.className = "cdp-usuario";
      lblUser.textContent = item.username || "Militar";

      const lblRank = document.createElement("label");
      lblRank.className = "cdp-patente";
      lblRank.textContent = item.patente || "";

      idBox.appendChild(lblUser);
      idBox.appendChild(lblRank);

      const btnExp = document.createElement("button");
      btnExp.type = "button";
      btnExp.className = "btn-expandir-cdp";
      btnExp.setAttribute("aria-label", "Detalhes do militar");
      btnExp.addEventListener("click", () => art.classList.toggle("expandido"));

      cab.appendChild(av);
      cab.appendChild(idBox);
      cab.appendChild(btnExp);

      const detalhes = document.createElement("div");
      detalhes.className = "cdp-detalhes";
      const horas = Number(item.horas_exigidas || 0);
      detalhes.textContent = horas
        ? `EXIGIDO: ${horas}h • STATUS: ${restante > 0 ? "BLOQUEADO" : "APTO"}`
        : `STATUS: ${restante > 0 ? "BLOQUEADO" : "APTO"}`;

      const rod = document.createElement("div");
      rod.className = "cdp-rodape";

      const titulo = document.createElement("span");
      titulo.className = "micro-titulo";
      titulo.textContent = restante > 0 ? "TEMPO RESTANTE" : "CAPACITAÇÃO CONCLUÍDA";

      const timer = document.createElement("span");
      timer.className = "cdp-temporizador";
      timer.textContent = formatarSegundosCdp(restante);

      rod.appendChild(titulo);
      rod.appendChild(timer);

      art.appendChild(cab);
      art.appendChild(detalhes);
      art.appendChild(rod);
      listaCdp.appendChild(art);
    });
  }

  if (inputBuscaCdp) {
    inputBuscaCdp.addEventListener("input", () => renderizarListaCdp(cdpCache));
  }

  setInterval(() => {
    if (cdpCache.length > 0) {
      renderizarListaCdp(cdpCache);
    }
    renderizarCoins();
  }, 1000);

  function renderizarFila(fila = []) {
    filaLocal = Array.isArray(fila) ? fila : [];

    if (contadorMilitares) {
      contadorMilitares.textContent = `${filaLocal.length} / 15`;
    }

    if (!listaMilitares) return;
    listaMilitares.innerHTML = "";

    if (!filaLocal.length) {
      const vazio = document.createElement("li");
      vazio.className = "estado-vazio";
      vazio.textContent = "Nenhum militar na lista de despacho.";
      listaMilitares.appendChild(vazio);
      return;
    }

    filaLocal.forEach((m) => {
      const nome = typeof m === "string" ? m : m.username;
      const li = document.createElement("li");
      li.className = "militar-selecionado-item";

      const texto = document.createElement("span");
      texto.textContent = nome;

      const btnRemover = document.createElement("button");
      btnRemover.type = "button";
      btnRemover.textContent = "X";
      btnRemover.addEventListener("click", async () => {
        filaLocal = filaLocal.filter((item) => {
          const itemNome = typeof item === "string" ? item : item.username;
          return itemNome.toLowerCase() !== nome.toLowerCase();
        });
        renderizarFila(filaLocal);
        setStatus("");

        try {
          const resp = await fetch("/api/promocao/remover", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: nome }),
          });
          if (resp.status === 401) {
            irParaLogin();
            return;
          }
          const dados = await resp.json();
          if (dados.ok && Array.isArray(dados.fila_promocao)) {
            renderizarFila(dados.fila_promocao);
          }
        } catch (_) {}
      });

      li.appendChild(texto);
      li.appendChild(btnRemover);
      listaMilitares.appendChild(li);
    });
  }

  function renderizarEstado(estado = {}) {
    const logs = Array.isArray(estado.registro_auditoria) ? estado.registro_auditoria : [];

    if (metricaPromocoes) metricaPromocoes.textContent = String(logs.length);
    if (metricaCodigos) metricaCodigos.textContent = String(codigosDisponiveisCache);

    if (Array.isArray(estado.cdp)) {
      cdpCache = estado.cdp;
    }
    renderizarListaCdp(cdpCache);

    if (listaAtividades && logs.length > 0) {
      listaAtividades.innerHTML = "";
      logs.slice(0, 5).forEach((item) => {
        const li = document.createElement("li");
        const autor = item.autor_username || "Sistema";
        const acao = item.acao || item.actionType || "Registro";
        li.textContent = `${autor} — ${acao}`;
        listaAtividades.appendChild(li);
      });
    }

    preencherRanksWl(estado);
  }

  function renderizarTudo(payload = {}) {
    if (payload.group_id) groupIdAtual = payload.group_id;
    if (payload.operador) aplicarOperadorNaHud(payload.operador);
    if (typeof payload.codigos_disponiveis === "number") {
      codigosDisponiveisCache = payload.codigos_disponiveis;
    }
    if (Array.isArray(payload.codigos)) {
      codigosCache = payload.codigos;
      renderizarCodigosEmitidos(codigosCache);
    }
    if (payload.coins && typeof payload.coins === "object") {
      coinsCache = { ...coinsCache, ...payload.coins };
      renderizarCoins();
    }
    if (Array.isArray(payload.historico_patentes)) {
      historicoCache = payload.historico_patentes;
      renderizarHistoricoPatentes(historicoCache);
    }
    if (payload.estado) renderizarEstado(payload.estado);
    if (Array.isArray(payload.fila_promocao)) renderizarFila(payload.fila_promocao);
  }

  async function incluirMilitarAtual() {
    if (!inputNickname) return;
    const nickname = inputNickname.value.trim();
    if (!nickname) return;

    const bloqueio = buscarCdpBloqueioPorNick(nickname);
    if (bloqueio) {
      setStatus(
        `${nickname} está em CDP (${bloqueio.item.patente}) — resta ${formatarSegundosCdp(
          bloqueio.restante
        )}.`,
        true
      );
      return;
    }

    if (filaLocal.length >= 15) {
      setStatus("Limite de 15 militares atingido.", true);
      return;
    }

    const jaExiste = filaLocal.some((item) => {
      const nomeItem = typeof item === "string" ? item : item.username;
      return nomeItem.toLowerCase() === nickname.toLowerCase();
    });

    if (jaExiste) {
      setStatus("Militar já está na lista.", true);
      return;
    }

    filaLocal.push({ username: nickname });
    renderizarFila(filaLocal);
    inputNickname.value = "";
    setStatus(`${nickname} incluído (${filaLocal.length}/15).`);

    try {
      const resp = await fetch("/api/promocao/incluir", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nickname }),
      });
      if (resp.status === 401) {
        irParaLogin();
        return;
      }
      const dados = await resp.json();
      if (Array.isArray(dados.fila_promocao)) {
        renderizarFila(dados.fila_promocao);
      }
      if (dados.mensagem || dados.erro) {
        setStatus(dados.mensagem || dados.erro, !dados.ok);
      }
    } catch (_) {}
  }

  if (btnAdicionarMilitar) {
    btnAdicionarMilitar.addEventListener("click", incluirMilitarAtual);
  }

  if (inputNickname) {
    inputNickname.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        incluirMilitarAtual();
      }
    });
  }

  if (formEntregarPatente) {
    formEntregarPatente.addEventListener("submit", async (e) => {
      e.preventDefault();
      for (const m of filaLocal) {
        const nomeFila = typeof m === "string" ? m : m.username;
        const bloqueio = buscarCdpBloqueioPorNick(nomeFila);
        if (bloqueio) {
          setStatus(
            `${nomeFila} está em CDP (${bloqueio.item.patente}) — resta ${formatarSegundosCdp(
              bloqueio.restante
            )}.`,
            true
          );
          return;
        }
      }

      if (btnPromover) btnPromover.disabled = true;
      setStatus("Processando promoção...");

      try {
        const resp = await fetch("/api/promocao/confirmar", {
          method: "POST",
          credentials: "same-origin",
        });
        if (resp.status === 401) {
          irParaLogin();
          return;
        }
        const dados = await resp.json();
        if (dados.ok) {
          renderizarTudo(dados);
          formEntregarPatente.reset();
          setStatus("Promoção concluída.");
        } else {
          setStatus(dados.erro || "Falha ao promover.", true);
        }
      } catch (err) {
        setStatus(`Erro de conexão: ${err.message}`, true);
      } finally {
        if (btnPromover) btnPromover.disabled = false;
      }
    });
  }

  exigirSessaoAntesDoPainel().then((ok) => {
    if (!ok) return;
    fetch("/api/estado", { credentials: "same-origin" })
      .then((r) => {
        if (r.status === 401) {
          irParaLogin();
          return null;
        }
        return r.json();
      })
      .then((dados) => {
        if (dados) renderizarTudo(dados);
      })
      .catch(() => {});
  });
});