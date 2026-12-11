/* Sketches: one sketch built for one board and, asked, uploaded to a port -- and
 * raw images written to an Espressif chip with esptool.
 *
 * A sketch is parts/<name>/<name>.ino, an Arduino sketch; a firmware.json beside
 * it names the board it is built for by default (its FQBN), the libraries it
 * needs and a note. Or it is another toolchain module's -- a Rust Cargo project
 * whose firmware.json names its module -- listed beside them, and choosing it
 * chooses its module: it builds for the chip its project names, so the form
 * names no board. A sketch is always named with its toolchain -- its id,
 * esp32_blink@arduino, esp32_blink@rust-esp32 -- in its row, the asking and the
 * task's words, so two builds of one sketch are never mistaken for each other.
 * mountBuild() is the form that picks one, names the
 * board where it takes one, and compiles it (POST
 * /firmware/sketches/{id}/compile) or compiles and uploads it to a port, after
 * asking (.../upload): the Bench's, with a drop-down of the detected ports, and a
 * board's Machine's Flashing card, for its own port. Each is a task, followed in
 * a task log (`tasks`, widgets/tasks.js). mountRawFlash() is the Bench's esptool
 * section: images, one "offset path" per line, written to the chip on the
 * Bench's port (POST /firmware/esptool/flash), after asking.
 *
 * mountBuild(root, { base, tasks, say, port, suggest, onEnd, onPort }) returns
 * { load(status), compile(), upload(), choose(id), chooseNamed(name), chosen(), fqbn(),
 * port(), portFound(), enable(), destroy() }. `port` fixes the port (a Machine's); left out,
 * the form offers the detected ones, and a sketch chosen puts the port whose board is its
 * board in front, or one of its family; a port read as another board, or a machine's
 * controller, is not left chosen for it, and an upload to one chosen by hand says what the
 * port reads as. portFound() says whether a port of the sketch's board was found, ports()
 * how many ports were. chooseNamed takes an id or a part's
 * name (its Arduino sketch first). `suggest()` names the sketch to start from (what the
 * board should run, by its id); `onEnd(task, what)` is told how a compile or an
 * upload ended, `what` being { kind, sketch (its id), name, fqbn, target,
 * toolchain, label, port }; `onPort(port)` of a port chosen from the drop-down.
 */

import { esc } from "/static/board_text.js";
import { setReason, askFlash, forgetFlash, flashVerdict } from "/static/can.js";

const FQBN = /^[\w.\-]+:[\w.\-]+:[\w.\-]+(:[\w=,.\-]+)?$/;
let mounted = 0;  // a datalist needs an id, one per form on the page

async function call(base, path, opts = {}) {
    const r = await fetch(base + path, { headers: { "Content-Type": "application/json" }, ...opts });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof body.detail === "string" ? body.detail : (body.detail ? JSON.stringify(body.detail) : r.statusText));
    return body;
}

export function mountBuild(root, { base = "", tasks = null, say = null, port = null, suggest = null, onEnd = null, onPort = null } = {}) {
    const listId = `fqbn-list-${++mounted}`;
    root.innerHTML = `
<div class="bench-build">
    <div class="row"><span class="meta">sketch</span>
        <select class="sketch-select grow" aria-label="Sketch" title="A sketch under parts/: parts/&lt;name&gt;/&lt;name&gt;.ino, or a Rust Cargo project beside its part; choosing one chooses the toolchain that builds it"><option value="">— no sketches under parts/ —</option></select></div>
    <div class="sk-note note" hidden></div>
    <div class="row sk-board-row"><span class="meta">board</span>
        <input class="fqbn-input grow" list="${listId}" placeholder="arduino:avr:uno" spellcheck="false" aria-label="Board (FQBN)" title="The board to build for (its FQBN); the sketch's firmware.json names one"></div>
    <datalist id="${listId}"></datalist>
    <div class="row sk-port-row"><span class="meta">port</span>
        <select class="port-select grow" aria-label="Port" title="The port to upload to"><option value="">(none detected)</option></select></div>
    <div class="row">
        <button type="button" class="compile-btn" title="Build the sketch for the board; nothing is sent to a board">Compile</button>
        <button type="button" class="upload-btn" title="Build it, then write it to the board on the port (asks first)">Compile &amp; upload</button>
    </div>
</div>`;
    const $ = (sel) => root.querySelector(sel);
    const api = (path, opts) => call(base, path, opts);
    const post = (path, data) => api(path, { method: "POST", body: JSON.stringify(data ?? {}) });
    let sketches = [], status = null, alive = true, devices = [], fits = false;
    if (port) $(".sk-port-row").hidden = true;

    const idOf = (x) => x.id || `${x.name}@${x.toolchain || "arduino"}`;
    const sketchOf = (id) => sketches.find((x) => idOf(x) === id) || null;
    // The module that builds a sketch, from the status. One the status does not name
    // (a status that could not be asked) is not installed, and takes a board if it
    // is Arduino's.
    function moduleOf(s) {
        const id = (s && s.toolchain) || "arduino";
        const m = ((status && status.toolchains) || []).find((t) => t.id === id);
        return m || { id, label: id === "arduino" ? "Arduino" : id, ok: false, needs_board: id === "arduino" };
    }
    const needsBoard = (s) => moduleOf(s).needs_board;
    // A sketch's row: the sketch with its toolchain, and its board or its chip.
    const rowText = (x) => (needsBoard(x)
        ? `${idOf(x)}${x.fqbn ? " · " + x.fqbn : " · no default board"}`
        : `${idOf(x)} · ${x.target || "its project's chip"}`);

    function choose(id) {
        const s = sketchOf(id);
        if (!s) return false;
        $(".sketch-select").value = idOf(s);
        const board = needsBoard(s);
        $(".sk-board-row").hidden = !board;
        if (board && s.fqbn) $(".fqbn-input").value = s.fqbn;
        // The port whose board is the sketch's board, when one was found, else one of its
        // family: the board it is for. A port read as another board is not left chosen.
        if (!port) {
            const sel = $(".port-select");
            const by = (kind) => devices.find((d) => fitOf(d, s) === kind);
            const on = by("is") || by("like");
            if (on) sel.value = on.port;
            else if (fitOf(deviceOn(sel.value), s) === "other") sel.value = "";
            fits = Boolean(on);
        } else fits = false;
        const bits = [];
        if (!board) bits.push(`built by ${moduleOf(s).label} for ${s.target || "the chip its project names"}`);
        if (s.libraries && s.libraries.length) bits.push("libraries: " + s.libraries.join(", "));
        if (s.note) bits.push(s.note);
        $(".sk-note").hidden = !bits.length;
        $(".sk-note").textContent = bits.join(" — ");
        enable();
        return true;
    }
    const chosen = () => $(".sketch-select").value || null;
    const fqbn = () => $(".fqbn-input").value.trim();
    const portOf = () => port || $(".port-select").value || null;
    const deviceOn = (p) => devices.find((d) => d.port === p) || null;
    const readsAs = (d) => (d.printer ? (d.printer.firmware_name || "a printer") : (d.board_name || d.chip || "unknown"));
    const family = (f) => (f || "").split(":").slice(0, 2).join(":");
    // A found port's board against a sketch's: "is" its board, "like" it (the same family,
    // an Espressif chip for an Espressif build), "other" (a machine's controller, or a board
    // read as another), null where the port's board was not read.
    function fitOf(d, s) {
        if (!d || !s) return null;
        if (d.printer) return "other";
        const built = needsBoard(s) ? (FQBN.test(fqbn()) ? fqbn() : s.fqbn || "") : "";
        const wantEsp = /^esp/i.test(built || s.target || moduleOf(s).id.replace(/^rust-/, ""));
        const isEsp = Boolean(d.chip) || /^esp/i.test(d.fqbn || "");
        if (built && d.fqbn === built) return "is";
        if (wantEsp && isEsp) return "like";
        if (!d.fqbn && !d.chip) return null;
        if (built && d.fqbn && family(d.fqbn) === family(built)) return "like";
        return "other";
    }
    // What a compile or an upload is of, said as the task says it.
    function what(kind) {
        const s = sketchOf(chosen()), board = needsBoard(s);
        const target = board ? fqbn() : (s && s.target) || "its chip";
        return {
            kind, sketch: chosen(), name: s ? s.name : chosen(), toolchain: moduleOf(s).id,
            fqbn: board ? fqbn() : null, target, label: `${chosen()} (${target})`, port: portOf(),
        };
    }

    // What each button does, said as its tooltip; disabled, why first, and what to do.
    const COMPILE_TIP = "Build the sketch for the board; nothing is sent to a board";
    const UPLOAD_TIP = "Build it, then write it to the board on the port (asks first)";
    // Why a button is greyed is said by can.js, the page's reasons and the server's alike.
    function enable() {
        const s = sketchOf(chosen());
        const ok = !!s && !!moduleOf(s).ok;
        const busy = !!(tasks && tasks.running()) || !!(status && status.active_task && status.active_task.status === "running");
        const ready = ok && (!needsBoard(s) || FQBN.test(fqbn()));
        const why = !s ? "choose a sketch first"
            : !ok ? `${moduleOf(s).id === "arduino" ? "arduino-cli" : moduleOf(s).label} is not installed -- its Install, above, puts it in`
            : !ready ? "give the board to build for, its FQBN (arduino:avr:uno), first"
            : busy ? "a task is running -- wait for it, or Cancel it"
            : null;
        const to = portOf();
        const noPort = !why && !to
            ? (devices.length ? "no port found reads as this sketch's board -- choose the port to upload to first" : "choose the port to upload to first")
            : null;
        const on = port ? null : deviceOn(to);
        $(".port-select").title = on && fitOf(on, s) === "other"
            ? `${to} reads as ${readsAs(on)}, not the board this sketch is built for`
            : "The port to upload to";
        // What the server would refuse of a flash to this port (`can.flash`): a machine's
        // controller, a job holding the port; asked once per port, not on a timer.
        const flash = to ? flashVerdict(to) : null;
        const refused = !why && !noPort && flash && !flash.ok ? flash.why : null;
        if (to && flashVerdict(to) === null) askFlash(api, to).then((got) => { if (got && alive) enable(); });
        setReason($(".compile-btn"), why, COMPILE_TIP);
        setReason($(".upload-btn"), why || noPort || refused, UPLOAD_TIP);
    }

    async function load(given = null) {
        const [s, list] = await Promise.all([
            given ? Promise.resolve(given) : api("/firmware/status").catch(() => null),
            api("/firmware/sketches").catch(() => []),
        ]);
        // What the status says cannot be had is not asked for: the boards arduino-cli
        // knows need arduino-cli, and the ports need a module that finds them -- a tool
        // that is not there would answer each with a 503 in the console.
        const findsPorts = ((s && s.toolchains) || []).some((t) => t.ok && (t.can || []).includes("find ports"));
        const arduino = ((s && s.toolchains) || []).some((t) => t.id === "arduino" && t.ok);
        const [all, found] = await Promise.all([
            arduino ? api("/firmware/boards/all").catch(() => []) : Promise.resolve([]),
            port ? Promise.resolve(null)
                : findsPorts || !s ? api("/firmware/devices").catch(() => ({ devices: [] })) : Promise.resolve({ devices: [] }),
        ]);
        if (!alive) return;
        status = s; sketches = list;
        const had = chosen();
        $(".sketch-select").innerHTML = sketches.length
            ? sketches.map((x) => `<option value="${esc(idOf(x))}">${esc(rowText(x))}</option>`).join("")
            : '<option value="">— no sketches under parts/ —</option>';
        root.querySelector(`#${CSS.escape(listId)}`).innerHTML = all.map((b) => `<option value="${esc(b.fqbn)}">${esc(b.name)}</option>`).join("");
        if (found) {
            const sel = $(".port-select"), was = sel.value;
            devices = (found.devices || []).map((v) => v.device);
            sel.innerHTML = devices.length
                ? devices.map((d) => `<option value="${esc(d.port)}">${esc(d.port)} — ${esc(d.printer ? (d.printer.firmware_name || "printer") : (d.board_name || d.chip || "unknown"))}</option>`).join("")
                    + '<option value="" hidden>— choose the port —</option>'
                : '<option value="">(none detected)</option>';
            if (devices.some((d) => d.port === was)) sel.value = was;
        }
        const want = (had && sketchOf(had) && had) || (suggest && suggest()) || (sketches[0] && idOf(sketches[0]));
        if (!want || !choose(want)) enable();
    }

    async function run(kind, request) {
        if (!tasks) return null;
        const doing = what(kind);
        const ending = tasks.start(request);
        enable();
        const task = await ending;
        if (doing.port) forgetFlash(doing.port);  // the board on it may be another now
        enable();
        if (task && onEnd) onEnd(task, doing);
        return task;
    }
    // The request's board: an Arduino sketch's FQBN; none for another module's.
    const body = (s, extra = {}) => (needsBoard(s) ? { fqbn: fqbn(), ...extra } : { ...extra });
    function compile() {
        const s = sketchOf(chosen());
        if (!s || (needsBoard(s) && !FQBN.test(fqbn()))) { if (say) say("Compile: choose a sketch and a board (FQBN) first", "error"); return null; }
        return run("compile", () => post(`/firmware/sketches/${encodeURIComponent(chosen())}/compile`, body(s)));
    }
    function upload() {
        const to = portOf(), s = sketchOf(chosen());
        if (!s || (needsBoard(s) && !FQBN.test(fqbn())) || !to) { if (say) say("Upload: choose a sketch, a board (FQBN) and a port first", "error"); return null; }
        // A port read as another board than the sketch's is said in the question.
        const on = port ? null : deviceOn(to);
        const other = on && fitOf(on, s) === "other"
            ? `\n\n${to} reads as ${readsAs(on)}, and this is built for ${what("upload").target}.` : "";
        if (!confirm(`Compile and upload "${chosen()}" to ${to}?${other}`)) { if (say) say(`Upload was asked and answered Cancel. Nothing is sent to ${to}.`, "success"); return null; }
        return run("upload", () => post(`/firmware/sketches/${encodeURIComponent(chosen())}/upload`, body(s, { port: to })));
    }

    $(".compile-btn").onclick = () => compile();
    $(".upload-btn").onclick = () => upload();
    const sketchEl = $(".sketch-select");
    sketchEl.addEventListener("change", () => choose(sketchEl.value));
    const fqbnEl = $(".fqbn-input");
    fqbnEl.addEventListener("input", enable);
    const portEl = $(".port-select");
    portEl.addEventListener("change", () => { enable(); if (onPort) onPort(portOf()); });

    // A sketch by its id, or by its part's name (an Arduino one first): the id chosen, or null.
    function chooseNamed(name) {
        const named = sketches.filter((x) => x.name === name);
        const s = sketchOf(name) || named.find((x) => moduleOf(x).id === "arduino") || named[0];
        return s && choose(idOf(s)) ? idOf(s) : null;
    }

    return {
        load, compile, upload, choose, chooseNamed, chosen, fqbn, enable,
        port: portOf,
        portFound: () => fits,
        ports: () => devices.length,
        setStatus(s) { status = s; enable(); },
        destroy() { alive = false; root.innerHTML = ""; },
    };
}

// esptool's raw flash: the images, one "offset path" per line, written to the
// chip on `port()` -- the Bench's port drop-down.
export function mountRawFlash(root, { base = "", tasks = null, say = null, port = () => null } = {}) {
    root.innerHTML = `
<div class="bench-raw">
    <div class="row">
        <span class="meta">chip</span><input class="esp-chip" value="auto" spellcheck="false" aria-label="Chip" title="esptool's chip name, or auto">
        <span class="meta">baud</span><input class="esp-baud" type="number" value="460800" aria-label="Baud" title="The flashing baud rate">
    </div>
    <textarea class="esp-images" rows="2" spellcheck="false" aria-label="Images" placeholder="0x10000 build/firmware/app.bin" title="One image per line: its flash offset, then its path relative to the repository"></textarea>
    <div class="row">
        <label title="Erase the whole flash before writing"><input type="checkbox" class="esp-erase"> erase flash first</label>
        <span class="grow"></span>
        <button type="button" class="esp-flash-btn" title="Write the images to the chip on the Bench's port (asks first)">Flash</button>
    </div>
    <div class="esp-note note"></div>
</div>`;
    const $ = (sel) => root.querySelector(sel);
    let status = null;
    const RAW_TIP = "Write the images to the chip on the Bench's port (asks first)";

    function images() {
        return $(".esp-images").value.split("\n").map((line) => line.trim()).filter(Boolean).map((line) => {
            const [offset, ...rest] = line.split(/\s+/);
            return { offset, path: rest.join(" ") };
        });
    }
    // esptool is one of the Arduino module's tools.
    const esptool = () => ((status && status.toolchains) || []).some((m) => m.id === "arduino" && (m.tools || []).some((t) => t.name === "esptool" && t.ok));
    function enable() {
        const busy = !!(tasks && tasks.running()) || !!(status && status.active_task && status.active_task.status === "running");
        const to = port(), flash = to ? flashVerdict(to) : null;
        if (to && flash === null) askFlash((path) => call(base, path), to).then((got) => { if (got) enable(); });
        const why = !esptool() ? "esptool is not installed -- see the note below"
            : !to ? "choose a port on the Bench first"
            : busy ? "a task is running -- wait for it, or Cancel it"
            : flash && !flash.ok ? flash.why
            : null;
        setReason($(".esp-flash-btn"), why, RAW_TIP);
        $(".esp-note").textContent = status && !esptool() ? "esptool not found: uv tool install esptool, or install the esp32 core (it bundles one)." : "";
    }
    async function flash() {
        const to = port(), list = images();
        if (!to) { if (say) say("Raw flash: choose a port on the Bench first", "error"); return null; }
        if (!list.length || list.some((i) => !i.path)) { if (say) say("Raw flash: one image per line, its offset and its path", "error"); return null; }
        const erase = $(".esp-erase").checked;
        if (!confirm(`Flash ${list.length} image(s) to ${to}${erase ? " after erasing" : ""}?`)) { if (say) say(`Raw flash was asked and answered Cancel. Nothing is sent to ${to}.`, "success"); return null; }
        if (!tasks) return null;
        const ending = tasks.start(() => call(base, "/firmware/esptool/flash", {
            method: "POST",
            body: JSON.stringify({ port: to, chip: $(".esp-chip").value.trim() || "auto", baud: Number($(".esp-baud").value) || 460800, erase, images: list }),
        }));
        enable();
        const task = await ending;
        forgetFlash(to);
        enable();
        return task;
    }
    $(".esp-flash-btn").onclick = () => flash();
    return { flash, images, enable, setStatus(s) { status = s; enable(); }, destroy() { root.innerHTML = ""; } };
}
