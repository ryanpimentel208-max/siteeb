document.addEventListener("DOMContentLoaded", () => {
  const formLogin = document.getElementById("form-login-roblox");
  const inputUsuario = document.getElementById("input-usuario-roblox");
  const inputCodigo = document.getElementById("input-codigo-verificacao");

  const caixaDesafio = document.getElementById("caixa-desafio-bio");
  const codigoGeradoTexto = document.getElementById("codigo-gerado-texto");
  const desafioExpiracao = document.getElementById("desafio-expiracao");
  const desafioInstrucao = document.getElementById("desafio-instrucao");
  const btnCopiarCodigo = document.getElementById("btn-copiar-codigo");

  const btnGerarCodigo = document.getElementById("btn-gerar-codigo");
  const btnConectar = document.getElementById("btn-conectar-roblox");
  const btnLimpar = document.getElementById("btn-limpar-login");
  const btnEncerrarSessao = document.getElementById("btn-encerrar-sessao");
  const statusLogin = document.getElementById("status-login");

  const mediaEscuro = window.matchMedia("(prefers-color-scheme: dark)");
  let checouSessaoInicial = false;

  function sincronizarTema() {
    const temaSalvo = localStorage.getItem("qg_tema") || "sistema";
    const usarClaro =
      temaSalvo === "claro" ? true : temaSalvo === "escuro" ? false : !mediaEscuro.matches;
    document.body.classList.toggle("tema-claro", usarClaro);
    document.documentElement.setAttribute("data-tema", usarClaro ? "claro" : "escuro");
  }

  function definirStatus(mensagem, erro = false) {
    if (!statusLogin) return;
    statusLogin.textContent = mensagem || "";
    statusLogin.classList.toggle("erro", Boolean(erro && mensagem));
  }

  function mostrarDesafio(dados = {}) {
    if (!caixaDesafio) return;
    caixaDesafio.hidden = false;
    if (codigoGeradoTexto && dados.codigo) {
      codigoGeradoTexto.textContent = dados.codigo;
    }
    if (inputCodigo && dados.codigo) {
      inputCodigo.value = dados.codigo;
    }
    if (desafioInstrucao && dados.instrucao) {
      desafioInstrucao.textContent = dados.instrucao;
    }
    if (desafioExpiracao && dados.expira_em) {
      const segundosRestantes = Math.max(0, Math.floor(dados.expira_em - Date.now() / 1000));
      const minutos = Math.max(1, Math.ceil(segundosRestantes / 60));
      desafioExpiracao.textContent = `Expira em ~${minutos} min`;
    }
  }

  function atualizarBotaoSessaoAtiva(operador) {
    if (!btnEncerrarSessao) return;
    btnEncerrarSessao.hidden = !operador;
  }

  sincronizarTema();
  mediaEscuro.addEventListener("change", () => {
    if ((localStorage.getItem("qg_tema") || "sistema") === "sistema") {
      sincronizarTema();
    }
  });

  const paramsUrl = new URLSearchParams(window.location.search);
  const oauthErro = paramsUrl.get("oauth_erro");
  if (oauthErro) {
    definirStatus(oauthErro, true);
    window.history.replaceState({}, document.title, window.location.pathname);
  }

  if (!checouSessaoInicial) {
    checouSessaoInicial = true;
    fetch("/api/auth/sessao", { credentials: "same-origin", cache: "no-store" })
      .then((r) => r.json())
      .then((dados) => {
        if (dados && dados.ok && dados.autenticado && dados.operador) {
          localStorage.setItem("qg_operador_roblox", JSON.stringify(dados.operador));
          if (inputUsuario && !inputUsuario.value) {
            inputUsuario.value = dados.operador.username || "";
          }
          atualizarBotaoSessaoAtiva(dados.operador);
          definirStatus(
            `Sessão ativa: ${dados.operador.username} (${dados.operador.patente || "Conectado"}).`
          );
        } else {
          atualizarBotaoSessaoAtiva(null);
        }
      })
      .catch(() => {
        atualizarBotaoSessaoAtiva(null);
      });
  }

  if (btnCopiarCodigo) {
    btnCopiarCodigo.addEventListener("click", async () => {
      const codigo = (codigoGeradoTexto ? codigoGeradoTexto.textContent : "").trim();
      if (!codigo) return;
      try {
        await navigator.clipboard.writeText(codigo);
        definirStatus(`Código ${codigo} copiado. Cole na descrição do seu perfil no Roblox.`);
      } catch (_) {
        definirStatus(`Código: ${codigo} — selecione e copie para a descrição do perfil.`);
      }
    });
  }

  if (btnGerarCodigo) {
    btnGerarCodigo.addEventListener("click", async () => {
      const usuario = (inputUsuario ? inputUsuario.value : "").trim();
      if (!usuario) {
        definirStatus("Informe o nickname ou User ID do Roblox antes de gerar o código.", true);
        if (inputUsuario) inputUsuario.focus();
        return;
      }

      btnGerarCodigo.disabled = true;
      definirStatus("Consultando perfil no Roblox e gerando código...");

      try {
        const resp = await fetch("/api/auth/desafio", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ usuario }),
        });
        const dados = await resp.json().catch(() => ({}));

        if (!resp.ok || !dados.ok) {
          definirStatus(dados.erro || "Não foi possível gerar o código.", true);
          return;
        }

        if (inputUsuario && dados.username) {
          inputUsuario.value = dados.username;
        }
        mostrarDesafio(dados);
        definirStatus(
          `Código ${dados.codigo} gerado para ${dados.username}. Coloque na descrição do perfil e clique em Verificar e Entrar.`
        );
      } catch (err) {
        definirStatus(`Erro de conexão ao gerar código: ${err.message}`, true);
      } finally {
        btnGerarCodigo.disabled = false;
      }
    });
  }

  if (btnLimpar) {
    btnLimpar.addEventListener("click", () => {
      if (formLogin) formLogin.reset();
      if (caixaDesafio) caixaDesafio.hidden = true;
      definirStatus("");
      if (inputUsuario) inputUsuario.focus();
    });
  }

  if (btnEncerrarSessao) {
    btnEncerrarSessao.addEventListener("click", async () => {
      btnEncerrarSessao.disabled = true;
      try {
        await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
        localStorage.removeItem("qg_operador_roblox");
        atualizarBotaoSessaoAtiva(null);
        definirStatus("Sessão encerrada.");
      } catch (_) {
        definirStatus("Falha ao encerrar sessão.", true);
      } finally {
        btnEncerrarSessao.disabled = false;
      }
    });
  }

  if (formLogin) {
    formLogin.addEventListener("submit", async (e) => {
      e.preventDefault();

      const usuario = (inputUsuario ? inputUsuario.value : "").trim();
      const codigo = (
        (inputCodigo ? inputCodigo.value : "").trim() ||
        (codigoGeradoTexto && caixaDesafio && !caixaDesafio.hidden
          ? codigoGeradoTexto.textContent.trim()
          : "")
      ).trim();

      if (!usuario) {
        definirStatus("Informe o nickname ou User ID do Roblox.", true);
        if (inputUsuario) inputUsuario.focus();
        return;
      }

      if (btnConectar) btnConectar.disabled = true;
      definirStatus("Verificando código na descrição do perfil do Roblox...");

      try {
        const resp = await fetch("/api/auth/verificar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ usuario, codigo }),
        });

        const dados = await resp.json().catch(() => ({}));

        if (!resp.ok || !dados.ok || !dados.operador) {
          definirStatus(
            dados.erro || "Código não encontrado na descrição do perfil ou inválido.",
            true
          );
          return;
        }

        localStorage.setItem("qg_operador_roblox", JSON.stringify(dados.operador));
        atualizarBotaoSessaoAtiva(dados.operador);
        definirStatus(
          `Conta verificada: ${dados.operador.username}. Sessão salva, redirecionando...`
        );
        window.location.href = "index.html";
      } catch (err) {
        definirStatus(`Erro de conexão na verificação: ${err.message}`, true);
      } finally {
        if (btnConectar) btnConectar.disabled = false;
      }
    });
  }
});
