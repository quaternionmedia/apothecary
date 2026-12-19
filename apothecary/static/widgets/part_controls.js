/* The part editor's controls: one for each parameter a part, a piece made from a
 * picture or a camera declares (apothecary/projects/parts/params.py's ParamField),
 * built the same way for each.
 *
 * A number is a slider and a number box beside it, the two kept in step: the
 * slider for the reach, the box for the exact value. Each steps on round numbers --
 * the step the field states (a SCAD customizer's `[1:0.5:20]`), one for an integer,
 * else a power of ten that crosses the range in a hundred to a thousand steps --
 * and the box takes any number typed, which the check then holds to the model. A
 * choice is a drop-down; a yes or no a tick; words a box; a vector a box for each of
 * its numbers, each captioned; a nested model a group of its own fields (its
 * `fields`, each described as a field is). The field's description is its caption,
 * and a unit it declares is shown beside its number; where it declares none,
 * nothing is.
 *
 * The page does the staging: every control calls onStage(name, value) with the
 * whole value of its field (a group's whole object, a vector's whole list), and the
 * page decides what that means. A control built here is updated in place by its
 * setValue(value), so the focus stays where a person left it while the numbers
 * round it change (an Apply, an undo, a restore).
 *
 *   buildParamControl(field, value, { onStage }) -> the field's element (.param),
 *       with setValue(value) on it.
 *
 * A part may answer which of its fields apply at a set of numbers (params.py's
 * `applying`: a badge's stroke for a face, its font for a word). Every control is
 * built whatever the answer, and showApplying(host, fields, names) hides those of the
 * part's fields the answer leaves out, so what a hidden one holds is kept where it is.
 */

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// A number as it is shown: as short as it is, without the float noise arithmetic leaves.
export function shown(value) {
    const n = Number(value);
    if (!Number.isFinite(n)) return String(value ?? "");
    return String(Number(n.toPrecision(12)));
}

// A value as words, for "was …": a list's numbers, a group's fields.
export function described(value) {
    if (Array.isArray(value)) return `[${value.map(described).join(", ")}]`;
    if (value && typeof value === "object") return Object.entries(value).map(([k, v]) => `${k} ${described(v)}`).join(", ");
    if (typeof value === "number") return shown(value);
    return String(value);
}

// Whether two staged values are the same: a list or a group by what is in it.
export function sameValue(a, b) {
    if ((a && typeof a === "object") || (b && typeof b === "object")) return JSON.stringify(a) === JSON.stringify(b);
    if (typeof a === "number" || typeof b === "number") return Number(a) === Number(b);
    return a === b;
}

// An integer, when the field says it is one (params.py's `integer`).
export const isInteger = (field) => field.integer === true || field.type === "integer";

// A step a person counts in: a power of ten that crosses `span` in a hundred to a
// thousand steps.
export function roundStep(span) {
    if (!(span > 0) || !Number.isFinite(span)) return 1;
    return 10 ** Math.floor(Math.log10(span / 100) + 1e-9);
}

// The field's own step where it states one, one for an integer, else a round one.
export function stepOf(field) {
    if (Number(field.step) > 0) return Number(field.step);
    if (isInteger(field)) return 1;
    if (field.min !== null && field.min !== undefined && field.max !== null && field.max !== undefined) {
        return roundStep(Number(field.max) - Number(field.min));
    }
    return null;
}

const decimals = (step) => (String(step).split(".")[1] || "").length;
const onStep = (value, step) => Number((value).toFixed(Math.min(12, decimals(step) + 0)));

// The slider's ends, on its steps: the first step inside the field's range and the
// last, so every place the slider stops is a round number the model accepts.
function sliderEnds(field, step) {
    const min = Number(field.min), max = Number(field.max);
    const low = onStep(Math.ceil(min / step - 1e-9) * step, step);
    const high = onStep(Math.floor(max / step + 1e-9) * step, step);
    return low <= high ? [low, high] : [min, max];
}

// A vector's numbers, each named: across, along and up for two or three, else by place.
function axisNames(length) {
    return length <= 3 ? ["x", "y", "z"].slice(0, length) : Array.from({ length }, (_, i) => String(i + 1));
}

const isGroup = (field, value) => {
    if (field.type === "group") return true;
    const v = value ?? field.default;
    return v !== null && typeof v === "object" && !Array.isArray(v);
};

function unitHtml(field) {
    return field.unit ? `<span class="unit" title="${esc(field.name)} is in ${esc(field.unit)}">${esc(field.unit)}</span>` : "";
}

function headHtml(field) {
    const contested = (field.contested || []).length ? ' <span class="badge-contested">contested</span>' : "";
    const caption = field.description ? `<div class="caption">${esc(field.description)}</div>` : "";
    return `<div class="head"><span class="name">${esc(field.name)}${contested}</span><span class="val"></span></div>${caption}`;
}

// A number: its slider where it has a range, and its box, which steps where the
// slider stops and takes any number typed.
function numberHtml(field, value) {
    const step = stepOf(field);
    const bounded = field.min !== null && field.min !== undefined && field.max !== null && field.max !== undefined && step;
    const label = `${field.name}${field.unit ? `, ${field.unit}` : ""}`;
    const [low, high] = bounded ? sliderEnds(field, step) : [null, null];
    const ends = bounded ? ` min="${low}" max="${high}"` : "";
    const slider = bounded
        ? `<input type="range" class="param-slider"${ends} step="${step}" value="${esc(shown(value))}" aria-label="${esc(label)}, slider">`
        : "";
    return `<div class="num-row">${slider}`
        + `<input type="number" class="param-number"${ends} step="${step || "any"}" value="${esc(shown(value))}" aria-label="${esc(label)}">`
        + `${unitHtml(field)}</div>`;
}

function choiceOptions(field) {
    return field.options?.length
        ? field.options.map((o) => ({ value: o.value, label: o.label }))
        : (field.pattern?.match(/\w+/g) || []).map((w) => ({ value: w, label: w }));
}

function choiceHtml(field, options) {
    return `<select class="param-choice" aria-label="${esc(field.name)}">${options.map((o, i) => `<option value="${i}">${esc(o.label)}</option>`).join("")}</select>`;
}

function vectorHtml(field, numbers) {
    const names = axisNames(numbers.length);
    const step = Number(field.step) > 0 ? Number(field.step) : "any";
    const bound = (k) => (field[k] !== null && field[k] !== undefined ? ` ${k}="${field[k]}"` : "");
    return `<div class="vector">${numbers.map((n, i) => `<label class="coord"><span class="axis">${esc(names[i])}</span>`
        + `<input type="number" class="param-coord" data-index="${i}" step="${step}"${bound("min")}${bound("max")} value="${esc(shown(n))}" aria-label="${esc(field.name)} ${esc(names[i])}"></label>`).join("")}${unitHtml(field)}</div>`;
}

function candidatesHtml(field) {
    return (field.contested || []).map((c) => `<button type="button" class="cand" data-value="${esc(c.value)}" title="Stage ${esc(c.value)}, as ${esc(c.source)} has it"><b>${esc(shown(c.value))}</b><span class="src">${esc(c.source)}</span>${c.note ? `<span class="note">${esc(c.note)}</span>` : ""}</button>`).join("");
}

// A sub-field of a nested model, from what its default is: the server describes the
// group's fields no further, so a number gets a box, a yes or no a tick, words a box.
function subField(name, value) {
    if (typeof value === "boolean") return { name, type: "boolean", default: value, contested: [] };
    if (typeof value === "number") return { name, type: "number", default: value, contested: [] };
    if (Array.isArray(value)) return { name, type: "vector", default: value, contested: [] };
    if (value && typeof value === "object") return { name, type: "group", default: value, contested: [] };
    return { name, type: "text", default: value, contested: [] };
}

export function buildParamControl(field, value, { onStage, onPick = null }) {
    const wrap = document.createElement("div");
    wrap.className = "param" + ((field.contested || []).length ? " is-contested" : "");
    wrap.dataset.field = field.name;
    // Its caption is the line's tooltip: where a field is one line, the caption is
    // drawn under the field that has the focus alone.
    if (field.description) wrap.title = field.description;
    const group = isGroup(field, value);
    const options = choiceOptions(field);
    const kind = group ? "group" : (field.type === "enum" || field.options?.length) && options.length ? "enum"
        : field.type === "integer" ? "number" : field.type;
    wrap.dataset.kind = kind;

    if (kind === "group") {
        // A nested model: its own fields, in a group headed by its name and caption.
        const current = { ...(field.default || {}), ...(value || {}) };
        wrap.classList.add("param-group-wrap");
        wrap.innerHTML = `<fieldset class="param-group"><legend><span class="name">${esc(field.name)}</span><span class="val"></span></legend>${field.description ? `<div class="caption">${esc(field.description)}</div>` : ""}</fieldset>`;
        const set = wrap.querySelector("fieldset");
        const parts = {};
        // Its own fields as the server describes them (a range, a caption, a unit), or
        // where it does not, as their values are.
        const own = new Map((field.fields || []).map((f) => [f.name, f]));
        const names = own.size ? [...own.keys()] : Object.keys(current);
        for (const key of names) {
            const sub = current[key] ?? own.get(key)?.default;
            current[key] = sub;
            parts[key] = buildParamControl(own.get(key) || subField(key, sub), sub, {
                onStage: (name, next) => {
                    current[name] = next;
                    onStage(field.name, { ...current });
                },
            });
            parts[key].classList.add("sub");
            set.appendChild(parts[key]);
        }
        wrap.setValue = (next) => {
            Object.assign(current, next || {});
            for (const [key, part] of Object.entries(parts)) part.setValue(current[key]);
        };
        wrap._input = Object.values(parts)[0]?._input ?? null;
        return wrap;
    }

    wrap.innerHTML = headHtml(field);
    const val = wrap.querySelector(".val");

    if (kind === "enum") {
        wrap.insertAdjacentHTML("beforeend", choiceHtml(field, options));
        const select = wrap.querySelector(".param-choice");
        const set = (v) => {
            const at = options.findIndex((o) => String(o.value) === String(v));
            if (at >= 0) select.value = String(at);
            val.textContent = options[at]?.label ?? String(v ?? "");
        };
        select.onchange = () => {
            const chosen = options[Number(select.value)];
            val.textContent = chosen.label;
            onStage(field.name, chosen.value);
        };
        set(value);
        wrap.setValue = set;
        wrap._input = select;
    } else if (kind === "boolean") {
        wrap.insertAdjacentHTML("beforeend", `<input type="checkbox" class="param-tick" aria-label="${esc(field.name)}">`);
        const tick = wrap.querySelector(".param-tick");
        const set = (v) => { tick.checked = Boolean(v); val.textContent = tick.checked ? "yes" : "no"; };
        tick.onchange = () => { set(tick.checked); onStage(field.name, tick.checked); };
        set(value);
        wrap.setValue = set;
        wrap._input = tick;
    } else if (kind === "vector") {
        const numbers = Array.isArray(value) ? [...value] : [...(field.default ?? [])];
        wrap.insertAdjacentHTML("beforeend", vectorHtml(field, numbers));
        const boxes = [...wrap.querySelectorAll(".param-coord")];
        let current = numbers;
        for (const box of boxes) {
            box.oninput = () => {
                const n = Number(box.value);
                if (box.value === "" || !Number.isFinite(n)) return;
                current = [...current];
                current[Number(box.dataset.index)] = n;
                onStage(field.name, current);
            };
        }
        wrap.setValue = (next) => {
            current = Array.isArray(next) ? [...next] : current;
            boxes.forEach((box, i) => { if (Number(box.value) !== Number(current[i]) || box.value === "") box.value = shown(current[i]); });
        };
        wrap._input = boxes[0] ?? null;
    } else if (kind === "number") {
        wrap.insertAdjacentHTML("beforeend", numberHtml(field, value));
        const slider = wrap.querySelector(".param-slider");
        const box = wrap.querySelector(".param-number");
        const contested = () => {
            for (const button of wrap.querySelectorAll(".cand")) button.classList.toggle("active", Number(button.dataset.value) === Number(box.value));
        };
        // The slider says where it stopped; the box says it exactly.
        if (slider) {
            slider.oninput = () => {
                box.value = shown(slider.value);
                contested();
                onStage(field.name, Number(slider.value));
            };
        }
        // A number typed: staged as typed, the slider following as near as its steps go.
        box.oninput = () => {
            const n = Number(box.value);
            if (box.value === "" || !Number.isFinite(n)) return;
            if (slider) slider.value = String(n);
            contested();
            onStage(field.name, n);
        };
        wrap.setValue = (next) => {
            const n = Number(next);
            if (Number(box.value) !== n || box.value === "") box.value = shown(next);
            if (slider) slider.value = String(n);
            contested();
        };
        wrap.contested = contested;
        wrap._input = slider || box;
    } else {
        wrap.insertAdjacentHTML("beforeend", `<input type="text" class="param-text" aria-label="${esc(field.name)}">`);
        const box = wrap.querySelector(".param-text");
        box.value = value ?? "";
        box.oninput = () => onStage(field.name, box.value);
        // Not while it is being typed in: a draw of what was staged a moment before would
        // put the box back to it, and the keys typed since would be lost.
        wrap.setValue = (next) => {
            if (document.activeElement === box) return;
            if (box.value !== String(next ?? "")) box.value = next ?? "";
        };
        wrap._input = box;
        // A path's data (picks "svg") is typed, or read from an SVG file: every path's
        // data the file holds, one after the other, as the server reads one
        // (apothecary/badges/paths.py, of_svg). Nothing is sent but the data.
        if (field.picks === "svg") {
            box.insertAdjacentHTML("afterend", `<label class="param-file" title="Reads every path's data an SVG file holds into ${esc(field.name)}">SVG file…<input type="file" accept=".svg,image/svg+xml" hidden></label>`);
            wrap.querySelector(".param-file input").onchange = async (ev) => {
                const file = ev.target.files?.[0];
                if (!file) return;
                const text = await file.text();
                const data = [...text.matchAll(/\sd\s*=\s*(["'])([\s\S]*?)\1/g)].map((m) => m[2].trim()).filter(Boolean).join(" ");
                if (!data) { box.setCustomValidity(`${file.name} holds no path with data`); box.reportValidity(); return; }
                box.setCustomValidity("");
                wrap.setValue(data);
                onStage(field.name, data);
            };
        } else if (field.picks && onPick) {
            box.insertAdjacentHTML("afterend", `<button type="button" class="param-pick" aria-label="Choose ${esc(field.name)} in Characters" title="Opens Characters, and takes the character pressed there">☺</button>`);
            wrap.querySelector(".param-pick").onclick = () => onPick(field, (next) => wrap.setValue(next));
        }
    }

    // The candidates the part's sources disagree about: one press stages one.
    if ((field.contested || []).length) {
        wrap.insertAdjacentHTML("beforeend", candidatesHtml(field));
        for (const button of wrap.querySelectorAll(".cand")) {
            button.onclick = () => {
                const chosen = Number.isFinite(Number(button.dataset.value)) && button.dataset.value !== "" ? Number(button.dataset.value) : button.dataset.value;
                wrap.setValue(chosen);
                onStage(field.name, chosen);
            };
        }
        wrap.contested?.();
    }
    return wrap;
}

// Each field's path under `host`: its name, after its groups' names, joined by dots.
function pathOf(host, wrap) {
    const path = [];
    for (let p = wrap; p && p !== host; p = p.parentElement?.closest(".param[data-field]")) path.unshift(p.dataset.field);
    return path.join(".");
}

// Every path the part's own `fields` have, a nested model's field as "group.field".
function pathsOf(fields, under = "") {
    return (fields || []).flatMap((f) => [under + f.name, ...pathsOf(f.fields, `${under}${f.name}.`)]);
}

// The controls in `host` shown or hidden by the server's answer: `names` is the fields
// that apply (a nested model's as "group.field"), null where every field does. Only the
// part's own `fields` are judged; a control for anything else -- a parameter its text
// has and its model does not -- is always shown. The fields hidden, by their paths.
export function showApplying(host, fields, names) {
    const judged = new Set(pathsOf(fields));
    const applies = names ? new Set(names) : null;
    const hidden = [];
    for (const wrap of host.querySelectorAll(".param[data-field]")) {
        const path = pathOf(host, wrap);
        const off = !!applies && judged.has(path) && !applies.has(path);
        if (wrap.hidden !== off) wrap.hidden = off;
        if (off) hidden.push(path);
    }
    return hidden;
}

// A field's caption is drawn under it while one of its controls has the focus: the
// field wears `captioned`, and so does the group it stands in. The caption of the field
// the focus left is taken away, and this one's drawn, once a press is over and never
// during one: the fields under a caption move as it comes and goes, and a control that
// moved between the press and its release would not be clicked.
export function captionsFollowFocus(fields) {
    let pressedAt = -Infinity, due;
    const pressing = () => performance.now() - pressedAt < 4000;
    let named = [];  // the field captioned, by its name and its groups', outermost first
    const wearing = (param) => {
        const wear = new Set();
        for (let el = param; el && fields.contains(el); el = el.parentElement?.closest(".param")) wear.add(el);
        return wear;
    };
    const show = (param) => {
        const wear = wearing(param);
        named = [...wear].map((el) => el.dataset.field).reverse();
        for (const el of fields.querySelectorAll(".param.captioned")) if (!wear.has(el)) el.classList.remove("captioned");
        for (const el of wear) el.classList.add("captioned");
    };
    // The controls built afresh (a preset staged, a check answered) are the same
    // fields: the one captioned wears it again at once, so nothing under it moves.
    new MutationObserver(() => {
        let at = fields, found = null;
        for (const name of named) {
            found = [...at.querySelectorAll(".param")].find((el) => el.dataset.field === name && el.parentElement.closest(".param") === (at === fields ? null : at)) || null;
            if (!found) return;
            at = found;
        }
        for (const el of wearing(found)) el.classList.add("captioned");
    }).observe(fields, { childList: true, subtree: true });
    let waiting = null;
    const settle = () => { clearTimeout(waiting); pressedAt = -Infinity; if (due !== undefined) { show(due); due = undefined; } };
    // A press whose release the page never hears -- a drop-down's own list takes it --
    // is over at the click or the change it makes, or after a moment.
    const defer = (param) => { due = param; clearTimeout(waiting); waiting = setTimeout(settle, 1500); };
    fields.addEventListener("pointerdown", () => { pressedAt = performance.now(); });
    // After the release and the click it makes, never between them.
    const released = () => { clearTimeout(waiting); waiting = setTimeout(settle, 0); };
    fields.addEventListener("pointerup", released);
    fields.addEventListener("pointercancel", released);
    fields.addEventListener("click", settle);
    // A change ends a press only where a caption waits on it: the box the focus is
    // leaving says its change as the press on another control begins.
    fields.addEventListener("change", () => { if (due !== undefined) settle(); });
    fields.addEventListener("focusin", (ev) => {
        const param = ev.target.closest?.(".param") || null;
        if (pressing()) defer(param); else show(param);
    });
    fields.addEventListener("focusout", (ev) => {
        if (fields.contains(ev.relatedTarget)) return;
        if (pressing()) defer(null); else show(null);
    });
}

// Which control in `host` holds the focus, by its field and what it is, so the same
// one can take it again when the controls are built afresh.
export function focusedControl(host) {
    const el = document.activeElement;
    if (!el || !host.contains(el)) return null;
    const param = el.closest(".param[data-field]");
    if (!param) return null;
    const path = [];
    for (let p = param; p && p !== host; p = p.parentElement?.closest(".param[data-field]")) path.unshift(p.dataset.field);
    return { path, kind: el.className, index: el.dataset.index ?? null };
}

export function refocus(host, was) {
    if (!was) return false;
    let scope = host;
    for (const name of was.path) {
        scope = [...scope.querySelectorAll(".param[data-field]")].find((p) => p.dataset.field === name) || null;
        if (!scope) return false;
    }
    const selector = `.${was.kind.split(" ")[0]}${was.index !== null ? `[data-index="${was.index}"]` : ""}`;
    const el = scope.querySelector(selector);
    if (!el) return false;
    el.focus();
    return true;
}
