/* =====================================================================
   EINSTELLUNGEN – hier lässt sich alles Wichtige ändern
   ===================================================================== */
const CONFIG = {
  // Schlüssel von https://web3forms.com (kostenlos, kommt per E-Mail).
  // Solange er leer ist, läuft das Formular im Demo-Modus und verschickt nichts.
  web3formsKey: "",

  // Telefonnummer für WhatsApp und Anrufe, z. B. "0170 1234567"
  telefon: "",

  // Abholzeitraum (Jahr-Monat-Tag)
  ersterTag: "2027-01-07",
  letzterTag: "2027-01-16",
  keineAbholungAn: [0],          // Wochentage: 0 = Sonntag, 1 = Montag … 6 = Samstag
  ausgebucht: [],                // einzelne Tage sperren, z. B. ["2027-01-09"]

  // Preise in Euro
  preisProBaum: 10,
  aufpreisWohnung: 5,
  aufpreisGross: 5,
  grossAb: "2,5 m",

  orte: ["Schweinfurt", "Sennfeld", "Gochsheim", "Bergrheinfeld", "Niederwerrn",
         "Dittelbrunn", "Schwebheim", "Grafenrheinfeld"],
};

/* ===================================================================== */

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const form = $("#booking-form");
const OTHER = "Anderer Ort";

/* ---------- Datum ---------- */
const parseDay = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
const toIso = (d) => [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-");
const fmt = (d, opt) => d.toLocaleDateString("de-DE", opt);
const longDay = (iso) => fmt(parseDay(iso), { weekday: "long", day: "numeric", month: "long", year: "numeric" });

function renderDays() {
  const box = $("[data-days]");
  const last = parseDay(CONFIG.letzterTag);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  for (let d = parseDay(CONFIG.ersterTag); d <= last; d.setDate(d.getDate() + 1)) {
    const iso = toIso(d);
    if (d <= today || CONFIG.keineAbholungAn.includes(d.getDay()) || CONFIG.ausgebucht.includes(iso)) continue;
    const label = document.createElement("label");
    label.className = "day";
    label.innerHTML = `<input type="radio" name="tag" value="${iso}"><span><small>${fmt(d, { weekday: "short" }).replace(".", "")}</small><strong>${d.getDate()}.</strong><em>${fmt(d, { month: "short" })}</em></span>`;
    $("input", label).setAttribute("aria-label", longDay(iso));
    box.append(label);
  }
  if (!box.children.length) {
    box.innerHTML = "<p>Zurzeit sind keine Termine frei.</p>";
    $("button[type=submit]", form).disabled = true;
  }
}

/* ---------- Werte aus CONFIG in die Seite schreiben ---------- */
function fillPage() {
  const first = parseDay(CONFIG.ersterTag), last = parseDay(CONFIG.letzterTag);
  const sameMonth = first.getMonth() === last.getMonth();
  $("[data-season-label]").textContent =
    `Abholung vom ${sameMonth ? first.getDate() + "." : fmt(first, { day: "numeric", month: "long" })} bis ${fmt(last, { day: "numeric", month: "long", year: "numeric" })}`;
  $("[data-price-from]").textContent = `${CONFIG.preisProBaum} €`;
  const prices = { base: CONFIG.preisProBaum, indoor: CONFIG.preisProBaum + CONFIG.aufpreisWohnung,
                   indoorExtra: CONFIG.aufpreisWohnung, big: `+${CONFIG.aufpreisGross}` };
  $$("[data-price]").forEach((el) => { el.textContent = prices[el.dataset.price]; });
  $("[data-big-height]").textContent = CONFIG.grossAb;
  $("[data-size-small]").textContent = `bis ${CONFIG.grossAb}`;
  $("[data-size-big]").textContent = `über ${CONFIG.grossAb} (+${CONFIG.aufpreisGross} €)`;

  CONFIG.orte.forEach((ort) => {
    const li = document.createElement("li"); li.textContent = ort; $("[data-places]").append(li);
    $("[data-place-select]").append(new Option(ort, ort));
  });
  $("[data-place-select]").append(new Option("Anderer Ort …", OTHER));

  const digits = CONFIG.telefon.replace(/\D/g, "");
  $("[data-phone-label]").textContent = CONFIG.telefon || "[Nummer eintragen]";
  if (digits) {
    const intl = digits.startsWith("00") ? digits.slice(2) : digits.replace(/^0/, "49");
    const text = encodeURIComponent("Hallo, ich möchte gern meinen Weihnachtsbaum abholen lassen.");
    $$("[data-whatsapp]").forEach((a) => { a.href = `https://wa.me/${intl}?text=${text}`; });
    $$("[data-tel]").forEach((a) => { a.href = `tel:+${intl}`; });
  }
}

/* ---------- Preis ---------- */
function currentOrder() {
  const f = new FormData(form);
  const count = Math.min(10, Math.max(1, parseInt(f.get("anzahl"), 10) || 1));
  const indoor = f.get("standort") === "wohnung";
  const big = f.get("groesse") === "gross";
  const each = CONFIG.preisProBaum + (indoor ? CONFIG.aufpreisWohnung : 0) + (big ? CONFIG.aufpreisGross : 0);
  return { count, indoor, big, total: count * each };
}
function updatePrice() {
  const o = currentOrder();
  $("[data-total]").textContent = `${o.total} €`;
  $("[data-total-detail]").textContent =
    [`${o.count} ${o.count === 1 ? "Baum" : "Bäume"}`, o.indoor ? "aus der Wohnung" : "vor der Tür", o.big && `über ${CONFIG.grossAb}`]
      .filter(Boolean).join(" · ");
  $("[data-indoor]").hidden = !o.indoor;
  $("[data-other-place]").hidden = form.elements.ort.value !== OTHER;
}

/* ---------- Prüfung ---------- */
const checks = {
  tag: () => !!new FormData(form).get("tag"),
  strasse: () => form.strasse.value.trim().length > 3,
  ort: () => !!form.elements.ort.value,
  ort_anderer: () => form.elements.ort.value !== OTHER || form.elements.ort_anderer.value.trim().length > 1,
  name: () => form.elements.name.value.trim().length > 1,
  telefon: () => form.telefon.value.replace(/\D/g, "").length >= 6,
  email: () => form.email.validity.valid,
  abgeschmueckt: () => form.abgeschmueckt.checked,
  datenschutz: () => form.datenschutz.checked,
};
function showState(key) {
  const ok = checks[key]();
  $(`[data-error-for="${key}"]`).hidden = ok;
  const el = key === "tag" ? $("[data-days]") : form.elements[key];
  el.classList.toggle("is-invalid", !ok);
  if (key !== "tag") el.setAttribute("aria-invalid", String(!ok));
  return ok;
}
let triedOnce = false;
function validate() {
  triedOnce = true;
  const bad = Object.keys(checks).filter((k) => !showState(k));
  if (bad.length) {
    const target = bad[0] === "tag" ? $("[data-days] input") : form.elements[bad[0]];
    target?.focus({ preventScroll: true });
    (target?.closest(".field, .check") || form).scrollIntoView({ block: "center", behavior: "smooth" });
  }
  return bad.length === 0;
}

/* ---------- Absenden ---------- */
function collect() {
  const f = new FormData(form);
  const o = currentOrder();
  const place = f.get("ort") === OTHER ? (f.get("ort_anderer").trim() || OTHER) : f.get("ort");
  return {
    Wunschtag: longDay(f.get("tag")),
    Zeitfenster: f.get("zeitfenster"),
    Adresse: `${f.get("strasse").trim()}, ${place}`,
    Standort: o.indoor ? `Wohnung/Balkon, ${f.get("stockwerk")}, Aufzug: ${f.get("aufzug")}` : "Vor der Tür / Hof / Garten",
    Bäume: `${o.count} (${o.big ? "über" : "bis"} ${CONFIG.grossAb})`,
    Preis: `${o.total} €`,
    Name: f.get("name").trim(),
    Telefon: f.get("telefon").trim(),
    "E-Mail": f.get("email").trim() || "–",
    Hinweise: f.get("hinweise").trim() || "–",
  };
}

function showDone(data, demo) {
  $("[data-done-phone]").textContent = data.Telefon;
  const list = $("[data-done-list]");
  list.replaceChildren();
  ["Wunschtag", "Zeitfenster", "Adresse", "Bäume", "Preis"].forEach((k) => {
    const dt = document.createElement("dt"); dt.textContent = k;
    const dd = document.createElement("dd"); dd.textContent = data[k];
    list.append(dt, dd);
  });
  $("[data-demo-hint]").hidden = !demo;
  $("[data-done-title]").textContent = demo ? "Demo: Anfrage nicht verschickt" : "Danke, Ihre Anfrage ist da!";
  $("[data-done-text]").hidden = demo;
  form.hidden = true;
  const done = $("[data-done]");
  done.hidden = false;
  done.focus({ preventScroll: true });
  done.scrollIntoView({ block: "center", behavior: "smooth" });
}

function setBusy(busy) {
  const btn = $("button[type=submit]", form);
  btn.disabled = busy;
  $(".btn__label", btn).hidden = busy;
  $(".btn__busy", btn).hidden = !busy;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const formError = $("[data-form-error]");
  formError.hidden = true;
  if (!validate()) return;
  if (form.botcheck.checked) return;

  const data = collect();
  if (!CONFIG.web3formsKey) { showDone(data, true); return; }

  setBusy(true);
  try {
    const res = await fetch("https://api.web3forms.com/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({
        access_key: CONFIG.web3formsKey,
        subject: `Christbaum-Abholung: ${data.Wunschtag}, ${data.Adresse}`,
        from_name: "Christbaum-Abholung Website",
        ...(form.email.value.trim() && { replyto: form.email.value.trim() }),
        ...data,
      }),
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json.success === false) throw new Error(json.message || res.status);
    showDone(data, false);
  } catch (err) {
    console.error(err);
    formError.textContent = "Das hat leider nicht geklappt. Bitte versuchen Sie es noch einmal" +
      (CONFIG.telefon ? ` oder melden Sie sich unter ${CONFIG.telefon}.` : ".");
    formError.hidden = false;
  } finally {
    setBusy(false);
  }
});

$("[data-again]").addEventListener("click", () => {
  form.reset();
  triedOnce = false;
  $$(".is-invalid", form).forEach((el) => el.classList.remove("is-invalid"));
  $("[data-done]").hidden = true;
  form.hidden = false;
  updatePrice();
  $("#buchen").scrollIntoView();
});

form.addEventListener("input", (e) => {
  updatePrice();
  if (triedOnce && checks[e.target.name]) showState(e.target.name);
});
$$("[data-step]").forEach((btn) => btn.addEventListener("click", () => {
  const input = form.anzahl;
  input.value = Math.min(10, Math.max(1, (parseInt(input.value, 10) || 1) + Number(btn.dataset.step)));
  updatePrice();
}));
form.anzahl.addEventListener("change", () => { form.anzahl.value = currentOrder().count; });

fillPage();
renderDays();
updatePrice();
