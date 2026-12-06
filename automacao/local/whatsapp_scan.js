// Lê (só leitura) as mensagens do grupo aberto no WhatsApp Web desde DESDE e devolve as que têm cara de vaga: [{d, tx}]
// Sobe a conversa aos poucos e clica em "Ler mais" nas mensagens longas. Nunca digita nem envia nada.
async (DESDE) => {
  const main = document.querySelector("#main");
  if (!main) return [];
  const sc = [...main.querySelectorAll("div")].filter(d => d.scrollHeight > d.clientHeight + 200 && /auto|scroll/.test(getComputedStyle(d).overflowY))
    .sort((a, b) => b.scrollHeight - a.scrollHeight)[0];
  const iso = s => { const m = (s || "").match(/(\d{2})\/(\d{2})\/(\d{4})/); return m ? m[3] + "-" + m[2] + "-" + m[1] : ""; };
  const sl = ms => new Promise(r => setTimeout(r, ms));
  const M = new Map();
  async function coleta() {
    let ult = "";
    for (const row of [...main.querySelectorAll("[data-id]")].filter(r => !r.parentElement.closest("[data-id]"))) {
      const id = row.getAttribute("data-id");
      const mais = [...row.querySelectorAll("[role=button],button,span")].find(e => /^Ler mais$/i.test((e.textContent || "").trim()));
      if (mais && /(vaga|oportunidade|requisitos|contrata)/i.test((row.textContent || "").normalize("NFKC"))) { mais.click(); await sl(400); }
      const pp = row.querySelector("[data-pre-plain-text]"); const h = pp ? pp.getAttribute("data-pre-plain-text") : "";
      const d = iso(h); if (d) ult = d;
      const old = M.get(id);
      const sel = [...row.querySelectorAll(".selectable-text")].map(e => e.textContent).join("\n");
      let tx = (sel || row.textContent || "").normalize("NFKC"); if (old && old.tx.length > tx.length) tx = old.tx;
      M.set(id, { d: d || (old && old.d) || ult, tx });
    }
  }
  if (sc) {
    for (let p = 0; p < 300; p++) {
      await coleta();
      const ds = [...M.values()].map(v => v.d).filter(Boolean).sort();
      if ((ds[0] || "9") < DESDE) break;
      sc.scrollTop = Math.max(0, sc.scrollTop - sc.clientHeight * 0.6); await sl(800);
      if (sc.scrollTop === 0) await sl(2500);
    }
  }
  await coleta();
  return [...M.values()].filter(x => x.d >= DESDE && x.tx.length > 150 &&
    /(vaga|oportunidade|contrata|hiring|requisitos|remot|home office|h[íi]brido|presencial|CLT|\bPJ\b)/i.test(x.tx));
}
