// Graphiques ECharts des slides : initialisation dans reveal.js.
// Inséré une fois par document par pyelec.echarts.chart (avec la bibliothèque).
//
// Chaque graphique est un <div class="echart"> qui contient son option en JSON
// (<script type="application/json">). Un graphique est dessiné quand sa slide
// s'affiche (reveal masque les autres : dimensions nulles), puis redessiné à
// chaque retour sur la slide pour rejouer l'animation. En mode impression
// (?print-pdf) ou sous decktape, sans animation.
//
// Graphique par étapes (pyelec.echarts.chart, `steps`) : le JSON est une liste d'options.
// Chaque étape après la première a son fragment reveal vide (.etape-echart) : le nombre
// de fragments visibles donne l'option affichée. Une étape ne redessine que ce qui change.
//
// Fonctions de mise en forme : une chaîne "fn:<nom>" dans l'option est remplacée
// par la fonction FORMATTERS[<nom>] (le JSON ne transporte pas de fonctions).
(function () {
  if (window.EcoElecCharts) return;

  const NBSP = " ";
  const fr = (v, digits) =>
    Number(v).toLocaleString("fr-FR", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  const FONT = '"Source Sans 3", "Helvetica Neue", Helvetica, Arial, sans-serif';

  const FORMATTERS = {
    // valeur entière (étiquettes de barres)
    entier: (p) => fr(Array.isArray(p.value) ? p.value[1] : p.value, 0),
    // nom de la série et part (segments de barres empilées)
    "serie-pourcent": (p) => p.seriesName + "\n" + fr(p.value * 100, 0) + NBSP + "%",
    "serie-pourcent-ligne": (p) => "<b>" + p.seriesName + "</b> : " + fr(p.value * 100, 0) + NBSP + "%",
    // infobulle préparée en Python (champ `tip` de la donnée)
    tip: (p) => (Array.isArray(p) ? p[0] : p).data.tip,
    // première lettre en capitale (« lundi 12 h » → « L »)
    initiale: (v) => v.charAt(0).toUpperCase(),
    // axe de 168 heures : une étiquette par jour, à midi
    midi: (i) => i % 24 === 12,
    "gw-1": (v) => (v == null ? "" : fr(v, 1) + NBSP + "GW"),
    "gw-0": (v) => (v == null ? "" : fr(v, 0) + NBSP + "GW"),
    "eur-mwh": (v) => (v == null ? "" : fr(v, 0) + NBSP + "€/MWh"),
    "eur-t": (v) => (v == null ? "" : fr(v, 0) + NBSP + "€/t"),
    "keur-mwh": (v) => (v == null ? "" : fr(v, 0) + NBSP + "k€/MWh"),
    "keur-mw-1": (v) => (v == null ? "" : fr(v, 1) + NBSP + "k€/MW/an"),
    // étiquettes d'axe des infobulles (axisPointer) : taux d'actualisation, heures
    taux: (p) => fr(p.value, 1) + NBSP + "%",
    "gw-capacite": (p) => fr(p.value, 0) + NBSP + "GW de solaire",
    heures: (p) => fr(p.value, 0) + NBSP + "h",
    "keur-mw": (v) => (v == null ? "" : fr(v, 0) + NBSP + "k€/MW/an"),
    pourcent: (v) => (v == null ? "" : fr(v, 0) + NBSP + "%"),
    // échéance d'une prévision, en jours avant la livraison (« J-3 »)
    echeance: (v) => "J-" + v,
    // graduation numérique (espace fine des milliers)
    milliers: (v) => fr(v, 0),
    // fréquence du réseau (Hz), au centième
    frequence: (v) => fr(v, 2),
    // graduation d'axe temporel : initiale du mois (« J », « F »…)
    "mois-initiale": (v) => new Date(v).toLocaleString("fr-FR", { month: "narrow" }).toUpperCase(),
    // graduation d'axe temporel : jour et mois (« 07/07 »)
    "jour-mois": (v) => {
      const d = new Date(v);
      return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0");
    },
    // aire : les données sont les sommets d'un polygone, dessiné une fois (première donnée).
    // À l'entrée, un masque la découvre de gauche à droite (pyelec.echarts.economie).
    aire: (params, api) => {
      if (params.dataIndexInside > 0) return null;
      const pts = [];
      for (let i = 0; i < params.dataInsideLength; i++) {
        pts.push(api.coord([api.value(0, i), api.value(1, i)]));
      }
      const xs = pts.map((p) => p[0]);
      const ys = pts.map((p) => p[1]);
      const x0 = Math.min(...xs);
      const y0 = Math.min(...ys);
      return {
        type: "polygon",
        shape: { points: pts },
        style: { fill: api.visual("color") },
        clipPath: {
          type: "rect",
          shape: { x: x0, y: y0 - 1, width: Math.max(...xs) - x0, height: Math.max(...ys) - y0 + 2 },
          enterFrom: { shape: { width: 0 } },
        },
      };
    },
    // rectangle plein : data [x0, x1, y0, y1], couleur et opacité de la donnée
    rectangle: (params, api) => {
      const p0 = api.coord([api.value(0), api.value(2)]);
      const p1 = api.coord([api.value(1), api.value(3)]);
      return {
        type: "rect",
        shape: { x: Math.min(p0[0], p1[0]), y: Math.min(p0[1], p1[1]), width: Math.abs(p1[0] - p0[0]), height: Math.abs(p1[1] - p0[1]) },
        style: api.style(),
      };
    },
    // rectangle hachuré : data [x0, x1, y0, y1], fond = couleur et opacité de la donnée,
    // hachures = sa couleur de bordure. Les hachures, fixes dans le repère, apparaissent
    // à travers le rectangle : il glisse dessus sans les entraîner (animation des étapes).
    hachures: (params, api) => {
      const p0 = api.coord([api.value(0), api.value(2)]);
      const p1 = api.coord([api.value(1), api.value(3)]);
      const shape = { x: Math.min(p0[0], p1[0]), y: Math.min(p0[1], p1[1]), width: Math.abs(p1[0] - p0[0]), height: Math.abs(p1[1] - p0[1]) };
      const style = api.style();
      const area = params.coordSys;
      const step = 13;
      const lines = [];
      for (let x = area.x - area.height; x < area.x + area.width; x += step) {
        lines.push({
          type: "line",
          shape: { x1: x, y1: area.y + area.height, x2: x + area.height, y2: area.y },
          style: { stroke: style.stroke, lineWidth: 1.3 },
        });
      }
      return {
        type: "group",
        children: [
          { type: "rect", shape, style: { fill: style.fill, opacity: style.opacity } },
          { type: "group", children: lines, clipPath: { type: "rect", shape } },
        ],
      };
    },
    // même rectangle, qui monte depuis sa base à l'entrée (paliers d'une courbe d'offre)
    "rectangle-monte": (params, api) => {
      const r = FORMATTERS.rectangle(params, api);
      r.originY = r.shape.y + r.shape.height;
      r.enterFrom = { scaleY: 0 };
      return r;
    },
    // cadre aux coins arrondis, sans fond, en fondu à l'entrée (mise en évidence)
    cadre: (params, api) => {
      const r = FORMATTERS.rectangle(params, api);
      r.shape.r = 8;
      r.style = { fill: "none", stroke: api.visual("color"), lineWidth: 4 };
      r.enterFrom = { style: { opacity: 0 } };
      return r;
    },
    // même rectangle, en fondu à l'entrée (aires de rente, de surplus)
    "rectangle-fondu": (params, api) => {
      const r = FORMATTERS.rectangle(params, api);
      r.enterFrom = { style: { opacity: 0 } };
      return r;
    },
    // point [température, GW, jj/mm]
    "point-temperature": (p) =>
      p.value[2] + " (" + p.seriesName + ")<br>" + fr(p.value[0], 1) + NBSP + "°C, " + fr(p.value[1], 1) + NBSP + "GW",
    // accolade au-dessus de segments de barre : data [début, fin, demi-épaisseur de la barre (px)],
    // libellé = nom de la série
    accolade: (params, api) => {
      const x0 = api.coord([api.value(0), 0])[0];
      const x1 = api.coord([api.value(1), 0])[0];
      const y = api.coord([0, 0])[1] - api.value(2) - 10;
      const h = 8;
      return {
        type: "group",
        children: [
          {
            type: "polyline",
            shape: { points: [[x0 + 2, y], [x0 + 2, y - h], [x1 - 2, y - h], [x1 - 2, y]] },
            style: { stroke: "#5d6573", lineWidth: 1.5, fill: null },
          },
          {
            type: "text",
            x: (x0 + x1) / 2,
            y: y - h - 4,
            style: {
              text: params.seriesName,
              align: "center",
              verticalAlign: "bottom",
              fill: "#1c2230",
              font: "bold 20px " + FONT,
            },
          },
        ],
      };
    },
  };

  function revive(node) {
    if (Array.isArray(node)) return node.map(revive);
    if (node && typeof node === "object") {
      for (const k of Object.keys(node)) node[k] = revive(node[k]);
      return node;
    }
    if (typeof node === "string" && node.startsWith("fn:")) {
      const f = FORMATTERS[node.slice(3)];
      if (!f) console.warn("pyelec.echarts : formateur inconnu", node);
      return f || node;
    }
    return node;
  }

  const charts = new Map();
  // impression reveal (?print-pdf) ou navigateur piloté (decktape, via puppeteer)
  const printing = () => /print-pdf/.test(window.location.search) || navigator.webdriver === true;

  // Option affichée : la seule, ou celle de l'étape en cours (la dernière à l'impression).
  function current(el) {
    const data = JSON.parse(el.querySelector("script[type='application/json']").textContent);
    if (!Array.isArray(data)) return revive(data);
    const seen = el.querySelectorAll(".etape-echart.visible").length;
    return revive(data[printing() ? data.length - 1 : Math.min(seen, data.length - 1)]);
  }

  // Coupe aussi l'animation propre à chaque série (`core.timing`), qui l'emporte sur le
  // réglage général : sinon les PDF capturent un graphique en cours de construction.
  function still(node) {
    if (!node || typeof node !== "object") return;
    if (node.animation === true) node.animation = false;
    Object.values(node).forEach(still);
  }

  function draw(el) {
    let chart = charts.get(el);
    const option = current(el);
    if (printing()) {
      // option à timeline : {baseOption, options}, l'animation se règle dans baseOption
      (option.baseOption || option).animation = false;
      still(option);
    }
    if (!chart) {
      chart = echarts.init(el.querySelector(".echart-canvas"), null, {
        renderer: "svg",
        locale: "FR",
      });
      charts.set(el, chart);
    } else {
      chart.clear();
      chart.resize();
    }
    chart.setOption(option);
  }

  function drawIn(slide) {
    if (slide) slide.querySelectorAll(".echart").forEach(draw);
  }

  // Étape suivante ou précédente : les séries de même `id` se transforment.
  function step(event) {
    const fragments = event.fragments || [event.fragment];
    fragments
      .filter((f) => f.classList.contains("etape-echart"))
      .forEach((f) => {
        const el = f.closest(".echart");
        const chart = charts.get(el);
        if (!chart) return;
        const option = current(el);
        // sans `id`, les séries se correspondent par leur ordre : fusion simple
        const ids = (option.series || []).some((s) => s.id);
        chart.setOption(option, ids ? { replaceMerge: ["series"] } : {});
      });
  }

  function start() {
    const R = window.Reveal;
    if (!R || !R.on) {
      document.querySelectorAll(".echart").forEach(draw);
      return;
    }
    const first = () => {
      if (printing()) document.querySelectorAll(".echart").forEach(draw);
      else drawIn(R.getCurrentSlide());
    };
    if (R.isReady()) first();
    else R.on("ready", first);
    R.on("slidechanged", (e) => drawIn(e.currentSlide));
    R.on("fragmentshown", step);
    R.on("fragmenthidden", step);
    R.on("resize", () => charts.forEach((c) => c.resize()));
  }

  window.EcoElecCharts = { FORMATTERS, charts };
  if (document.readyState === "complete") start();
  else window.addEventListener("load", start);
})();
