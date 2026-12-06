/* Comportamentos compartilhados: menu no celular, filtros pela URL, animações (mesma linguagem do portfólio) */
(function () {
  const reduz = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- Filtros pela URL (ex.: status.html?status=Em andamento) ----------
  // Lê os parâmetros da URL e aplica nos campos com o mesmo id; depois mantém a URL em dia conforme o usuário filtra.
  window.filtrosDaURL = function (ids) {
    const p = new URLSearchParams(location.search);
    ids.forEach(id => {
      const el = document.getElementById(id);
      if (!el || !p.has(id)) return;
      const v = p.get(id);
      if (el.tagName === "SELECT" && ![...el.options].some(o => o.value === v)) return;
      el.value = v;
    });
    const salvar = () => {
      const q = new URLSearchParams();
      ids.forEach(id => { const el = document.getElementById(id); if (el && el.value && el.value !== "*") q.set(id, el.value); });
      history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : ""));
    };
    ids.forEach(id => document.getElementById(id)?.addEventListener("input", salvar));
    return salvar;
  };

  // Muda filtros por código (usado pelos números clicáveis do topo) e avisa a página
  window.definirFiltros = function (valores, ids) {
    ids.forEach(id => { const el = document.getElementById(id); if (el) el.value = id in valores ? valores[id] : (el.id === "dia" ? "*" : ""); });
    document.getElementById(ids[0])?.dispatchEvent(new Event("input"));
    document.querySelector(".toolbar")?.scrollIntoView({ behavior: reduz ? "auto" : "smooth", block: "start" });
  };

  document.addEventListener("DOMContentLoaded", () => {
    // ---------- Menu do celular ----------
    const bar = document.querySelector("header .bar"), nav = bar?.querySelector("nav.tabs");
    if (bar && nav) {
      const b = document.createElement("button");
      b.className = "menu-btn"; b.type = "button"; b.setAttribute("aria-label", "Abrir menu"); b.setAttribute("aria-expanded", "false");
      b.innerHTML = "<span></span><span></span><span></span>";
      bar.appendChild(b);
      const alternar = abrir => {
        document.body.classList.toggle("menu-aberto", abrir);
        b.setAttribute("aria-expanded", String(abrir));
        b.setAttribute("aria-label", abrir ? "Fechar menu" : "Abrir menu");
      };
      b.addEventListener("click", () => alternar(!document.body.classList.contains("menu-aberto")));
      nav.addEventListener("click", e => { if (e.target.closest("a")) alternar(false); });
      document.addEventListener("keydown", e => { if (e.key === "Escape") alternar(false); });
      window.addEventListener("resize", () => { if (innerWidth > 800) alternar(false); });
    }

    // ---------- Cabeçalho ganha fundo ao rolar ----------
    const header = document.querySelector("header");
    const rolou = () => header?.classList.toggle("rolado", scrollY > 12);
    rolou(); addEventListener("scroll", rolou, { passive: true });

    // ---------- Fundo de rede com leve paralaxe ----------
    const redes = document.querySelectorAll(".network");
    if (redes.length && !reduz) addEventListener("scroll", () => redes.forEach(n => n.style.setProperty("--scroll-shift", scrollY * 0.18 + "px")), { passive: true });

    // ---------- Números contam do zero ----------
    document.querySelectorAll("[data-conta]").forEach(el => {
      const alvo = parseInt(el.textContent, 10);
      if (!alvo || reduz) return;
      const t0 = performance.now(), dur = 900;
      const passo = t => {
        const k = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - k, 3);
        el.textContent = Math.round(alvo * e);
        if (k < 1) requestAnimationFrame(passo);
      };
      el.textContent = "0"; requestAnimationFrame(passo);
    });

    // ---------- Texto digitando (home) ----------
    const dig = document.querySelector("[data-digita]");
    if (dig) {
      const frases = JSON.parse(dig.dataset.digita); let i = 0, j = 0, apagando = false;
      const alvo = dig.querySelector("b");
      const tick = () => {
        const f = frases[i];
        alvo.textContent = f.slice(0, j);
        if (!apagando && j === f.length) { apagando = true; return setTimeout(tick, 1800); }
        if (apagando && j === 0) { apagando = false; i = (i + 1) % frases.length; }
        j += apagando ? -1 : 1;
        setTimeout(tick, apagando ? 35 : 70);
      };
      if (reduz) alvo.textContent = frases[0]; else tick();
    }

    // ---------- Cartões aparecem ao rolar ----------
    if (reduz || !("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(es => es.forEach(e => {
      if (!e.isIntersecting) return;
      e.target.classList.add("visivel"); io.unobserve(e.target);
    }), { rootMargin: "0px 0px -6% 0px" });
    const observar = raiz => {
      let n = 0;
      raiz.querySelectorAll(".reveal:not(.visivel), .vaga:not(.visivel)").forEach(el => {
        el.classList.add("reveal");
        el.style.transitionDelay = (n++ % 6) * 60 + "ms";
        el.addEventListener("transitionend", () => { el.style.transitionDelay = ""; }, { once: true });
        io.observe(el);
      });
    };
    observar(document);
    document.querySelectorAll("#lista").forEach(l => new MutationObserver(() => observar(l)).observe(l, { childList: true }));
  });

  // ---------- Alerta: limite de resultados negativos nas candidaturas automáticas ----------
  // Pedido do Alexsander: se 20 candidaturas feitas pela automação (botão Candidatar) forem recusadas
  // encerradas sem retorno ou ficarem mais de 40 dias sem resposta, avisar que é hora de mudar a forma de mandar as candidaturas.
  const LIMITE = 20, DIAS = 40;
  function alertaNegativos() {
    const C = (window.STATUS_DADOS || {}).candidaturas || [];
    const auto = C.filter(c => c.automatica || /pela automa[cç][aã]o/i.test(c.etapa || ""));
    const dias = c => {
      const d = c.data_aprox || ((c.candidatura || "").match(/(\d{2})\/(\d{2})\/(\d{4})/) || []).slice(1).reverse().join("-");
      return d ? (Date.now() - new Date(d + "T12:00:00-03:00")) / 864e5 : 0;
    };
    const neg = auto.filter(c => ["Não avançou", "Encerrada sem retorno"].includes(c.status) ||
      (c.status === "Aguardando retorno" && dias(c) > DIAS));
    if (neg.length < LIMITE) return;
    try { if (sessionStorage.getItem("alertaNegativos") === String(neg.length)) return; } catch (e) {}
    const m = document.createElement("div");
    m.className = "modal"; m.setAttribute("role", "dialog"); m.setAttribute("aria-modal", "true");
    m.innerHTML = `<div class="caixa">
      <button type="button" class="fechar" aria-label="Fechar">×</button>
      <span class="rotulo">Alerta das candidaturas automáticas</span>
      <h3>Limite de resultados negativos atingido</h3>
      <p>${neg.length} das ${auto.length} candidaturas enviadas pela automação foram recusadas, encerradas sem retorno ou estão há mais de ${DIAS} dias sem resposta.
      Precisamos mudar a forma de mandar as candidaturas antes de continuar.</p>
      <a class="btn primary" href="status.html">Ver candidaturas</a></div>`;
    const fechar = () => { m.remove(); try { sessionStorage.setItem("alertaNegativos", String(neg.length)); } catch (e) {} };
    m.addEventListener("click", e => { if (e.target === m || e.target.closest(".fechar")) fechar(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape") fechar(); }, { once: true });
    document.body.appendChild(m);
  }
  // ---------- Pop-up: o que mudou nas candidaturas desde a última visita ----------
  // Pedido do Alexsander: ao entrar em Vagas ou Status, mostrar quais candidaturas mudaram de status (e as novas),
  // dizendo o que mudou. Clicar numa delas abre a candidatura na aba Status. Na primeira visita só guarda a foto atual.
  const CHAVE = "statusVisto";
  const esc2 = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const foto = C => Object.fromEntries(C.map(c => [c.empresa + "|" + c.titulo, [c.status || "", c.etapa || "", c.observacao || ""]]));
  function avisoMudancas() {
    if (!/(vagas|status)(\.html)?$/.test(location.pathname)) return;
    const C = (window.STATUS_DADOS || {}).candidaturas || [];
    if (!C.length) return;
    let antes = null;
    try { antes = JSON.parse(localStorage.getItem(CHAVE) || "null"); } catch (e) { return; }
    const agora = foto(C);
    const salvar = () => { try { localStorage.setItem(CHAVE, JSON.stringify(agora)); } catch (e) {} };
    // Primeira visita neste navegador: compara com a foto de 02/12 (dados/status_base.js), para mostrar o que mudou durante a pausa
    if (!antes && !window.STATUS_BASE && !avisoMudancas.tentou) {
      avisoMudancas.tentou = true;
      const b = document.createElement("script");
      b.src = "dados/status_base.js?v=1"; b.onload = b.onerror = avisoMudancas;
      return document.head.appendChild(b);
    }
    if (!antes) antes = window.STATUS_BASE || null;
    if (!antes) return salvar();
    const mud = [];
    C.forEach(c => {
      const k = c.empresa + "|" + c.titulo, a = antes[k], n = agora[k];
      if (!a) return mud.push({ c, txt: "Nova candidatura: " + esc2(c.status) + (c.etapa ? " · " + esc2(c.etapa) : "") });
      const t = [];
      if (a[0] !== n[0]) t.push("Status: <b>" + esc2(a[0]) + "</b> → <b>" + esc2(n[0]) + "</b>");
      if (a[1] !== n[1]) t.push("Etapa: " + esc2(n[1] || "—"));
      if (a[2] !== n[2] && n[2]) t.push("Observação: " + esc2(n[2]));
      if (t.length) mud.push({ c, txt: t.join("<br>") });
    });
    if (!mud.length) return salvar();
    const m = document.createElement("div");
    m.className = "modal"; m.setAttribute("role", "dialog"); m.setAttribute("aria-modal", "true");
    m.innerHTML = `<div class="caixa" style="width:min(560px,100%);max-height:85vh;overflow:auto">
      <button type="button" class="fechar" aria-label="Fechar">×</button>
      <span class="rotulo">Atualização das candidaturas</span>
      <h3>${mud.length === 1 ? "1 candidatura mudou" : mud.length + " candidaturas mudaram"}</h3>
      <p>Clique numa candidatura para ver na aba Status.</p>
      <div style="display:grid;gap:10px">${mud.map((x, i) => `<a class="plat" style="--c:#d7f510;display:block;font-weight:500" href="status.html?busca=${encodeURIComponent(x.c.titulo + " " + x.c.empresa)}" data-i="${i}">
        <b style="display:block;font-size:14px">${esc2(x.c.titulo)}</b><span style="color:var(--dim);font-size:12px">${esc2(x.c.empresa)}</span>
        <span style="display:block;margin-top:6px;font-size:12px;font-weight:400">${x.txt}</span></a>`).join("")}</div>
      <button type="button" class="btn primary" style="margin-top:18px" data-ok>Entendi</button></div>`;
    const fechar = () => { m.remove(); salvar(); };
    m.addEventListener("click", e => {
      const a = e.target.closest("a[data-i]");
      if (a) {
        salvar();
        if (/status(\.html)?$/.test(location.pathname) && document.getElementById("busca")) {
          e.preventDefault(); m.remove();
          const b = document.getElementById("busca"), st = document.getElementById("status"), pl = document.getElementById("plat");
          if (st) st.value = ""; if (pl) pl.value = "";
          b.value = mud[a.dataset.i].c.titulo + " " + mud[a.dataset.i].c.empresa;
          b.dispatchEvent(new Event("input"));
          document.getElementById("lista")?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
        return;
      }
      if (e.target === m || e.target.closest(".fechar") || e.target.closest("[data-ok]")) fechar();
    });
    document.addEventListener("keydown", e => { if (e.key === "Escape") fechar(); }, { once: true });
    document.body.appendChild(m);
  }
  const quandoPronto = () => { alertaNegativos(); avisoMudancas(); };
  document.addEventListener("DOMContentLoaded", () => {
    if (window.STATUS_DADOS) return quandoPronto();
    const s = document.createElement("script");
    s.src = "dados/status.js?v=" + Date.now(); s.onload = quandoPronto;
    document.head.appendChild(s);
  });
})();
