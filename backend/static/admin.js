// Every page works without this. It asks before something is removed, gives suggestions while somebody is writing, and
// shows a shirt or the ranking again at once when something in the form is changed.

const $ = (selector, within = document) => within.querySelector(selector);
const $$ = (selector, within = document) => [...within.querySelectorAll(selector)];

/** An element with attributes, and with texts and other elements inside. Texts from the server never become HTML. */
function make(tag, attributes = {}, ...children) {
  const element = document.createElement(tag);
  Object.entries(attributes).forEach(([name, value]) => element.setAttribute(name, value));
  element.append(...children);
  return element;
}

/** "Malmö" is found by "malmo" too. The same as plain() in content.py. */
const plain = (text) => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").trim().split(/\s+/).join(" ");
const shirtPicture = (address) => make("img", { class: "mini", src: `/api/shirts/row/${address}`, alt: "" });

const chip = $(".chips [aria-current]");
if (chip) chip.parentElement.scrollLeft = chip.offsetLeft - 20;  // It can be outside of the screen on a phone

// --- On every page ---

document.addEventListener("submit", (event) => {
  const form = event.target, button = event.submitter;
  if (button?.dataset.confirm && !window.confirm(button.dataset.confirm)) {
    event.preventDefault();
    return;
  }
  // Later, since a button that is turned off is not sent with the form
  setTimeout(() => {
    if (event.defaultPrevented) return;
    $$("button", form).forEach((other) => { other.disabled = true; });
    if (button?.dataset.busy) button.textContent = button.dataset.busy;
  });
});

// The browser can show a page again as it was when it was left
window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.reload();
});

$$(".todos").forEach((todos) => {
  document.addEventListener("click", (event) => { if (!todos.contains(event.target)) todos.open = false; });
  todos.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    todos.open = false;
    $("summary", todos).focus();
  });
});

const notice = $(".notice") || make("p", { class: "notice", role: "status", hidden: "" });
let hiding;
function say(text) {  // A screen reader only says what is changed after the page has been opened
  if (!notice.isConnected) $("main")?.prepend(notice);
  notice.hidden = false;
  notice.textContent = "";
  setTimeout(() => { notice.textContent = text; }, 100);
  clearTimeout(hiding);
  hiding = setTimeout(() => { notice.hidden = true; }, 6000 + 60 * text.length);
}
if (notice.textContent) say(notice.textContent);

/** The page that the server answers with, to take parts of it. A form is sent if there is one, also when the page is left. */
async function getPage(address, form, signal) {
  const response = await fetch(address, { signal, ...(form && { method: "POST", body: new FormData(form), keepalive: true }) });
  return new DOMParser().parseFromString(await response.text(), "text/html");
}
const FAILED = "Det gick inte. Ladda om sidan och försök igen.";

// The colours of the teams. They cannot be in the page, since the server does not allow style attributes.
function paintWall(wall) {
  if (wall.dataset.wall) wall.style.setProperty("--wall", wall.dataset.wall);
  if (wall.dataset.onWall) wall.style.setProperty("--on-wall", wall.dataset.onWall);
}
$$("[data-wall]").forEach(paintWall);

$$("textarea.grows").forEach((field) => {
  const fit = () => { field.style.height = "auto"; field.style.height = `${field.scrollHeight + 4}px`; };
  field.addEventListener("input", fit);
  field.addEventListener("keydown", (event) => { if (event.key === "Enter") event.preventDefault(); });
  window.addEventListener("resize", fit);
  fit();
});

$$("input[type=file]").forEach((field) => field.addEventListener("change", () => {
  $(".file span:last-child", field.parentElement).textContent = field.files[0]?.name || "Ingen bild vald";
}));

// --- Search for a team ---

// It opens the page of the team, unless something else on the page wants to know which one it was
$$("input[data-teams]").forEach((field) => {
  const teams = JSON.parse($(`#${field.dataset.teams}`).textContent);
  const box = field.closest(".search"), list = make("ul", { id: "forslag", role: "listbox", "aria-label": "Lag", hidden: "" });
  let found = [], chosen = -1;
  box.append(list);
  Object.entries({ role: "combobox", "aria-expanded": "false", "aria-controls": "forslag", "aria-autocomplete": "list" })
    .forEach(([name, value]) => field.setAttribute(name, value));

  const search = () => {
    const wanted = plain(field.value);
    const place = ([, , , , words]) => (words.startsWith(wanted) ? 0 : words.includes(` ${wanted}`) ? 1 : 2);
    return wanted.length < 2 ? [] : teams.filter(([, , , , words]) => words.includes(wanted))
      .sort((one, other) => place(one) - place(other)).slice(0, 7);
  };
  const open = (team) => {
    const isFree = field.dispatchEvent(new CustomEvent("choose", { detail: team, cancelable: true }));
    if (isFree) window.location.href = `/admin/lag/${team[0]}`;
    else { found = []; chosen = -1; close(); }
  };
  const show = () => {
    const wanted = plain(field.value);
    list.replaceChildren(...found.map((team, i) => {
      const [, name, series, shirt, , former] = team;
      const old = !plain(name).includes(wanted) && former.find((each) => plain(each).includes(wanted));
      const option = make("li", { id: `forslag-${i}`, role: "option", "aria-selected": String(i === chosen) },
        shirtPicture(shirt), make("b", {}, name), make("small", {}, old ? `Hette ${old}` : series));
      option.addEventListener("mousedown", (event) => { event.preventDefault(); open(team); });
      return option;
    }));
    if (!found.length && plain(field.value).length > 1) {
      list.append(make("li", { class: "none" }, "Inget lag heter eller har hetat så."));
    }
    list.hidden = !list.children.length;
    field.setAttribute("aria-expanded", String(!list.hidden));
    if (chosen < 0) field.removeAttribute("aria-activedescendant");
    else field.setAttribute("aria-activedescendant", `forslag-${chosen}`);
  };
  const close = () => { list.hidden = true; field.setAttribute("aria-expanded", "false"); };

  field.addEventListener("input", () => { found = search(); chosen = -1; show(); });
  field.addEventListener("blur", close);
  field.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { found = []; chosen = -1; close(); }
    if (event.key === "Enter" && box !== field.form) {  // The rest of the form is not ready to be sent
      event.preventDefault();
      if (found.length) open(found[Math.max(chosen, 0)]);
    }
    if (!["ArrowDown", "ArrowUp"].includes(event.key) || !found.length) return;
    event.preventDefault();
    chosen = (chosen + (event.key === "ArrowDown" ? 1 : -1) + found.length) % found.length;
    show();
  });
  box.addEventListener("submit", (event) => {
    if (!found.length) return;
    event.preventDefault();
    open(found[Math.max(chosen, 0)]);
  });
});

// --- What has happened to a team that is gone ---

const missing = $("#vart");
if (missing) {
  const picks = $("#lagval"), words = missing.elements.another, save = $(".save-bar .button", missing);
  const followers = $("[data-other]", missing), help = $("small", followers.closest(".choice")), before = help.textContent;
  const show = () => {
    const what = $("[name=what]:checked", missing)?.value, team = $("[name=other]:checked", missing)?.closest(".pick");
    save.disabled = !what || (what !== "borta" && !team && !words.value.trim());
    help.textContent = team && !words.value.trim() ? followers.dataset.other.replace("{lag}", $("b", team).textContent) : before;
  };
  words.addEventListener("choose", (event) => {
    event.preventDefault();
    const [id, name, series, shirt] = event.detail;
    if (!$(`[value="${id}"]`, picks)) {
      picks.append(make("label", { class: "pick team" }, make("input", { type: "radio", name: "other", value: id }),
        shirtPicture(shirt), make("span", {}, make("b", {}, name), make("small", {}, series))));
    }
    const choice = $(`[value="${id}"]`, picks);
    choice.checked = true;
    words.value = "";
    show();
    choice.focus();
  });
  words.addEventListener("input", show);
  missing.addEventListener("change", (event) => {
    if (event.target.name === "other") words.value = "";  // What was written would count, and not this
    show();
  });
  show();
}

// --- The table of a season ---

const table = $("#tabell");
if (table) {
  const rows = [...table.tBodies[0].rows], words = $("#sok"), series = $("#serie"), more = $("#mer");
  let isShort = rows.length > 20;
  const show = () => {
    const wanted = plain(words.value), isSearching = wanted || series.value;
    const found = rows.filter((row) => row.dataset.words.includes(wanted)
      && (!series.value || row.dataset.series === series.value));
    const shown = new Set(isShort && !isSearching ? found.slice(0, 20) : found);
    rows.forEach((row) => { row.hidden = !shown.has(row); });
    more.hidden = shown.size === found.length;
    $("#inget").hidden = found.length > 0;
    table.parentElement.hidden = !found.length;
  };
  $(".tools").hidden = false;
  words.addEventListener("input", show);
  series.addEventListener("change", show);
  $("button", more).addEventListener("click", () => {
    isShort = false;
    show();
    $("a", rows[20]).focus();
  });
  show();
}

// --- Colours, the same as in colors.py ---

const INK = "#14161a", WHITE = "#ffffff";
const channels = (color) => [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));
const brightness = (color) => {
  const [red, green, blue] = channels(color).map((channel) => channel / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
};
const contrast = (one, other) => {
  const [dark, light] = [brightness(one), brightness(other)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
};
const textOn = (color) => (contrast(color, WHITE) >= 4.5 || contrast(color, WHITE) >= contrast(color, "#111111")
  ? WHITE : "#111111");
const strength = (color) => Math.max(...channels(color)) - Math.min(...channels(color));

function wallBehind({ body, second, collar }) {
  const other = second || collar;
  let wall = strength(body) >= strength(other) - 20 ? body : other;
  if (strength(wall) <= 60) wall = brightness(body) > 0.5 ? "#24272d" : "#dfe1e3";
  if (contrast(wall, WHITE) > 2.9) {
    while (contrast(wall, WHITE) < 4.7) {
      wall = `#${channels(wall).map((channel) => Math.floor(channel * 0.97 + 0.5).toString(16).padStart(2, "0")).join("")}`;
    }
  }
  return wall;
}

// --- The shirt of a team ---

const workshop = $("#laget");
if (workshop) {
  const picture = $(".cloth", workshop), wall = $(".wall", workshop), fields = workshop.elements;
  const { shirt: saved, number, name } = picture.dataset;
  const font = getComputedStyle(document.documentElement).getPropertyValue("--heading");
  let shirt = JSON.parse(saved), canvas, waiting;
  let isTextChosen = !("isNew" in workshop.dataset);

  const draw = () => {
    wall.dataset.wall = wallBehind(shirt);
    wall.dataset.onWall = textOn(wall.dataset.wall);
    paintWall(wall);
    clearTimeout(waiting);
    waiting = setTimeout(async () => {
      const next = canvas || make("canvas", { class: "cloth", width: 600, height: 631, role: "img", "aria-label": picture.alt });
      try {
        await window.drawShirt(next, shirt, { number: Number(number), name: fields.short_name.value.trim() || name, font });
        if (!canvas) picture.replaceWith(next);
        canvas = next;
      } catch { /* The old picture stays. It is drawn on the server when the team is saved. */ }
    }, 30);
  };
  const setColor = (part, color) => {
    shirt = { ...shirt, [part]: color };
    if (fields[part]) fields[part].value = color;
  };
  const change = (event) => {
    const { name: part, value } = event.target;
    if (part === "body") {
      ["body", "collar", "cuffs"].forEach((each) => setColor(each, value));
      if (!isTextChosen) setColor("text", textOn(value) === WHITE ? WHITE : INK);
    } else if (part === "pattern") {
      const { pattern, stripe, second, ...plainShirt } = shirt;
      shirt = value ? { ...plainShirt, pattern: value } : plainShirt;
      if (value) setColor("second", second || (contrast(shirt.body, WHITE) > 2 ? WHITE : INK));
      fields.second.disabled = !value;
    } else if (part in shirt || part === "cuffs") {
      setColor(part, value);
      if (part === "text") isTextChosen = true;
    } else if (part !== "short_name") {
      return;
    }
    draw();
  };
  workshop.addEventListener("input", change);
  fields.second.disabled = !shirt.pattern;
}

// --- A text in the blog ---

$$("select[data-preview]").forEach((field) => field.addEventListener("change", () => {
  const wall = $(`#${field.dataset.preview}`), { shirt, wall: color } = field.selectedOptions[0].dataset;
  wall.hidden = !shirt;
  if (!shirt) return;
  $(".cloth", wall).src = `/api/shirts/large/${shirt}`;
  wall.dataset.wall = color;
  paintWall(wall);
}));

// --- An automation ---

const often = $("[name=often]");
if (often) {  // Only some of the choices have a time of their own
  const show = () => { $("[name=at]").closest(".field").hidden = !often.value.startsWith("day"); };
  often.addEventListener("change", show);
  show();
}

// --- Posts for Instagram and X ---

let saving = Promise.resolve();
$$(".template-row form").forEach((form) => form.addEventListener("change", () => {
  saving = saving.then(async () => {  // One at a time, so that the last choice is the one that is saved
    const page = await getPage(form.action, form).catch(() => null);
    say($(".notice", page || form)?.textContent || FAILED);
  });
}));

const studio = $(".studio");
if (studio) {
  const fields = studio.elements, time = $("[name=at]", studio), stage = $(".stage", studio);
  let request;

  /** Show the picture when it has been fetched, and the old one until then */
  const showPicture = async (link, description) => {
    const { picture: address, size, format } = link.dataset, [width, height] = size.split(" ");
    const old = $("img", stage), next = make("img", { class: `post-picture in-${format}`, src: address, alt: description, width, height });
    $$(".tabs a", stage).forEach((other) => (other === link ? other.setAttribute("aria-current", "true") : other.removeAttribute("aria-current")));
    if (fields.format) fields.format.value = format;
    if ($("#ladda-ner")) $("#ladda-ner").href = address;
    stage.setAttribute("aria-busy", "true");
    await next.decode().catch(() => {});
    if (link.getAttribute("aria-current") !== "true" || !link.isConnected) return;  // Somebody has chosen another one since
    old.replaceWith(next);
    stage.removeAttribute("aria-busy");
  };

  stage.addEventListener("click", (event) => {
    const link = event.target.closest("[data-format]");
    if (!link) return;
    event.preventDefault();
    showPicture(link, $("img", stage).alt);
  });

  studio.addEventListener("change", async ({ target }) => {
    if (!["mall", "vem"].includes(target.name)) return;
    request?.abort();
    request = new AbortController();
    const address = new URL(window.location.pathname, window.location.href);
    if (fields.mall) address.searchParams.set("mall", fields.mall.value);
    if (target.name === "vem") address.searchParams.set("vem", target.value);
    address.searchParams.set("format", fields.format.value);
    try {
      const page = $(".studio", await getPage(address, null, request.signal)), next = page.elements;
      if (target.name === "mall") fields.vem.parentElement.replaceWith(next.vem.parentElement);
      if (time.value === time.defaultValue) time.value = time.defaultValue = $("[name=at]", page).value;
      fields.text.value = next.text.value;
      fields.about.value = next.about.value;
      $(".tabs", stage).replaceWith($(".tabs", page));
      await showPicture($("[aria-current]", stage), $(".stage img", page).alt);
    } catch (error) {
      if (error.name !== "AbortError") say(FAILED);
    }
  });
}

// --- A result that no source has ---

const chooseSeries = $("#valj-serie select");
if (chooseSeries) {
  const lists = $$("#resultat select[name]").map((list) => [list, $$("optgroup", list)]);
  const show = () => lists.forEach(([list, groups]) => {
    const group = groups.find((each) => each.label === chooseSeries.value);
    list.replaceChildren(list.options[0], ...[...group.children].map((option) => option.cloneNode(true)));
    list.value = "";
  });
  chooseSeries.parentElement.hidden = false;
  chooseSeries.addEventListener("change", show);
  show();
}

// --- The weights of the divisions ---

const weights = $("#vikter form");
if (weights) {
  const { season, teams } = JSON.parse($("#tabellen").textContent), preview = $("#vikter .preview");
  const fields = $$(".stepper input", weights), [save, undo] = $$(".buttons button", weights);
  const decimal = (number) => number.toFixed(1).replace(".", ",").replace(/\B(?=(\d{3})+,)/, "\u00a0");
  const read = (field) => {
    const number = Number(field.value.replace(",", "."));
    return field.value.trim() && number >= 0 && number < 10 ? Math.round(number * 10) / 10 : null;
  };
  const ordinal = (n) => `${n}:${[1, 2].includes(n % 10) && ![11, 12].includes(n % 100) ? "a" : "e"}`;
  const line = ({ team: [name, division, , , , , , shirt], points, before }, i) => {
    const steps = before - i;
    const text = make("span", { class: "name" }, make("b", {}, `${i + 1}. ${name}`), make("small", {}, division));
    const right = make("span", { class: "right" }, make("span", { class: "score" }, decimal(points)));
    if (steps) {
      text.lastChild.append(`, var ${ordinal(before + 1)}`);
      right.append(make("br"), make("span", { class: `move ${steps > 0 ? "up" : "down"}` },
        `${steps > 0 ? "Upp" : "Ner"} ${Math.abs(steps)}`));
    }
    return make("div", { class: "line" }, shirtPicture(shirt), text, right);
  };
  const show = () => {
    const now = Object.fromEntries(fields.map((field) => [field.name, read(field) ?? read({ value: field.defaultValue })]));
    const isChanged = fields.some((field) => now[field.name] !== read({ value: field.defaultValue }));
    const isWrong = fields.some((field) => read(field) === null);
    const ranking = teams.map((team, before) => ({ team, before, points: Math.round(team[3] * now[team[2]] * 10) / 10 }))
      .sort((one, other) => other.points - one.points || other.team[4] - one.team[4] || other.team[5] - one.team[5]
        || (one.team[6] < other.team[6] ? -1 : 1));
    const moved = ranking.filter(({ before }, i) => before !== i).length;
    preview.replaceChildren(
      make("h3", {}, moved ? `${moved} av ${teams.length} lag byter plats` : isChanged ? "Inget lag byter plats" : "Så här blir toppen"),
      make("p", { class: "help" }, isWrong ? "En vikt är ett tal från 0 till 9,9." : isChanged || moved
        ? `Räknat på säsongen ${season}.${isChanged ? " Inget ändras förrän du sparar." : ""}`
        : "Ändra en vikt, så ser du direkt vilka lag som flyttar på sig."),
      ...ranking.slice(0, 10).map(line),
    );
    save.disabled = !isChanged || isWrong;
    undo.hidden = !isChanged;
  };
  fields.forEach((field) => {
    const name = $("b", field.closest(".weight")).textContent;
    const step = (text, path, change) => {
      const button = make("button", { type: "button", "aria-label": `${text} ${name}` });
      button.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><path d="${path}"/></svg>`;
      button.addEventListener("click", () => {
        const next = (read(field) ?? read({ value: field.defaultValue })) + change;
        field.value = decimal(Math.min(9.9, Math.max(0, Math.round(next * 10) / 10)));
        show();
      });
      return button;
    };
    field.before(step("Sänk", "M5 12h14", -0.1));
    field.after(step("Höj", "M12 5v14M5 12h14", 0.1));
    field.addEventListener("input", show);
    field.addEventListener("blur", () => { field.value = decimal(read(field) ?? read({ value: field.defaultValue })); show(); });
  });
  weights.addEventListener("reset", () => setTimeout(show));
  preview.hidden = false;
  show();
}

// --- Google ---

/** Point at something in "area" and read what it is in "line" */
function readOut(area, each, line, textOf) {
  if (!area || !line) return;
  const show = (found) => {
    $$(".on", area).forEach((other) => other.classList.remove("on"));
    found?.classList.add("on");
    line.replaceChildren(...(found ? textOf(found) : [line.dataset.first]));
  };
  const point = (event) => { const found = event.target.closest(each); if (found) show(found); };
  area.addEventListener("pointerover", point);
  area.addEventListener("pointerdown", point);
  area.addEventListener("pointerleave", (event) => { if (event.pointerType === "mouse") show(null); });
}

readOut($(".chart"), "g[data-day]", $("#dag"), (day) => {
  const [when, clicks] = day.dataset.day.split(": ");
  return [`${when}: `, make("b", {}, clicks)];
});
readOut($(".hangers"), "i", $("#lag"), (team) => [make("b", {}, team.title), ` ${team.dataset.text}`]);

// A long list shows its first ten until somebody asks for the rest
$$("[data-more]").forEach((button) => {
  const rest = $$(`#${button.dataset.more} :is(tbody > tr, li)`).slice(10);
  if (!rest.length) return;
  rest.forEach((row) => { row.hidden = true; });
  button.parentElement.hidden = false;
  button.addEventListener("click", () => {
    rest.forEach((row) => { row.hidden = false; });
    button.parentElement.hidden = true;
  });
});
