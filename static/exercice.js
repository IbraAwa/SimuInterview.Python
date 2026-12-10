(function () {
  "use strict";
  const idx = window.SIMU.index;
  const zone = document.getElementById("code");
  let editeur = null;

  // Éditeur : CodeMirror si disponible (CDN), sinon simple zone de texte avec tabulations.
  if (window.CodeMirror) {
    editeur = CodeMirror.fromTextArea(zone, {
      mode: "python", theme: "material-darker", lineNumbers: true, indentUnit: 4,
      tabSize: 4, indentWithTabs: false, matchBrackets: true, autofocus: true,
      extraKeys: {
        Tab: (cm) => cm.somethingSelected() ? cm.indentSelection("add") : cm.replaceSelection("    "),
        "Shift-Tab": (cm) => cm.indentSelection("subtract"),
      },
    });
  } else {
    zone.classList.add("zone-simple");
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        const d = zone.selectionStart;
        zone.setRangeText("    ", d, zone.selectionEnd, "end");
      }
    });
  }
  const lireCode = () => (editeur ? editeur.getValue() : zone.value);

  const etatSauvegarde = document.getElementById("etat-sauvegarde");
  const btnTester = document.getElementById("btn-tester");
  const btnValider = document.getElementById("btn-valider");
  const zoneResultats = document.getElementById("resultats-tests");
  const attente = document.getElementById("attente");
  let termine = false;

  async function appeler(action, corps) {
    const rep = await fetch(`/api/exercice/${idx}/${action}`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(corps),
    });
    const data = await rep.json().catch(() => ({}));
    if (rep.status === 409 && data.suivant) {
      termine = true;
      window.location.href = data.suivant;
    }
    return {ok: rep.ok, data};
  }

  // ---------- Chrono ----------
  const chrono = document.getElementById("chrono");
  let fin = Date.now() + Number(chrono.dataset.restant) * 1000;
  function majChrono() {
    const s = Math.max(0, Math.round((fin - Date.now()) / 1000));
    chrono.textContent = String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
    chrono.classList.toggle("alerte-temps", s <= 60);
    if (s === 0 && !termine) valider(true);
  }
  setInterval(majChrono, 500);
  majChrono();

  // ---------- Sauvegarde automatique ----------
  let dernierEnvoye = lireCode();
  async function sauvegarder() {
    if (termine) return;
    const code = lireCode();
    if (code === dernierEnvoye) return;
    const r = await appeler("sauvegarder", {code});
    if (r.ok) {
      dernierEnvoye = code;
      etatSauvegarde.textContent = "Sauvegardé " + new Date().toLocaleTimeString("fr-BE", {hour: "2-digit", minute: "2-digit", second: "2-digit"});
      if (typeof r.data.restant === "number") fin = Date.now() + r.data.restant * 1000;
    }
  }
  setInterval(sauvegarder, 10000);

  // ---------- Tester ----------
  const echapper = (t) => String(t).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));

  btnTester.addEventListener("click", async () => {
    btnTester.disabled = true;
    zoneResultats.innerHTML = '<p class="petit">Exécution…</p>';
    const r = await appeler("tester", {code: lireCode()});
    if (!r.ok) {
      zoneResultats.innerHTML = `<p class="ko">${echapper(r.data.erreur || "Erreur inconnue.")}</p>`;
      return;
    }
    dernierEnvoye = lireCode();
    document.getElementById("lancements").textContent = r.data.lancements_restants;
    btnTester.disabled = r.data.lancements_restants <= 0;
    const tests = r.data.tests;
    const nbOk = tests.filter((t) => t.ok).length;
    let h = `<div class="score-tests ${nbOk === tests.length ? "ok" : "ko"}">${nbOk}/${tests.length} exemples réussis</div>`;
    if (r.data.erreur) h += `<pre class="erreur">${echapper(r.data.erreur)}</pre>`;
    else {
      for (const t of tests) {
        h += `<div class="test ${t.ok ? "ok" : "ko"}"><div class="test-titre">${t.ok ? "✓" : "✗"} <code>${echapper(t.appel)}</code></div>`;
        if (!t.ok) {
          h += `<div class="test-detail">Attendu : <code>${echapper(t.attendu)}</code>`;
          if (t.obtenu !== null) h += `<br>Obtenu : <code>${echapper(t.obtenu)}</code>`;
          h += "</div>";
          if (t.erreur) h += `<pre class="erreur">${echapper(t.erreur)}</pre>`;
        }
        if (t.sortie) h += `<pre class="sortie">print → ${echapper(t.sortie)}</pre>`;
        h += "</div>";
      }
    }
    if (r.data.lancements_restants <= 0) h += '<p class="petit">Plus de lancements de test : relis ton code puis valide.</p>';
    zoneResultats.innerHTML = h;
  });

  // ---------- Valider ----------
  const modale = document.getElementById("modale");
  btnValider.addEventListener("click", () => modale.classList.remove("cache"));
  document.getElementById("modale-annuler").addEventListener("click", () => modale.classList.add("cache"));
  document.getElementById("modale-ok").addEventListener("click", () => valider(false));

  async function valider(auto) {
    if (termine) return;
    termine = true;
    modale.classList.add("cache");
    document.getElementById("attente-texte").textContent = auto
      ? "⏰ Temps écoulé ! Validation de ton code…"
      : "Validation : lancement des 10 tests cachés…";
    attente.classList.remove("cache");
    const r = await appeler("valider", {code: lireCode(), auto});
    if (r.data && r.data.suivant) window.location.href = r.data.suivant;
    else window.location.reload();
  }

  // Sauvegarde le code si on recharge ou quitte la page
  window.addEventListener("beforeunload", (e) => {
    if (!termine && lireCode() !== dernierEnvoye) {
      navigator.sendBeacon && navigator.sendBeacon(`/api/exercice/${idx}/sauvegarder`,
        new Blob([JSON.stringify({code: lireCode()})], {type: "application/json"}));
    }
  });
})();
