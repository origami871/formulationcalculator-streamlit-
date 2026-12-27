/* Shared by the three interactive pages (studio.html, bench.html and model.html):
     1. small helpers            4. the texture model
     2. the link to Streamlit    5. pieces to draw: ingredient rows, tips, the bottle, the cream, texture scales
     3. ingredients and theory
   Python writes the data into the page before this script runs (formulator/interactive.py). */
window.FX = (function () {
  "use strict";

  // ============================================================ 1. small helpers
  const $ = (s, r = document) => r.querySelector(s),
    $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = s =>
    String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  const sum = list => list.reduce((t, i) => t + i.pct, 0);
  const two = n => Math.round(n * 100) / 100;
  const fmt = n =>
    n == null ? "–" : (Math.abs(n) < 0.01 && n !== 0 ? n.toFixed(4) : n.toFixed(2)).replace(/\.?0+$/, "");
  const phText = ph => (ph[0] === ph[1] ? fmt(ph[0]) : `${fmt(ph[0])}–${fmt(ph[1])}`);
  const names = list => list.map(i => i.short.replace(/\.$/, "")).join(", ");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ============================================================ 2. the link to Streamlit
  // Outgoing: the page types a small JSON message into a hidden Streamlit text box.
  // Incoming: Streamlit writes its reply into a hidden element, which the page reads again whenever it changes.
  function bridge(page) {
    const b = {on: false, data: null, raw: null, reads: 0, onUpdate: () => {}};
    const host = () => {
      try {
        return window.parent !== window ? window.parent : null;
      } catch (e) {
        return null;
      }
    };
    const inbox = () => {
      try {
        return host().document.querySelector(`input[aria-label="${page}-inbox"]`);
      } catch (e) {
        return null;
      }
    };
    b.framed = () => !!host();
    b.read = () => {
      let el = null;
      try {
        el = host().document.getElementById(page + "-outbox");
      } catch (e) {}
      b.on = !!(el && inbox());
      const raw = el ? el.textContent.trim() : null;
      if (raw === b.raw) return;
      b.raw = raw;
      try {
        b.data = raw ? JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(raw), c => c.charCodeAt(0)))) : null;
      } catch (e) {
        return;
      }
      b.onUpdate(b.data, b.reads++ === 0);
    };
    b.send = (type, payload) => {
      const el = inbox(),
        w = host();
      if (!el) return false;
      const value = JSON.stringify({id: Date.now() + "-" + Math.random().toString(36).slice(2, 8), type, ...payload});
      Object.getOwnPropertyDescriptor(w.HTMLInputElement.prototype, "value").set.call(el, value);
      el.dispatchEvent(new w.Event("input", {bubbles: true}));
      // Streamlit takes a text box's value when Enter is pressed or the box loses focus
      for (const name of ["keydown", "keypress", "keyup"])
        el.dispatchEvent(
          new w.KeyboardEvent(name, {key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true}),
        );
      el.dispatchEvent(new w.FocusEvent("focusout", {bubbles: true}));
      return true;
    };
    b.start = () => {
      b.read();
      setInterval(b.read, 400);
      try {
        const w = host();
        if (w)
          new w.MutationObserver(b.read).observe(w.document.body, {
            childList: true,
            subtree: true,
            characterData: true,
          });
      } catch (e) {}
    };
    // wait a moment for Streamlit to draw its reply, so the page can start from the saved formulas
    b.ready = async () => {
      for (let n = 0; n < 25 && b.framed(); n++) {
        b.read();
        if (b.data) break;
        await new Promise(r => setTimeout(r, 80));
      }
      return b.data;
    };
    // open another page by pressing its link in Streamlit's menu, which keeps the visit's formulas
    b.go = path => {
      try {
        const a = [...host().document.querySelectorAll("header a[href], [data-testid='stSidebarNav'] a[href]")].find(
          x => new URL(x.href).pathname.replace(/\/$/, "").endsWith("/" + path),
        );
        if (a) {
          a.click();
          return true;
        }
      } catch (e) {}
      return false;
    };
    return b;
  }

  // ============================================================ 3. ingredients and formulation theory
  const DATA = window.__DATA__;
  const ZONES = {oil: "Oil phase", water: "Water phase", cool: "Cool-down"};
  const PALETTE = {
    // golds for oil, blues for water, corals for what is added when the batch has cooled
    oil: ["#FFE3A3", "#FBD06E", "#F5BB47", "#FFEFCB", "#EDA938", "#FFDC8C", "#F2C878", "#E39A2E"],
    water: ["#7CC0F8", "#4DA3EE", "#A6D6FB", "#2E86DC"],
    cool: ["#F58F82", "#FAB6AB", "#EC7364", "#FCD0C8"],
  };
  const list = text =>
    (text || "")
      .split(";")
      .map(s => s.trim())
      .filter(Boolean);
  const INGS = DATA.ingredients.map(r => ({
    ...r,
    products: list(r.products),
    roles: list(r.roles || r.cat),
    zone:
      ["Preservative", "pH adjuster"].includes(r.cat) || r.phase === "Cool-down"
        ? "cool"
        : r.phase === "Oil"
          ? "oil"
          : "water",
  }));
  INGS.forEach(i => {
    const peers = INGS.filter(x => x.zone === i.zone),
      shades = PALETTE[i.zone];
    i.color = shades[peers.indexOf(i) % shades.length];
  });
  const ING = Object.fromEntries(INGS.map(i => [i.id, i]));
  const ROLES = [...new Set(INGS.filter(i => i.id !== "aqua").flatMap(i => i.roles))];
  const isOil = i => i.phase === "Oil" && i.cat !== "Emulsifier";

  // a formula as a list: water first (whatever is left to 100%), then the ingredients in file order
  const itemsOf = a => [
    {...ING.aqua, pct: 100 - Object.values(a).reduce((t, p) => t + p, 0)},
    ...INGS.filter(i => a[i.id] != null).map(i => ({...i, pct: a[i.id]})),
  ];
  const allowed = (id, ptype) =>
    !DATA.regulations.some(
      r => r.ingredient === id && r.rule === "prohibited" && ["Both", ptype].includes(r.applies_to),
    );

  // Stability theory: each "high" check costs 20 points and each "warn" costs 7. analyse() in formulator/formulas.py holds the
  // same rules: change a rule in both places. ph is [low, high], or null to leave the pH checks out. rules adds the legal rules on file.
  function analyse(it, ptype, ph, rules = false) {
    const checks = [],
      add = (l, t, d) => checks.push({l, t, d});
    if (it.length === 1)
      return {
        checks: [{l: "info", t: "Only water so far", d: "Add ingredients to see the stability checks."}],
        score: null,
      };
    const w = it[0].pct,
      oils = it.filter(isOil),
      emuls = it.filter(i => i.cat === "Emulsifier"),
      pres = it.filter(i => i.cat === "Preservative");
    const oilT = sum(oils),
      emT = sum(emuls),
      fatT = sum(it.filter(i => i.cat === "Fatty alcohol")),
      has = id => it.some(i => i.id === id);
    if (w < 0) add("high", "Over 100%", `Non-water ingredients add up to ${fmt(100 - w)}%. Reduce some amounts.`);
    else if (w < 50)
      add(
        "warn",
        "Low water content",
        `Water is only ${fmt(w)}%. Very low water can make an O/W emulsion too thick or flip it to W/O.`,
      );
    else add("ok", "Total = 100%", `Water q.s. to ${fmt(w)}%.`);
    it.slice(1).forEach(i => {
      if (i.qs || i.min == null) return;
      if (i.pct > i.max)
        add("high", `${i.short} above usual maximum`, `${fmt(i.pct)}% is above the usual ${fmt(i.max)}%.`);
      else if (i.pct < i.min)
        add(
          "warn",
          `${i.short} below usual level`,
          `${fmt(i.pct)}% may be too little to work (usual ${fmt(i.min)}–${fmt(i.max)}%).`,
        );
    });
    if (oilT > 0 && !emuls.length) add("high", "No emulsifier", "Oil and water will separate. Add an emulsifier.");
    else if (oilT > 0) {
      const r = emT / oilT,
        text = `Emulsifier is ${(r * 100).toFixed(0)}% of the oil phase (rule of thumb: about 15–30%).`;
      if (r < 0.1) add("high", "Too little emulsifier for the oil load", text);
      else if (r < 0.15) add("warn", "Emulsifier on the low side", text);
      else if (r > 0.4) add("warn", "Excess emulsifier", text + " Too much can feel soapy or tacky.");
      else add("ok", "Emulsifier amount OK", text);
    }
    const oilsKnown = oils.filter(i => i.rhlb != null && i.pct > 0),
      emsKnown = emuls.filter(i => i.hlb != null && i.pct > 0);
    const unknown = [
      ...oils.filter(i => i.rhlb == null && i.pct > 0),
      ...emuls.filter(i => i.hlb == null && i.pct > 0),
    ];
    if (oilsKnown.length && emsKnown.length) {
      const need = oilsKnown.reduce((t, i) => t + i.rhlb * i.pct, 0) / sum(oilsKnown),
        given = emsKnown.reduce((t, i) => t + i.hlb * i.pct, 0) / sum(emsKnown),
        gap = Math.abs(need - given);
      add(
        gap <= 1.5 ? "ok" : gap <= 3 ? "warn" : "high",
        gap <= 1.5 ? "HLB matched" : gap <= 3 ? "HLB slightly off" : "HLB mismatch",
        `Oil phase needs HLB ≈ ${need.toFixed(1)}; the emulsifier blend gives ≈ ${given.toFixed(1)}. Indicative only.`,
      );
    }
    if (unknown.length)
      add(
        "info",
        "Missing HLB data",
        `${unknown.map(i => i.short).join(", ")} left out of the HLB calculation. Add the value from the supplier TDS.`,
      );
    if (oilT > 0) {
      const size = `Oil phase ${fmt(oilT)}%`;
      if (oilT < 5) add("warn", "Very light oil phase", `${size}: likely a thin, watery lotion.`);
      else if (oilT > 40) add("high", "Oil phase very high", `${size} is hard to keep stable as O/W.`);
      else if (oilT > 30) add("warn", "Rich oil phase", `${size}: needs a strong emulsifier system.`);
      else add("ok", "Oil phase in lotion range", `${size} (typical 10–30%).`);
    }
    if (oilT > 0 && fatT === 0)
      add(
        "warn",
        "No fatty alcohol",
        "Without a thickener such as cetearyl alcohol the lotion stays thin and droplets can cream over time.",
      );
    else if (fatT > 7)
      add("warn", "High fatty alcohol", `${fmt(fatT)}% may feel waxy and keep thickening during storage.`);
    if (has("cetstear") && has("cetearyl"))
      add(
        "warn",
        "Duplicate ingredient",
        "Cetyl/Stearyl Alcohol and Cetearyl Alcohol are the same material. Keep only one.",
      );
    it.forEach(i => {
      if (i.id === "shea" && i.pct > 5)
        add(
          "warn",
          "Graininess risk",
          `Shea butter at ${fmt(i.pct)}% can form crystals. Cool the batch quickly while stirring.`,
        );
    });
    const unsaturated = it.filter(i => i.unsaturated && i.pct > 0);
    if (unsaturated.length && !it.some(i => i.cat === "Antioxidant"))
      add(
        "warn",
        "Rancidity risk",
        `${unsaturated.map(i => i.short).join(" and ")} can oxidise. Add an antioxidant such as tocopherol (0.1–0.5%).`,
      );
    else if (unsaturated.length)
      add("ok", "Oils protected from rancidity", "An antioxidant is present alongside the unsaturated oils.");
    if (!pres.length)
      add("high", "No preservative", "Any water-based product will grow microbes. Add a preservative system.");
    if (has("mit") && pres.length === 1)
      add(
        "warn",
        "Weak against yeast and mould",
        "MIT alone has poor antifungal activity. A second preservative is usually needed.",
      );
    if (has("tapioca") && pres.length)
      add("info", "Starch raises microbial load", "Check preservative efficacy with a challenge test.");
    if (ph)
      it.forEach(i => {
        if (i.ph_min == null) return;
        const works = `${i.short} works best at pH ${fmt(i.ph_min)}–${fmt(i.ph_max)}`;
        if (ph[1] < i.ph_min || ph[0] > i.ph_max)
          add("warn", `pH outside ${i.short} range`, `Target pH ${phText(ph)}; ${works}.`);
        else if (ph[0] < i.ph_min || ph[1] > i.ph_max)
          add(
            "info",
            `Keep the pH inside the ${i.short} range`,
            `${works}, which covers only part of your target pH ${phText(ph)}.`,
          );
      });
    if (has("naoh") && !it.some(i => i.cat === "Acid / polymer"))
      add(
        "info",
        "NaOH may not be needed",
        "Nothing acidic is in the formula yet. Add NaOH only if the measured pH is below target.",
      );
    const charges = new Set(it.map(i => i.charge));
    if (charges.has("anionic") && charges.has("cationic"))
      add("high", "Charge incompatibility", "Anionic and cationic ingredients can react and destabilise the emulsion.");
    const count = l => checks.filter(c => c.l === l).length,
      score = w < 0 ? 0 : Math.max(0, 100 - 20 * count("high") - 7 * count("warn"));
    if (rules) {
      // shown, but not part of the stability score
      const hits = {};
      DATA.regulations.forEach(r => {
        const i = it.find(x => x.id === r.ingredient && x.pct > 0);
        if (!i || !["Both", ptype].includes(r.applies_to)) return;
        const bad =
          r.rule === "prohibited"
            ? `${i.short} is not allowed in ${ptype.toLowerCase()} products`
            : r.rule === "max_pct" && i.pct > r.limit
              ? `${i.short} is above the legal limit of ${fmt(r.limit)}%`
              : null;
        if (bad) (hits[bad] = hits[bad] || []).push(r.country);
      });
      Object.entries(hits).forEach(([t, places]) =>
        checks.push({l: "high", rule: true, t, d: `Rule on file for ${[...new Set(places)].join(", ")}.`}),
      );
    }
    return {checks, score};
  }
  const riskWord = score =>
    score == null ? "Stability" : score >= 80 ? "Low predicted risk" : score >= 55 ? "Moderate risk" : "High risk";
  const riskColour = score => (score >= 80 ? "var(--ok)" : score >= 55 ? "var(--warn)" : "var(--high)");
  const checkHTML = c => `<li class="${c.l}"><b>${esc(c.t)}</b>${esc(c.d)}</li>`;
  // problems first, worst on top; passed checks apart
  function sortChecks(checks) {
    const rank = {high: 0, warn: 1, info: 2};
    return {
      bad: checks.filter(c => c.l !== "ok").sort((a, b) => rank[a.l] - rank[b.l]),
      ok: checks.filter(c => c.l === "ok"),
    };
  }
  // the pH range in which every ingredient works, or null when none of them sets one
  function phWindow(it) {
    const set = it.filter(i => i.ph_min != null && i.pct > 0);
    return set.length ? [Math.max(...set.map(i => i.ph_min)), Math.min(...set.map(i => i.ph_max))] : null;
  }
  const phWindowText = win =>
    !win
      ? ""
      : win[0] <= win[1]
        ? `Ingredients work at pH ${fmt(win[0])}–${fmt(win[1])}`
        : "No pH suits every ingredient";

  // emulsifier: about 22% of the oil phase, split to match the oils' HLB when there are two
  function emulsifierLevels(a) {
    const ids = Object.keys(a),
      oils = ids.filter(i => isOil(ING[i])),
      ems = ids.filter(i => ING[i].cat === "Emulsifier");
    const total = xs => xs.reduce((t, i) => t + a[i], 0),
      known = oils.filter(i => ING[i].rhlb != null);
    let share = Object.fromEntries(ems.map(i => [i, 1 / ems.length]));
    if (ems.length === 2 && total(known) > 0) {
      const [x, y] = ems.map(i => ING[i]);
      if (x.hlb != null && y.hlb != null && x.hlb !== y.hlb) {
        const need = known.reduce((t, i) => t + ING[i].rhlb * a[i], 0) / total(known),
          s = clamp((need - y.hlb) / (x.hlb - y.hlb), 0.3, 0.7);
        share = {[x.id]: s, [y.id]: 1 - s};
      }
    }
    ems.forEach(i => {
      a[i] = Math.round(clamp(share[i] * 0.22 * total(oils), ING[i].min, ING[i].max) * 10) / 10;
    });
  }
  // add what a basic O/W emulsion is missing, and take out what cannot stay
  function complete(a, ptype) {
    const ids = Object.keys(a),
      cats = new Set(ids.map(i => ING[i].cat)),
      added = [],
      removed = [];
    const want = id => {
      if (ING[id] && a[id] == null && !added.includes(id)) added.push(id);
    };
    if (!cats.has("Humectant")) want("glycerin");
    if (!cats.has("Emollient") && !cats.has("Butter")) ["coco", "cct", "almond"].forEach(want);
    if (!cats.has("Fatty alcohol")) want("cetearyl");
    if (!cats.has("Emulsifier")) ["sucro", "sepigel"].forEach(want); // as in the published creams, so the texture can be predicted
    if (ptype === "Rinse-off" && !cats.has("Preservative")) want("mit");
    if (ptype === "Leave-on" && a.mit != null) removed.push("mit");
    if (ptype === "Leave-on" && !ids.some(i => ING[i].cat === "Preservative" && i !== "mit")) want("pheno");
    if (!cats.has("Antioxidant") && [...ids, ...added].some(i => ING[i].unsaturated)) want("toco");
    if (a.cetstear != null && a.cetearyl != null) removed.push("cetstear");
    added.forEach(i => {
      a[i] = ING[i].typ ?? 1;
    });
    removed.forEach(i => {
      delete a[i];
    });
    if (added.some(i => ING[i].cat === "Emulsifier")) emulsifierLevels(a);
    return changeText(added, removed);
  }
  // First draft: fill the gaps and set typical levels, with the oil phase at most 25% and the emulsifier matched to it.
  // When the published creams had all of its ingredients, it becomes the nearest recipe that was tested.
  function suggest(a, ptype) {
    const change = complete(a, ptype),
      ids = Object.keys(a);
    ids.forEach(i => {
      a[i] = ING[i].typ ?? 1;
    });
    const total = xs => xs.reduce((t, i) => t + a[i], 0),
      oils = ids.filter(i => isOil(ING[i])),
      over = total(oils) - 25;
    if (over > 0) {
      // many oils: trim the emollients and butters, not the fatty alcohol
      const soft = oils.filter(i => ["Emollient", "Butter"].includes(ING[i].cat)),
        scale = Math.max(0, total(soft) - over) / total(soft);
      soft.forEach(i => {
        a[i] = Math.round(Math.max(ING[i].min, ING[i].typ * scale) * 10) / 10;
      });
    }
    emulsifierLevels(a);
    if (!readTexture(itemsOf(a)).fresh.length) {
      MODEL.inputs
        .filter(x => x.id && (x.low > 0 || a[x.id] != null))
        .forEach(x => {
          a[x.id] = two(Math.max((x.low + x.high) / 2, Math.min(ING[x.id].min, x.high)));
        });
      matchTested(a);
    }
    return change;
  }
  const changeText = (added, removed) =>
    [
      added.length ? `Added ${names(added.map(i => ING[i]))}.` : "",
      removed.length ? `Removed ${names(removed.map(i => ING[i]))}.` : "",
    ]
      .filter(Boolean)
      .join(" ");

  // ============================================================ 4. the texture model (formulator/texture_model.py holds the original)
  const MODEL = DATA.model;
  MODEL.outputs.forEach(o => {
    // where the measured creams sit, softest first
    o.creams = MODEL.creams.map(c => ({name: c.formula, value: c[o.key]})).sort((a, b) => a.value - b.value);
  });
  const predict = recipe => MODEL.outputs.map(o => o.start + o.effects.reduce((t, e, n) => t + e * recipe[n], 0));
  // What the model says about a formula. state: "tested", "guide" (an ingredient is new to it) or "outside" (no prediction).
  function readTexture(it) {
    const recipe = MODEL.inputs.map(x => two(x.id ? sum(it.filter(i => i.id === x.id)) : sum(it.filter(isOil))));
    const outside = MODEL.inputs.map((x, n) => ({...x, pct: recipe[n]})).filter(x => x.pct < x.low || x.pct > x.high);
    const fresh = it.filter(i => i.pct > 0 && !MODEL.inPaper.includes(i.id) && !MODEL.smallAdditions.includes(i.cat));
    return {
      recipe,
      outside,
      fresh,
      state: outside.length ? "outside" : fresh.length ? "guide" : "tested",
      values: outside.length ? null : predict(recipe),
    };
  }
  // Soft, medium or firm: the range of firmness that the paper measured, split into three equal parts.
  function firmWord(firmness) {
    const c = MODEL.outputs[0].creams,
      low = c[0].value,
      third = (c[c.length - 1].value - low) / 3;
    return firmness < low + third ? "Soft" : firmness < low + 2 * third ? "Medium" : "Firm";
  }
  // Where a firmness stands among the measured creams, in words.
  function firmRank(firmness) {
    const all = MODEL.creams.length,
      softer = MODEL.outputs[0].creams.filter(c => c.value < firmness).length;
    if (!softer) return "As soft as the softest tested cream.";
    if (softer === all) return "As firm as the firmest tested cream.";
    return softer * 2 < all
      ? `Softer than ${all - softer} of the ${all} tested creams.`
      : `Firmer than ${softer} of the ${all} tested creams.`;
  }
  // 0 for the softest end of a scale and 1 for the firmest
  const place = (o, value) => clamp((value - o.low) / (o.high - o.low), 0, 1);
  const reading = (o, value) =>
    o.unit === "g" ? Math.round(value).toLocaleString("en-US") : value.toFixed(o.high < 10 ? 2 : 1);
  // Move a formula to the nearest recipe the paper tested. Other emulsifiers and thickeners come out, because the creams had none.
  function matchTested(a) {
    itemsOf(a)
      .filter(i => ["Emulsifier", "Thickener / sensory"].includes(i.cat) && !MODEL.inPaper.includes(i.id))
      .forEach(i => {
        delete a[i.id];
      });
    MODEL.inputs.forEach(x => {
      if (!x.id) return setOils(a, x.low, x.high);
      const v = clamp(a[x.id] || 0, x.low, x.high);
      if (v > 0) a[x.id] = v;
      else delete a[x.id];
    });
  }
  // Bring the oil phase to between low and high %. The emollients and butters change and the fatty alcohol stays, if it can.
  function setOils(a, low, high) {
    const oils = () => Object.keys(a).filter(i => isOil(ING[i])),
      total = ids => ids.reduce((t, i) => t + a[i], 0),
      goal = clamp(total(oils()), low, high);
    if (two(total(oils())) === two(goal)) return;
    const soft = () => oils().filter(i => ["Emollient", "Butter"].includes(ING[i].cat)),
      firm = total(oils()) - total(soft());
    // when their usual maximum is too low to get there, light oils from the paper join in
    for (const i of ["coco", "cct", "almond"])
      if (a[i] == null && firm + soft().reduce((t, x) => t + ING[x].max, 0) < goal) a[i] = ING[i].typ;
    let open = firm < goal ? soft() : oils(),
      left = goal - (firm < goal ? firm : 0);
    if (!total(open))
      open.forEach(i => {
        a[i] = ING[i].typ;
      });
    while (open.length) {
      // share out what is left in the same proportions, none above its usual maximum
      const scale = left / total(open),
        full = open.filter(i => a[i] * scale > ING[i].max);
      if (!full.length || full.length === open.length) {
        open.forEach(i => {
          a[i] = Math.round(a[i] * scale * 10) / 10;
        });
        break;
      }
      full.forEach(i => {
        a[i] = ING[i].max;
        left -= a[i];
      });
      open = open.filter(i => !full.includes(i));
    }
    const last = open.reduce((x, y) => (a[x] > a[y] ? x : y)); // rounding: the total has to be exact
    a[last] = Math.round((a[last] + goal - total(oils())) * 1e4) / 1e4;
  }

  // ============================================================ 5. pieces to draw
  const sw = i => `<span class="sw" style="background:${i.color}"></span>`;
  const stepFor = i => (i.max != null && i.max < 0.01 ? 0.0001 : i.max != null && i.max <= 1 ? 0.05 : 0.1);
  const sliderMax = i => (i.max == null ? 10 : i.max < 0.01 || i.max <= 1 ? i.max * 2 : Math.ceil(i.max * 1.5));

  // The rows of a formula, one block for each phase. where is "the bottle" or "formula A". Water is the row that fills up to 100%.
  function phasesHTML(it, where, empty) {
    const row = i => {
      if (i.id === "aqua")
        return `<div class="row" data-id="aqua">${sw(i)}<div class="nm"><b>Water</b><small>fills up to 100%</small></div><div class="qs">q.s. <b data-water></b></div></div>`;
      const top = sliderMax(i),
        at = v => (v == null ? 0 : (v / top) * 100);
      return `<div class="row" data-id="${i.id}">${sw(i)}<div class="nm"><b title="${esc(i.short)}">${esc(i.short)}</b><small>usual ${fmt(i.min)}–${fmt(i.max)}%</small></div>
      <input type="range" min="0" max="${top}" step="${stepFor(i)}" value="${i.pct}" style="--a:${at(i.min)}%;--b:${at(i.max)}%" aria-label="${esc(i.short)} amount in ${where}">
      <label class="num"><input type="number" min="0" max="100" step="${stepFor(i)}" value="${fmt(i.pct)}" aria-label="${esc(i.short)} percent in ${where}">%</label>
      <button class="rm" type="button" aria-label="Remove ${esc(i.short)} from ${where}">×</button></div>`;
    };
    return Object.entries(ZONES)
      .map(
        ([z, label]) =>
          `<div class="zone" data-z="${z}"><header>${label}<span data-total="${z}"></span></header>${
            it
              .filter(i => i.zone === z)
              .map(row)
              .join("") || `<div class="none">${empty}</div>`
          }</div>`,
      )
      .join("");
  }
  // on: {set(id, pct), remove(id), hover(id or null)}
  function wireRows(root, on) {
    $$(".row", root).forEach(r => {
      const id = r.dataset.id;
      r.addEventListener("pointerenter", () => on.hover(id));
      r.addEventListener("pointerleave", () => on.hover(null));
      if (id === "aqua") return;
      const range = $("input[type=range]", r),
        number = $("input[type=number]", r);
      const set = (v, from) => {
        v = clamp(Number(v) || 0, 0, 100);
        if (from !== range) range.value = v;
        if (from !== number) number.value = fmt(v);
        on.set(id, Math.round(v * 1e4) / 1e4);
      };
      range.addEventListener("input", () => set(range.value, range));
      number.addEventListener("input", () => set(number.value, number));
      $(".rm", r).addEventListener("click", () => on.remove(id));
    });
  }
  function markRows(root, it) {
    for (const z of Object.keys(ZONES))
      $(`[data-total="${z}"]`, root).textContent =
        fmt(it.filter(i => i.zone === z).reduce((t, i) => t + Math.max(0, i.pct), 0)) + "%";
    $("[data-water]", root).textContent = fmt(it[0].pct) + "%";
    $$(".row", root).forEach(r => {
      const i = it.find(x => x.id === r.dataset.id);
      r.classList.toggle("off", !!i && i.id !== "aqua" && !i.qs && i.min != null && (i.pct > i.max || i.pct < i.min));
    });
  }
  function flash(root, id) {
    const r = $(`.row[data-id="${id}"]`, root);
    if (r) {
      r.classList.add("flash");
      setTimeout(() => r.classList.remove("flash"), 1000);
    }
  }

  // a tip that follows the cursor
  const tip = {
    show(html, e) {
      const t = $("#tip");
      t.innerHTML = html;
      t.classList.add("on");
      tip.move(e);
    },
    move(e) {
      const t = $("#tip"),
        w = t.offsetWidth;
      t.style.left = (e.clientX + 18 + w > innerWidth ? e.clientX - w - 18 : e.clientX + 18) + "px";
      t.style.top = clamp(e.clientY + 14, 8, innerHeight - t.offsetHeight - 8) + "px";
    },
    hide() {
      $("#tip").classList.remove("on");
    },
    on(el, html) {
      el.addEventListener("pointerenter", e => {
        if (e.pointerType === "mouse" && !document.body.classList.contains("dragging")) tip.show(html(), e);
      });
      el.addEventListener("pointermove", e => {
        if ($("#tip").classList.contains("on")) tip.move(e);
      });
      el.addEventListener("pointerleave", tip.hide);
    },
  };
  const ingredientTip = (i, pct, extra = "") =>
    `<b>${esc(i.short)}${pct != null ? ` ${fmt(pct)}%` : ""}</b>${esc(i.func)}. ${ZONES[i.zone]}${i.min != null ? `, usual ${fmt(i.min)}–${fmt(i.max)}%` : ""}.${extra}`;

  // Pick something up and drop it (mouse, pen or touch). on: {start, move(e), drop(e, moved)}
  function drag(e, i, source, on) {
    if (e.button > 0) return;
    const sx = e.clientX,
      sy = e.clientY;
    let ghost = null;
    try {
      source.setPointerCapture(e.pointerId);
    } catch (err) {}
    const move = ev => {
      if (!ghost && Math.hypot(ev.clientX - sx, ev.clientY - sy) > 6) {
        ghost = document.createElement("div");
        ghost.className = "chip ghost";
        ghost.innerHTML = sw(i) + esc(i.short);
        document.body.appendChild(ghost);
        document.body.classList.add("dragging");
        tip.hide();
        on.start();
      }
      if (ghost) {
        ghost.style.transform = `translate(${ev.clientX + 14}px,${ev.clientY - 18}px)`;
        on.move(ev);
      }
    };
    const up = ev => {
      source.removeEventListener("pointermove", move);
      source.removeEventListener("pointerup", up);
      source.removeEventListener("pointercancel", up);
      if (ghost) ghost.remove();
      document.body.classList.remove("dragging", "over", "out");
      if (ev.type !== "pointercancel") on.drop(ev, !!ghost);
    };
    source.addEventListener("pointermove", move);
    source.addEventListener("pointerup", up);
    source.addEventListener("pointercancel", up);
    e.preventDefault();
  }

  // ---- the bottle
  const NS = "http://www.w3.org/2000/svg",
    TOP = 150,
    BOTTOM = 530,
    THIN = 6;
  const GLASS = "M70,152 Q70,126 98,124 L202,124 Q230,126 230,152 L230,498 Q230,530 198,530 L102,530 Q70,530 70,498 Z";
  // The drawing inside an <svg viewBox="0 0 300 560">. id keeps its colours apart from another bottle on the page. extra is drawn over the liquid.
  const bottleSVG = (id, extra = "") => `<defs>
    <clipPath id="clip${id}"><path d="${GLASS}"/></clipPath>
    <linearGradient id="metal${id}" x1="0" x2="1"><stop offset="0" stop-color="#C9C9CF"/><stop offset=".28" stop-color="#FFFFFF"/><stop offset=".62" stop-color="#DADAE0"/><stop offset="1" stop-color="#A9A9B2"/></linearGradient>
    <linearGradient id="round${id}" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".13"/><stop offset=".2" stop-color="#fff" stop-opacity=".3"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/><stop offset=".8" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".14"/></linearGradient>
  </defs>
  <rect x="58" y="35" width="66" height="10" rx="5" fill="url(#metal${id})"/><rect x="112" y="28" width="76" height="24" rx="10" fill="url(#metal${id})"/>
  <rect x="143" y="51" width="14" height="36" fill="#C3C3CA"/><rect x="108" y="84" width="84" height="19" rx="6" fill="url(#metal${id})"/><rect x="118" y="101" width="64" height="25" fill="url(#metal${id})"/>
  <path d="${GLASS}" fill="#fff"/>
  <g clip-path="url(#clip${id})"><g data-layers></g><g data-seams pointer-events="none"></g>${extra}<rect x="70" y="124" width="160" height="406" fill="url(#round${id})" pointer-events="none"/></g>
  <path d="${GLASS}" data-glass fill="none" stroke="rgba(0,0,0,.16)" stroke-width="1.5" pointer-events="none"/>`;
  // The coloured layers: oil on top, water in the middle, cool-down additions at the bottom. aim() sets where they should be, step() moves them there.
  function layers(svg) {
    const group = $("[data-layers]", svg),
      seams = $("[data-seams]", svg),
      all = {};
    return {
      aim(it) {
        const order = Object.keys(ZONES).flatMap(z => it.filter(i => i.zone === z && i.pct > 0)),
          total = sum(order) || 1,
          H = BOTTOM - TOP;
        const thin = order.filter(i => (i.pct / total) * H < THIN),
          rest = sum(order.filter(i => !thin.includes(i))) || 1;
        let y = TOP;
        Object.values(all).forEach(l => {
          l.dead = true;
          l.th = 0;
        });
        order.forEach(i => {
          const h = thin.includes(i) ? THIN : ((H - THIN * thin.length) * i.pct) / rest;
          if (!all[i.id]) {
            const el = document.createElementNS(NS, "rect");
            for (const [k, v] of Object.entries({x: 60, width: 180, class: "layer", fill: i.color}))
              el.setAttribute(k, v);
            el.dataset.id = i.id;
            group.appendChild(el);
            all[i.id] = {el, y, h: 0, o: 1};
          }
          Object.assign(all[i.id], {ty: y, th: h, zone: i.zone, dead: false});
          y += h;
        });
      },
      // k is how far to go toward the target this time (0 to 1). hot is a Set of ids to light up, or null.
      step(k, hot) {
        const zones = {};
        let moving = false;
        for (const [id, l] of Object.entries(all)) {
          const o = !hot || hot.has(id) ? 1 : 0.2;
          if (Math.abs(l.ty - l.y) > 0.15 || Math.abs(l.th - l.h) > 0.15 || Math.abs(o - l.o) > 0.02) moving = true;
          l.y += (l.ty - l.y) * k;
          l.h += (l.th - l.h) * k;
          l.o += (o - l.o) * k;
          if (l.dead && l.h < 0.4) {
            l.el.remove();
            delete all[id];
            continue;
          }
          l.el.setAttribute("y", l.y.toFixed(2));
          l.el.setAttribute("height", Math.max(0, l.h + 0.6).toFixed(2));
          l.el.setAttribute("opacity", l.o.toFixed(2));
          if (!l.dead) {
            const z = (zones[l.zone] = zones[l.zone] || [1e9, -1e9]);
            z[0] = Math.min(z[0], l.y);
            z[1] = Math.max(z[1], l.y + l.h);
          }
        }
        seams.innerHTML = ["water", "cool"]
          .filter(z => zones[z] && zones[z][0] > TOP + 1)
          .map(
            z => `<rect x="60" width="180" y="${(zones[z][0] - 1).toFixed(1)}" height="2" fill="#fff" opacity=".85"/>`,
          )
          .join("");
        return {moving, zones};
      },
    };
  }

  // ---- the cream: a drawing that slumps when the predicted firmness is low and holds a peak when it is high.
  // SOFT and FIRM are the same outline drawn twice, point for point, and everything between them is a blend.
  const SOFT = [
    -100, 0, -108, -15, -86, -24, -56, -28, -34, -31, -18, -33, -2, -34, 6, -34.6, 12, -34.6, 18, -34, 34, -33, 50, -30,
    64, -27, 88, -21, 108, -13, 100, 0, 92, 11, -92, 11, -100, 0,
  ];
  const FIRM = [
    -78, 0, -98, -26, -84, -56, -52, -70, -30, -80, -18, -96, -6, -122, 0, -135, 20, -133, 18, -118, 15, -98, 24, -84,
    48, -70, 82, -52, 100, -24, 80, 0, 72, 13, -70, 13, -78, 0,
  ];
  const FOLDS = [
    [
      [-112, -6, -50, 8, 44, 2, 106, -17],
      [-96, -22, -46, 2, 36, -8, 96, -46],
    ],
    [
      [-70, -26, -28, -15, 30, -19, 66, -28],
      [-62, -66, -24, -40, 24, -48, 52, -80],
    ],
    [
      [-30, -33, -10, -29, 12, -30, 28, -34],
      [-20, -96, -6, -84, 10, -90, 22, -106],
    ],
  ];
  let creams = 0;
  // Draws into an <svg class="cream">. The answer is a function: call it with 0 (softest) to 1 (firmest) and the cream moves there.
  function cream(svg) {
    const id = "cream" + creams++,
      mix = (a, b, t) => a.map((v, n) => v + (b[n] - v) * t),
      at = (p, n) => `${(120 + p[n]).toFixed(1)},${(152 + p[n + 1]).toFixed(1)}`;
    const curve = p => {
      let d = `M${at(p, 0)}`;
      for (let n = 2; n < p.length; n += 6) d += ` C${at(p, n)} ${at(p, n + 2)} ${at(p, n + 4)}`;
      return d;
    };
    svg.setAttribute("viewBox", "0 0 240 176");
    svg.innerHTML = `<defs><linearGradient id="${id}a" x1=".1" y1="0" x2=".9" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".55" stop-color="#FCFBFB"/><stop offset="1" stop-color="#D3D2DC"/></linearGradient>
    <filter id="${id}f" x="-20%" y="-80%" width="140%" height="300%"><feGaussianBlur stdDeviation="3"/></filter><filter id="${id}s" x="-20%" y="-80%" width="140%" height="300%"><feGaussianBlur stdDeviation=".8"/></filter><clipPath id="${id}c"><path data-o/></clipPath></defs>
    <ellipse data-shadow cx="120" cy="161" ry="6" fill="#1D1D1F" opacity=".15" filter="url(#${id}f)"/><path data-o fill="url(#${id}a)"/>
    <g clip-path="url(#${id}c)" fill="none">${FOLDS.map(() => `<path data-dark stroke="#77758C" filter="url(#${id}f)"/><path data-light stroke="#fff" stroke-opacity=".9" filter="url(#${id}s)"/>`).join("")}</g>`;
    const outline = $$("[data-o]", svg),
      dark = $$("[data-dark]", svg),
      light = $$("[data-light]", svg),
      shadow = $("[data-shadow]", svg);
    const draw = t => {
      outline.forEach(p => p.setAttribute("d", curve(mix(SOFT, FIRM, t))));
      shadow.setAttribute("rx", 110 - 22 * t);
      FOLDS.forEach(([soft, firm], n) => {
        const d = curve(mix(soft, firm, t)),
          set = (el, width, shift) => {
            el.setAttribute("d", d);
            el.setAttribute("stroke-width", width.toFixed(1));
            el.setAttribute("transform", `translate(0,${shift.toFixed(1)})`);
          };
        set(dark[n], 5 + 13 * t, 4 + 8 * t);
        dark[n].setAttribute("stroke-opacity", (0.18 + 0.28 * t).toFixed(2));
        set(light[n], 2 + 2.5 * t, -1.5 - 1.5 * t);
      });
    };
    let now = null,
      goal = 0,
      running = false;
    const step = () => {
      now += (goal - now) * 0.16;
      if (Math.abs(goal - now) < 0.002) {
        now = goal;
        running = false;
      }
      draw(now);
      if (running) requestAnimationFrame(step);
    };
    return t => {
      goal = t;
      if (now === null || reduced) {
        now = t;
        draw(t);
      } else if (!running) {
        running = true;
        requestAnimationFrame(step);
      }
    };
  }

  // ---- a texture scale: a tick for each of the 19 creams, then a band and a mark for each prediction. marks: [{slot, value}]
  function scaleHTML(o, marks) {
    const at = v => (place(o, v) * 100).toFixed(2) + "%";
    // when A and B agree, one sits a little above the other, so both stay in sight
    const near = marks.length === 2 && Math.abs(place(o, marks[0].value) - place(o, marks[1].value)) < 0.02;
    const shift = m => (near ? `;margin-top:${m.slot === "A" ? -5 : 5}px` : "");
    return `<div class="scale" role="img" aria-label="${o.name}: ${marks.map(m => `formula ${m.slot} ${reading(o, m.value)} ${o.unit}`).join(", ") || "no prediction"}. The 19 tested creams run from ${reading(o, o.creams[0].value)} to ${reading(o, o.creams[18].value)} ${o.unit}.">${o.creams
      .map(c => `<i style="left:${at(c.value)}"></i>`)
      .join("")}${marks
      .map(m => {
        const a = place(o, m.value - o.miss),
          b = place(o, m.value + o.miss);
        return `<span class="band ${m.slot}" style="left:${(a * 100).toFixed(2)}%;width:${((b - a) * 100).toFixed(2)}%"></span>`;
      })
      .join(
        "",
      )}${marks.map(m => `<span class="mark ${m.slot}" style="left:${at(m.value)}${shift(m)}"></span>`).join("")}</div>`;
  }

  return {
    $,
    $$,
    esc,
    clamp,
    fmt,
    sum,
    names,
    reduced,
    bridge,
    INGS,
    ING,
    ROLES,
    ZONES,
    PRODUCTS: DATA.products,
    REFERENCES: DATA.references,
    itemsOf,
    isOil,
    allowed,
    analyse,
    riskWord,
    riskColour,
    checkHTML,
    sortChecks,
    phWindow,
    phWindowText,
    emulsifierLevels,
    complete,
    suggest,
    MODEL,
    predict,
    readTexture,
    firmWord,
    firmRank,
    place,
    reading,
    matchTested,
    sw,
    phasesHTML,
    wireRows,
    markRows,
    flash,
    tip,
    ingredientTip,
    drag,
    bottleSVG,
    layers,
    TOP,
    cream,
    scaleHTML,
  };
})();
