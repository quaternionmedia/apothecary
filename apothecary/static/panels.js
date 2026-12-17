/* Panels: the page's windows, laid out by GoldenLayout.
 *
 * The world and every window the page registers are components of one GoldenLayout
 * (vendor/golden-layout): each its own window, in a stack of tabs, a person drags
 * anywhere, splits beside another, maximises or closes. There is no other system of
 * panels. The module names no window of the page's: the page gives it the windows a
 * remembered layout may hold (`known`), those made for the moment and never
 * remembered (`transient`), and its own layout (`defaultRoot`); each has a default.
 * A window registered that is in neither list is lost from a remembered layout, so
 * registering one says so on the console.
 *
 * Where a window opens when it is not in the layout is its `home`: "column", the one
 * column beside the world, right under the window it follows (`after`), where the
 * windows following that one share a stack -- a stack of its own while the column has
 * fewer than `columnStacks`, else a tab beside the window it follows, unless that one
 * has a least height (below), which a tab in front of it would hide; "tabs", the
 * stack where the other tabbed windows are; "beside", next to the world (below); or
 * another window's id, a tab beside it, else beside a window open with the same home.
 * The page may open a window somewhere else than its home for once (open's `at`). A
 * `loud` window's tab and frame say so, and it must be seen: wherever it is placed --
 * opened, registered, or kept open as a view is laid out -- it is the front tab of its
 * stack. The world's stack maximised is the world alone (the tilde); again, everything
 * back.
 *
 * Beside the world there is one stack of windows: a window whose home is "beside" is a
 * tab of the stack in the world's row that holds one already. With none there, it is a
 * stack of its own next to the world, its room taken from the world's: BESIDE per cent
 * of the row at most, and never so much that the world is narrower than WORLD_LEAST
 * pixels. Where the world cannot spare BESIDE_LEAST pixels, it is a tab of the stack
 * next to the world instead -- the tallest, where a column stands there, that holds no
 * window with a least height.
 *
 * Under the world there is one stack too: a window whose home is "under" is a stack of
 * its own under the world, the world's own column, its room taken from the world's
 * height (UNDER per cent at most, half the world's at most), or a tab of the stack
 * under it that holds one already. The world and what is docked under it stand in its
 * row as the world alone did: a window beside the world stands beside that column, and
 * the last window under the world closed, the world is alone in its row again, as wide
 * as the column was.
 *
 * A window may have a least height (`least`, pixels, its stack's tabs included): where
 * it stands in a column, its stack is given that much as the window opens or a view is
 * laid out, from the stacks beside it, while they keep the height of their tabs.
 *
 * A window the page says has nothing to show (setEmpty) gives its room away: in front
 * of one that has something, it gives that one the front; a stack of nothing but
 * empty windows, in a column, is minimised to its tabs, and has its height back when
 * one of them has something to show, is opened, or has its tab pressed. What is
 * remembered is the height it had.
 *
 * A window that does not apply to what is selected (setApplies, the page's answer)
 * is greyed, saying why, in one sentence: its tab, its entry in ⊞ Windows and in a
 * stack's +, which is pressed and opens it all the same, and the window itself, which
 * says the sentence in place of its own content, or over it where the page keeps that.
 *
 * A view is a named arrangement of windows, written in their ids (resolveView), and
 * may name the window it cannot be laid out without (`requires`). Every stack but the
 * world's wears a + listing every window by its group; fillMenu draws the same into
 * a menu of the page's, and fillViews the views into another.
 *
 * What a person did to the layout is remembered per browser, without the windows
 * made for the moment, and a remembered layout the page cannot read is ignored. A
 * stack is remembered at its own size, not with what it has borrowed or given for the
 * moment -- but a held stack at the size it is held at. A column or a row sized by hand
 * is remembered as sized: opened again it stands as it was dragged while its windows
 * fill, until they hold what they held when it was sized and then hold something else,
 * or until a person works in one of its windows.
 *
 * Each window's element is a `section.panel[data-panel=<id>]`: a pinned bar
 * (pinnedSlot) above a body that scrolls. The element outlives its component:
 * closed and opened again, the same element, with what it holds, is shown.
 *
 * Windows take room from the world, down to WORLD_LEAST pixels of it each way, and give
 * it back. Height: in the world's own column the world is a stack that holds nothing
 * and gives all it has above that floor, so a window docked under it follows what it
 * holds as one in any column does. Width: in the world's row, a stack or a column whose
 * front windows hold a control that their width cuts off -- a button at the end of a
 * row that does not wrap, a box in a wide table -- borrows what shows it from the world,
 * and gives it back when they hold none. Words and pictures wider than the window borrow
 * nothing: a log's long line is scrolled to, and the world is not narrowed for it. Only
 * the world gives width. A row sized by hand stands until what its windows hold
 * changes.
 *
 * A window is moved where its column has no room left to give. Two windows are: one
 * whose ask its column cannot meet, and, where the page asks for it (`moveOpened`),
 * one just opened (open, within OPENED_FOR ms,
 * and not in the wake of a press in another window) that its column can give less than
 * OPENED_LEAST pixels while it holds more -- opened as a sliver. One that opens with
 * room to work in and scrolls for the rest stays where it opens. It goes beside the world, else under it, as a window whose home that is --
 * but only where what it needs is met whole, never over a window that was itself moved
 * there, that is loud, asks or is held, and never while the pointer is over it. It goes
 * back when its own column has room for what it needs: a tab of the stack it left, at
 * the place it had among its tabs and in front; where that stack is gone, a stack of
 * its own at the place it had in its column. One moved for its ask goes back as soon as
 * it asks no more. Where the column is gone it stays, and so it does where a person
 * drags it elsewhere: it is then where a person put it. What was moved is remembered
 * with the layout, so a reload finds it where it stood and it still goes back.
 *
 * A window may ask for room (ask, or a `panels:ask` event from an element in it): the
 * element must be seen. While that window is the front of its stack, its stack is given
 * the height of its tabs, its pinned bar and that element before any other window of the
 * column is served -- from the stacks that show more than they hold, then from every
 * other, the window in use too, each keeping GIVER_LEAST pixels, and where that is
 * still short each down to its tabs -- and its body is
 * scrolled to the element, once. The ask stands while the element is shown, and ends
 * when it is hidden or taken away, when the window asks for another or for none, or
 * when a person sizes the column by hand.
 *
 * A stack may be held (hold, or the mark in its header beside the +): it keeps the
 * size it has while the others react. A held stack neither borrows nor gives as
 * windows follow what they hold, gives nothing to a window's ask, is not minimised for
 * being empty and is not put aside. What it had borrowed when it was held it keeps
 * while it is held, and gives back when it is let go. A person still sizes it by its
 * splitter. Held stacks are remembered
 * with the layout.
 *
 * See-through (seeThrough), the world is laid under the whole layout rather than in
 * its own window alone, and every other window lets it show through: the host wears
 * `see-through` and `--window-opacity`, how opaque the page's styles draw a window
 * then. The world's element is told where its window stands in it (`--frame-left`,
 * `-top`, `-right`, `-bottom`) and so is the page (onFrame), which frames its view
 * on that window, so what the world's window shows is what it showed -- or on the
 * whole layout while another window is maximised over it. Off, the
 * world is as big as its window again. ⊞ Windows wears the switch and the opacity
 * when the page gives fillMenu its own (`seeThrough`).
 */

import { GoldenLayout, ItemType, LayoutConfig, ResolvedItemConfig } from "golden-layout";
import { setReason } from "./can.js";
import { mayAct, takes } from "./keys.js";

const TILDE_KEYS = new Set(["`", "~"]);
const WORLD = "world";
const HOMES = new Set(["column", "tabs", "beside", "under"]);
// A window opened beside the world takes this share of the world's row (per cent) at
// most, and half the world's at most.
const BESIDE = 28;
// The least a window opened beside the world leaves the world (pixels): enough to see a
// machine and select a piece in it.
const WORLD_LEAST = 400;
// The least room a stack beside the world is opened with (pixels); with less to spare,
// the window is a tab next to the world.
const BESIDE_LEAST = 280;
// A window docked under the world takes this share of the world's height (per cent)
// at most, and half the world's at most.
const UNDER = 26;
// How low a stack goes, its tabs and a sliver: the height a minimised one is given.
const LOWEST = 40;
// How narrow a column goes when every stack of it is put aside, pixels.
const ASIDE_WIDE = 150;

const LAYOUT_SETTINGS = {
    settings: { showPopoutIcon: false, constrainDragToContainer: true, reorderEnabled: true },
    // A stack's own ✕ is hidden by the page's CSS, not turned off here: turned off, no
    // window alone in its stack could be closed by its tab's ✕ either.
    header: { popout: false, maximise: "Maximise", minimise: "Restore", close: "Close", tabDropdown: "More tabs" },
    // The least a window is dragged down to: its tab and a sliver of it, never nothing.
    dimensions: { borderWidth: 6, headerHeight: 26, defaultMinItemWidth: "160px", defaultMinItemHeight: `${LOWEST}px` },
};
// The page's own layout when it gives none: the world alone in a row, where every
// window opens at its home.
const WORLD_ONLY = {
    type: "row",
    content: [{ type: "stack", header: { show: false }, content: [{ type: "component", componentType: WORLD, id: WORLD, title: "World", isClosable: false }] }],
};
// Every component type a layout names.
function typesIn(item, out = new Set()) {
    if (!item) return out;
    if (item.type === "component") out.add(item.componentType);
    for (const c of item.content || []) typesIn(c, out);
    return out;
}

// A resolved layout with the transient components and anything this page does not
// register taken out, and the stacks and rows they leave empty; null when no world
// is left in it (nothing to lay the rest around). A stack keeps the window it had in
// front, wherever that window now stands in it.
function kept(config, known, transient) {
    let world = false;
    const walk = (item) => {
        if (item.type === "component") {
            if (item.componentType === WORLD) world = true;
            return known.has(item.componentType) && !transient.has(item.componentType) ? item : null;
        }
        const content = (item.content || []).map(walk).filter(Boolean);
        if (!content.length) return null;
        const out = { ...item, content };
        // The world's window has no tab, whatever a layout says.
        if (item.type === "stack" && content.some((c) => c.componentType === WORLD)) out.header = { ...(item.header || {}), show: false };
        if (item.type === "stack" && typeof item.activeItemIndex === "number") {
            const front = (item.content || [])[item.activeItemIndex];
            const at = front ? content.indexOf(front) : -1;
            out.activeItemIndex = at >= 0 ? at : 0;
        }
        return out;
    };
    const root = config && config.root ? walk(config.root) : null;
    return root && world ? { ...config, root } : null;
}

export function mountPanels({ host, world, storageKey = "apothecary.layout", known = [], transient = [], defaultRoot = WORLD_ONLY, columnStacks = 4, onWorldAlone = null, moveOpened = false } = {}) {
    const records = new Map();  // id -> the panel: its element, its body, its callbacks
    const fronters = [];        // told of each window coming in front of its stack, or leaving it
    const closers = [];         // told of each window closed, other than by a view laid out
    const viewers = [];         // told of each view laid out
    // The windows made for the moment, never remembered, so a reload does not bring
    // back an empty one.
    const TRANSIENT = new Set(transient);
    const DEFAULT_LAYOUT = { ...LAYOUT_SETTINGS, root: defaultRoot };
    const knownTypes = new Set([WORLD, ...typesIn(defaultRoot), ...TRANSIENT, ...known]);
    const layout = new GoldenLayout(host);
    // The host is the page's main row, not the body: its size follows the window, the
    // simulated machines' banner and the status line, and the layout follows it.
    layout.resizeWithContainerAutomatically = true;

    // What a window's tab says of it: its hint, and while it is greyed, why first.
    const tipOf = (r) => (r.off ? `Greyed: ${r.off}. ${r.hint || r.title}` : r.hint || r.title);

    function record(id) {
        let r = records.get(id);
        if (r) return r;
        const el = document.createElement("section");
        el.className = "panel";
        el.dataset.panel = id;
        const pinned = document.createElement("div");
        pinned.className = "panel-pinned";
        const slot = document.createElement("div");
        slot.className = "panel-body-slot";
        el.append(pinned, slot);
        r = { id, title: id, tab: null, hint: null, flag: null, home: null, after: null, group: null, loud: false, empty: false, off: null, least: 0, ask: null, askScroll: false, opened: 0, waitsLeave: false, el, slot, mount: null, filled: true, open: false,
              registered: false, container: null, onClose: null, onOpen: null, releasing: false };
        records.set(id, r);
        return r;
    }

    // The world's component holds the world itself; every other one its panel's element.
    function factory(container, state) {
        const id = container.componentType;
        if (id === WORLD) {
            container.element.classList.add("world-window");
            container.element.appendChild(world);
            watchWorld(container.element);
            return;
        }
        const r = record(id);
        r.container = container;
        r.open = true;
        container.element.classList.add("panel-window");
        container.element.appendChild(r.el);
        // A tab says whose it is, and double-clicked maximises its stack (again, restores).
        const markTab = (tab) => {
            if (!tab || !tab.element) return;
            tab.element.dataset.panel = id;
            wearGroup(tab.element, r.group);
            tab.element.classList.toggle("loud", r.loud);
            tab.element.classList.toggle("empty", r.empty);
            tab.element.classList.toggle("off", !!r.off);
            if (r.flag) tab.element.classList.add(r.flag);
            tab.element.title = tipOf(r);
            if (!tab.element.dataset.maximises) {
                tab.element.dataset.maximises = "dblclick";
                tab.element.addEventListener("dblclick", () => tab.contentItem?.parentItem?.toggleMaximise());
                tab.element.addEventListener("click", () => { const stack = tab.contentItem?.parentItem; gaveFront.delete(stack); if (minimised.has(stack)) unminimise(stack); if (aside.delete(stack)) layAsideUp(stack?.parent); });
            }
        };
        markTab(container.tab);
        container.on("tab", markTab);
        wearGroup(container.element, r.group);
        container.element.classList.toggle("loud", r.loud);
        const shown = () => {
            if (r.mount && r.registered) { const mount = r.mount; r.mount = null; mount(r.slot); r.filled = true; return; }
            if (r.filled && r.onOpen) r.onOpen();
        };
        container.on("shown", shown);
        // Whoever asked (onFront) is told as the window comes in front of its stack and
        // as another takes its place.
        container.on("shown", () => { for (const fn of fronters) fn(id, true); });
        container.on("hide", () => { for (const fn of fronters) fn(id, false); });
        if (container.visible) Promise.resolve().then(() => { if (r.container === container && container.visible && r.mount) shown(); });
        container.on("beforeComponentRelease", () => {
            if (r.container !== container) return;
            giveBackRoom(container.parent);
            r.container = null;
            r.open = false;
            r.el.remove();
            if (!r.releasing && r.onClose) r.onClose();
            // Closed by its ✕ or by the page, not by a view laid out over it.
            if (!r.releasing) for (const fn of closers) fn(id);
        });
    }
    for (const id of knownTypes) layout.registerComponentFactoryFunction(id, factory);

    // ---- see-through windows ----------------------------------------------------
    // Declared before the layout is first laid out, which makes the world's window.
    let through = null;      // { opacity } while see-through, else null
    let worldWindow = null;  // the world's window's element, where it stands now
    let framed = "null";     // the frame last told, so each is told once
    let laidUnder = false;   // the world's element wears the styles below
    const framers = [];
    const FRAME_SIDES = ["left", "top", "right", "bottom"];
    const watcher = window.ResizeObserver ? new ResizeObserver(() => frameWorld()) : null;
    watcher?.observe(host);
    function watchWorld(el) {
        if (worldWindow && worldWindow !== el) watcher?.unobserve(worldWindow);
        worldWindow = el;
        watcher?.observe(el);
        frameWorld();
    }
    // Where the world's window stands in the layout (`x`, `y`: the world's element is laid
    // that far up and left of it) and the frame the view is drawn in, in pixels of the
    // world's element laid under the layout: the world's window -- or, while another
    // window is maximised over it, which GoldenLayout lays out of sight, the whole layout.
    // Null while not see-through, or while the world's window has no size.
    function frameOf() {
        if (!through || !worldWindow?.isConnected) return null;
        const whole = host.getBoundingClientRect(), own = worldWindow.getBoundingClientRect();
        if (!(own.width > 0 && own.height > 0 && whole.width > 0 && whole.height > 0)) return null;
        const x = own.left - whole.left, y = own.top - whole.top;
        const covered = !!host.querySelector(".lm_maximised") && !isWorldAlone();
        const frame = covered ? { x: 0, y: 0, width: whole.width, height: whole.height } : { x, y, width: own.width, height: own.height };
        return { x, y, frame, fullWidth: whole.width, fullHeight: whole.height };
    }
    // The world laid under the whole layout, or back in its window; the page told the
    // frame of its view whenever that changed.
    function frameWorld() {
        const f = frameOf();
        if (f) {
            Object.assign(world.style, {
                position: "absolute", left: `${-f.x}px`, top: `${-f.y}px`, right: "auto", bottom: "auto",
                width: `${f.fullWidth}px`, height: `${f.fullHeight}px`,
            });
            const { frame } = f;
            const inset = { left: frame.x, top: frame.y, right: f.fullWidth - frame.x - frame.width, bottom: f.fullHeight - frame.y - frame.height };
            for (const side of FRAME_SIDES) world.style.setProperty(`--frame-${side}`, `${inset[side]}px`);
            laidUnder = true;
        } else if (laidUnder) {
            for (const k of ["position", "left", "top", "right", "bottom", "width", "height"]) world.style[k] = "";
            for (const side of FRAME_SIDES) world.style.removeProperty(`--frame-${side}`);
            laidUnder = false;
        }
        const told = f ? { ...f.frame } : null;
        const key = JSON.stringify(told);
        if (key === framed) return;
        framed = key;
        for (const fn of framers) fn(told);
    }
    function seeThrough(on, opacity) {
        const level = Math.min(1, Math.max(0.05, Number(opacity) || (through ? through.opacity : 1)));
        through = on ? { opacity: level } : null;
        host.classList.toggle("see-through", !!through);
        if (through) host.style.setProperty("--window-opacity", String(level));
        else host.style.removeProperty("--window-opacity");
        frameWorld();
    }

    let remembered = null;
    try { remembered = JSON.parse(localStorage.getItem(storageKey) || "null"); } catch (e) { remembered = null; }
    const start = (remembered && kept(remembered, knownTypes, TRANSIENT)) || null;
    // Laid out from what this browser remembered: a panel it left out was closed, and
    // stays closed when the page registers it, until it is opened -- unless the page
    // had no such panel when the layout was remembered (`panels`), which opens at home.
    let fromMemory = !!start;
    const rememberedPanels = new Set((start && Array.isArray(start.panels)) ? start.panels : []);
    try {
        layout.loadLayout(start ? LayoutConfig.fromResolved(start) : DEFAULT_LAYOUT);
    } catch (e) {
        console.warn("The remembered layout could not be read; the page's own is laid out instead.", e);
        layout.loadLayout(DEFAULT_LAYOUT);
        fromMemory = false;
    }

    // Remembered a moment after a change, so a drag is saved once; and at once when
    // the page goes, so a window closed just before a reload stays closed.
    let saving = null;
    // The layout as it stands, as it is remembered: null when none can be.
    function remembering() {
        const raw = JSON.parse(JSON.stringify(layout.saveLayout()));
        ownSizesIn(raw.root, layout.rootItem);
        const out = kept(raw, knownTypes, TRANSIENT);
        if (!out) return null;
        unminimisedIn(out.root);
        out.sized = sizedThen();
        out.moved = [...moved].filter(([id, m]) => !TRANSIENT.has(id) && m.to?.parent)
            .map(([id, m]) => ({ id, why: m.why, at: m.at, index: m.index, stackAt: m.stackAt, mates: m.mates, others: m.others }));
        out.held = [...held].filter((st) => st.parent).flatMap((st) => st.contentItems.map((c) => c.id)).filter((id) => !TRANSIENT.has(id));
        out.panels = [...records.values()].filter((r) => r.registered && !TRANSIENT.has(r.id)).map((r) => r.id);
        return JSON.stringify(out);
    }
    function save() {
        saving = null;
        try {
            const out = remembering();
            if (out) localStorage.setItem(storageKey, out);
        } catch (e) { /* private window, blocked storage: the layout still works */ }
    }
    function remember() {
        if (!saving) saving = setTimeout(save, 200);
    }
    const flush = () => { if (saving) { clearTimeout(saving); save(); } };
    layout.on("stateChanged", remember);
    // A window moved past the world's, which moves it and leaves its size, is seen here.
    layout.on("stateChanged", frameWorld);
    window.addEventListener("pagehide", flush);

    const item = (id) => layout.findFirstComponentItemById(id);
    const moved = new Map();  // id -> where a window moved for room came from (see relocate)
    const worldStack = () => item(WORLD)?.parentItem || null;
    // The stacks a remembered layout held, held again once the layout is laid out.
    const heldThen = fromMemory && Array.isArray(start.held) ? start.held : [];
    const sizedThenRead = fromMemory && Array.isArray(start.sized) ? start.sized : [];
    const movedThen = fromMemory && Array.isArray(start.moved) ? start.moved : [];
    queueMicrotask(() => {
        for (const o of movedThen) {
            const to = item(o?.id)?.parentItem;
            if (to && Array.isArray(o.mates) && Array.isArray(o.others)) moved.set(o.id, { ...o, to });
        }
        for (const id of heldThen) hold(item(id)?.parentItem, true);
        for (const o of sizedThenRead) {
            const stack = item(o?.of)?.parentItem;
            let parent = stack?.parent;
            while (parent && !(o.row ? parent.isRow : parent.isColumn)) parent = parent.parent;
            if (parent && typeof o.held === "string") sizedBefore.set(parent, { bare: o.held });
        }
    });
    // A window dropped on the world's left, right, top or bottom is a stack of its own
    // made with the world's stack's header -- hidden -- and would have no tab to drag,
    // close or find it by. While a drop is made on it, the world's stack hands new
    // stacks the layout's own header; at any other time (saving the layout) its own.
    function tabsForDrops() {
        const ws = worldStack();
        if (!ws || ws.apothecaryDrops) return;
        ws.apothecaryDrops = true;
        const drop = ws.onDrop;
        ws.onDrop = function (contentItem, area) {
            const own = this.createHeaderConfig;
            this.createHeaderConfig = () => undefined;
            try { return drop.call(this, contentItem, area); } finally { this.createHeaderConfig = own; }
        };
    }
    tabsForDrops();
    layout.on("stateChanged", tabsForDrops);
    const isWorldAlone = () => !!worldStack()?.isMaximised;
    // Where the world stands in its row: its stack, or the column it stands in with
    // nothing but windows docked under it (home "under").
    const homeUnder = (id) => records.get(id)?.home === "under" || moved.get(id)?.at === "under";
    const docked = (c) => c.isStack && c.contentItems.every((ci) => homeUnder(ci.id));
    function worldSpot() {
        const ws = worldStack(), col = ws?.parent;
        return col?.isColumn && col.contentItems.every((c) => c === ws || docked(c)) ? col : ws;
    }
    // The column the world stands in, made for it where it stands in a row: what a
    // window docked under it is added to. GoldenLayout does the same for a window
    // dropped on the world's foot, and folds the column back into the world's stack
    // once the world is alone in it.
    function columnForTheWorld() {
        rowForTheWorld();
        const ws = worldStack();
        if (!ws) return null;
        if (ws.parent?.isColumn) return ws.parent;
        const row = ws.parent;
        const column = layout.createContentItem(ResolvedItemConfig.createDefault(ItemType.column), ws);
        row.replaceChild(ws, column);
        column.addChild(ws, 0, true);
        ws.size = 100;
        return column;
    }

    // A window added to a stack of tabs (at `index`, else after its last), in front only
    // when `front`.
    function addTab(stack, config, front, index = undefined) {
        const before = stack.getActiveComponentItem();
        stack.addItem(config, index);
        if (!front && before) stack.setActiveComponentItem(before, false);
    }
    // The stack of windows beside the world: one in the world's row holding a window
    // whose home is "beside", or one moved there for room (not `except`), the nearest
    // the world where there are two.
    function besideStack(except) {
        const ws = worldSpot(), row = ws?.parent;
        if (!row?.isRow) return null;
        const at = row.contentItems.indexOf(ws);
        const beside = (c) => c !== ws && c.isStack && c.contentItems.some((ci) => ci.id !== except && (records.get(ci.id)?.home === "beside" || moved.get(ci.id)?.at === "beside"));
        const far = (c) => Math.abs(row.contentItems.indexOf(c) - at);
        return row.contentItems.filter(beside).sort((a, b) => far(a) - far(b))[0] || null;
    }
    // A stack holding a window that must stay in view: one with a least height.
    const holdsLeast = (s) => s.contentItems.some((ci) => records.get(ci.id)?.least > 0);
    // The stack next to the world, on its right (else its left): itself, or the tallest
    // stack of the column standing there, the first of two as tall -- never one holding
    // a window that must stay in view (a least height), while there is another.
    function nextToTheWorld() {
        const ws = worldSpot(), row = ws?.parent;
        if (!row?.isRow) return null;
        const at = row.contentItems.indexOf(ws);
        const next = row.contentItems[at + 1] || row.contentItems[at - 1];
        if (!next) return null;
        if (next.isStack) return next;
        const height = (s) => s.element.getBoundingClientRect().height;
        const stacks = stacksOf(next);
        const free = stacks.filter((s) => !holdsLeast(s));
        return (free.length ? free : stacks).reduce((best, s) => (!best || height(s) > height(best) ? s : best), null);
    }

    // Where a panel opens when it is not in the layout: its home, or `home` given for
    // this once. Added to a stack of tabs, it is in front only when `front` (opened by a
    // person), so a panel the page registers does not take the place of the one a
    // person was reading -- a loud one always, as it must be seen. Then every window
    // keeps its least height.
    function addAt(r, front = true, home = r.home) {
        placeAt(r, front || r.loud, home);
        keepLeast();
    }
    function placeAt(r, front, home) {
        const config = { type: "component", componentType: r.id, id: r.id, title: r.tab || r.title };
        const tabbed = [...records.values()].filter((o) => o.id !== r.id && o.registered && o.home === "tabs" && item(o.id));
        // A window whose home is another one goes beside it, else beside a window open
        // with the same home (an Airgap section beside another, the Airgap closed).
        const kin = (o) => o.id !== r.id && o.home === home && item(o.id);
        const beside = !HOMES.has(home) && home !== r.id
            ? item(home) || item([...records.values()].find(kin)?.id) : null;
        if ((home === "tabs" && tabbed.length) || beside) {
            const stack = (beside || item(tabbed[0].id)).parentItem;
            // Beside its home panel, else after the stack's last tab.
            addTab(stack, config, front, beside ? stack.contentItems.indexOf(beside) + 1 : undefined);
            return;
        }
        // A component's stack is its parentItem; a stack's row or column, its parent.
        if (home === "under" && placeUnder(r, config, front)) return;
        rowForTheWorld();
        // The world's stack, or the column it shares with what is docked under it.
        const ws = worldSpot();
        const besideWorld = ws && ws.parent;
        if (home === "beside" && besideWorld) {
            // The one stack beside the world, where there is one: a tab of it.
            const shared = besideStack(r.id);
            if (shared) { addTab(shared, config, front); return; }
            // Else a stack of its own, its room taken from the world's, the windows on
            // the world's other side keeping theirs -- unless the world cannot spare it.
            const sizes = new Map(besideWorld.contentItems.map((c) => [c, c.size]));
            let room = Math.min(BESIDE, sizes.get(ws) / 2);
            const worldPx = ws.element.getBoundingClientRect().width;
            if (worldPx > 0) {
                const perCent = worldPx / sizes.get(ws);  // pixels per per cent of the row
                const spare = Math.min(room, (worldPx - WORLD_LEAST) / perCent);
                if (spare * perCent >= BESIDE_LEAST) room = spare;
                else {
                    const next = nextToTheWorld();
                    if (next) { addTab(next, config, front); return; }
                    // Nothing else stands in the row: a stack of its own all the same.
                }
            }
            const at = besideWorld.contentItems.indexOf(ws) + 1;
            besideWorld.addItem({ type: "stack", content: [config] }, at);
            const added = besideWorld.contentItems[at];
            for (const [c, size] of sizes) c.size = c === ws ? size - room : size;
            added.size = room;
            besideWorld.updateSize(false);
            return;
        }
        // A stack of its own in the column beside the world, right under the window it
        // follows (a system's section under its main window) or at the column's foot;
        // else beside the world. A window that follows another, where one following the
        // same window is open there already, is a tab of that one's stack: a system's
        // sections opened in the column share one stack under it.
        const sibling = r.after && home === "column"
            ? [...records.values()].find((o) => o.id !== r.id && o.after === r.after && o.home === "column" && item(o.id)) : null;
        if (sibling) {
            addTab(item(sibling.id).parentItem, config, front);
            return;
        }
        const near = r.after ? item(r.after)?.parentItem : null;
        // Never the world's own column, where windows are docked under it.
        const under = worldSpot() !== worldStack() ? worldSpot() : null;
        const column = (near?.parent?.type === "column" && near.parent !== under ? near.parent : null)
            || [...records.values()].map((o) => item(o.id)).filter(Boolean)
                .map((ci) => ci.parentItem?.parent).find((p) => p && p.type === "column" && p !== under);
        if (column && column.contentItems.length >= columnStacks) {
            // The column full: a tab beside the window it follows, else at its foot --
            // never over a window that must stay in view (a least height): a stack of its
            // own under that one all the same.
            const stack = near && near.parent === column ? near : column.contentItems[column.contentItems.length - 1];
            if (stack.isStack && !holdsLeast(stack)) {
                addTab(stack, config, front);
                return;
            }
        }
        if (column) {
            const at = near && near.parent === column ? column.contentItems.indexOf(near) + 1 : undefined;
            column.addItem({ type: "stack", content: [config] }, at);
            return;
        }
        besideWorld.addItem({ type: "stack", content: [config] }, besideWorld.contentItems.indexOf(ws) + 1);
    }
    // A window docked under the world: a tab of the stack docked there, where one is,
    // else a stack of its own right under the world, its room taken from the world's
    // height and every other window in the world's column keeping its own.
    function placeUnder(r, config, front) {
        const column = columnForTheWorld();
        const ws = worldStack();
        if (!column || !ws) return false;
        const shared = column.contentItems.find((c) => c !== ws && c.isStack && c.contentItems.some((ci) => ci.id !== r.id && homeUnder(ci.id)));
        if (shared) { addTab(shared, config, front); return true; }
        const sizes = new Map(column.contentItems.map((c) => [c, c.size]));
        const room = Math.min(UNDER, sizes.get(ws) / 2);
        const at = column.contentItems.indexOf(ws) + 1;
        column.addItem({ type: "stack", content: [config] }, at);
        const added = column.contentItems[at];
        for (const [c, size] of sizes) c.size = c === ws ? size - room : size;
        added.size = room;
        column.updateSize(false);
        return true;
    }

    // With every window but the world closed, GoldenLayout lays the world's stack on the
    // layout's root, where nothing can stand beside it. Before a window opens there, the
    // layout is laid out again with the world in a row, every window kept, as reset()
    // lays the page's own out.
    function rowForTheWorld() {
        // The world's stack, or its column with what is docked under it, on the root.
        const ws = worldSpot();
        if (!ws || ws.parent?.isRow || ws.parent?.isColumn) return;
        const config = LayoutConfig.fromResolved(layout.saveLayout());
        config.root = { type: "row", content: [config.root] };
        for (const r of records.values()) r.releasing = true;
        layout.loadLayout(config);
        for (const r of records.values()) r.releasing = false;
        tabsForDrops();
    }

    // A window beside the world closed, its stack with it: its room goes back to the
    // world, and the windows on the world's other side keep theirs -- so a window
    // opened beside the world and closed again leaves the layout as it found it. So
    // does one docked under the world, in the world's own column; the world and what
    // is docked under it take back the room of one beside them.
    // GoldenLayout takes the stack away after this, in the same task.
    function giveBackRoom(ci) {
        const stack = ci?.parentItem;
        if (!stack || stack.contentItems.length !== 1) return;
        for (const ws of new Set([worldStack(), worldSpot()])) {
            const row = ws?.parent;
            if (!row || stack === ws || stack.parent !== row) continue;
            const sizes = new Map(row.contentItems.filter((c) => c !== stack).map((c) => [c, c.size]));
            sizes.set(ws, sizes.get(ws) + stack.size);
            queueMicrotask(() => {
                if (row.contentItems.includes(stack) || !row.contentItems.includes(ws)) return;
                for (const [c, size] of sizes) if (row.contentItems.includes(c)) c.size = size;
                row.updateSize(false);
            });
            return;
        }
    }

    // ---- a window with nothing to show ------------------------------------------------
    // A stack of nothing but empty windows, in a column with others to take its room, is
    // as low as a stack goes, its sliver hidden; `minimised` keeps the height it had.
    const minimised = new Map();  // stack -> its size before
    // The window that gave the front away for being empty: in front again once the
    // whole stack is empty, or once it has something to show, until a tab is pressed.
    const gaveFront = new Map();  // stack -> component item
    // Stacks put aside (setAside): minimised whatever they hold, until they are wanted
    // again, a tab of theirs is pressed, or a window of theirs is opened.
    const aside = new Set();
    const asideBase = new Map();  // item -> the size it had before any beside it was put aside
    // Whether everything an item holds is put aside: a stack, or a column or row of them.
    const allAside = (it) => (it.isStack ? aside.has(it) : it.contentItems.length > 0 && it.contentItems.every(allAside));
    const stacksUnder = (it, out = []) => { if (it.isStack) out.push(it); else it.contentItems.forEach((c) => stacksUnder(c, out)); return out; };
    // A column or a row laid out for what is put aside in it: each child wholly put aside
    // as low as it goes -- a stack in a column to its tabs, a column in a row to ASIDE_WIDE
    // pixels -- and the others sharing the rest as they shared it before. With none put
    // aside, each has the size it had. A stack minimised for being empty keeps what it
    // has. Where every child is put aside nothing is sized here: the row it stands in
    // narrows it whole.
    function layAside(parent) {
        const children = parent.contentItems;
        const low = children.filter((c) => allAside(c) && !minimised.has(c));
        const moved = children.some((c) => asideBase.has(c));
        // With nothing put aside in it the column is left as it is, loans and all: a
        // window saying it has something to show again does not take back what the
        // window in use borrowed.
        if (!low.length && !moved) return;
        unlend(parent);
        const hide = (c, on) => { for (const st of stacksUnder(c)) if (!minimised.has(st)) setLow(st, on); };
        const free = children.filter((c) => !minimised.has(c) && !low.includes(c) && !held.has(c));
        for (const c of children) if (!minimised.has(c) && !asideBase.has(c)) asideBase.set(c, c.size);
        if (!free.length) { for (const c of low) hide(c, true); return; }
        const box = parent.element.getBoundingClientRect();
        const span = (parent.isColumn ? box.height : box.width) - LAYOUT_SETTINGS.dimensions.borderWidth * (children.length - 1);
        if (span <= 0) return;
        const fixed = children.filter((c) => !free.includes(c) && !low.includes(c)).reduce((a, c) => a + c.size, 0);
        const each = Math.min((100 * (parent.isColumn ? LOWEST : ASIDE_WIDE)) / span, 100 / (children.length + 1));
        const sum = free.reduce((a, c) => a + asideBase.get(c), 0);
        const room = 100 - fixed - each * low.length;
        if (sum <= 0 || room <= 0) return;
        for (const c of free) c.size = room * (asideBase.get(c) / sum);
        for (const c of low) { c.size = each; hide(c, true); }
        for (const c of free) if (c.isStack) hide(c, false);
        if (!low.length) for (const c of children) asideBase.delete(c);
        parent.updateSize(false);
    }
    // Every column and row from `from` up to the root laid out again, the inner first.
    function layAsideUp(from) {
        for (let p = from; p; p = p.parent) if (p.isColumn || p.isRow) layAside(p);
    }
    // ---- a window follows what it holds ---------------------------------------------
    // In a column, a stack whose front window holds more than it shows borrows height
    // from the stacks that show more than they hold, and gives it back when it holds
    // less. `lent` is what each stack has beyond its own size (less, for one that gave):
    // a stack's own size is what the layout, a view or a person's drag gave it, and is
    // never lost to a loan. Where the column cannot give all that is asked, the window
    // in use (`inUse`: the last one pressed, typed in or opened) is served first, and
    // it gives nothing itself. A
    // stack minimised or put aside takes no part. After a person drags a splitter the
    // column is left as dragged until what its windows hold changes.
    const lent = new Map();   // stack -> per cent
    const held = new Set();   // stacks a person holds at their size
    const quiet = new Map();  // column -> what its windows held when a person last sized it
    const sizedBefore = new Map();  // column or row -> { bare }: sized by hand before the page was loaded
    let inUse = null, fitTimer = null, fitDirty = false, fitting = false;
    const FIT_SETTLE = 180;   // ms a window's change settles before the column follows it
    const GIVER_LEAST = 96;   // pixels a stack that gives keeps, tabs included
    const takesPart = (c) => c.isStack && c !== worldStack() && !minimised.has(c) && !held.has(c) && !(aside.has(c) && c.element.classList.contains("minimised"));
    // The height a stack wants, pixels: its tabs and pinned bar, and what its front
    // window's body holds. Null where that cannot be told: a body laid out to fill its
    // window has no height of its own.
    // What `fn` reads of a body were it `width` pixels wide; as it is, with none given.
    function atWidth(slot, width, fn) {
        if (width === null) return fn();
        const was = slot.style.width;
        slot.style.width = `${Math.max(40, width)}px`;
        try { return fn(); } finally { slot.style.width = was; }
    }
    function wants(stack, width = null) {
        const r = records.get(stack.getActiveComponentItem()?.id);
        const slot = r?.slot;
        if (!slot || !slot.isConnected || !slot.clientHeight) return null;
        const st = getComputedStyle(slot);
        if (st.display !== "block") return null;
        // What the body holds, asked of it at the height its content alone gives it:
        // the same answer whether it overflows now or not.
        const flex = slot.style.flex, height = slot.style.height, at = slot.scrollTop;
        const chrome = stack.element.getBoundingClientRect().height - slot.clientHeight;
        slot.style.flex = "none";
        slot.style.height = "max-content";
        const body = atWidth(slot, width, () => slot.scrollHeight);
        slot.style.flex = flex;
        slot.style.height = height;
        if (slot.scrollTop !== at) slot.scrollTop = at;
        if (!body) return null;
        return 8 * Math.ceil((body + chrome + 4) / 8);
    }
    // What a stack's front window has asked to have seen (ask), while it is shown: the
    // element, and the height its stack needs for it, pixels -- its tabs, its pinned
    // bar and the element whole. Null with no ask standing; an ask whose element is
    // hidden or gone is over.
    function asked(stack, width = null) {
        const r = records.get(stack.getActiveComponentItem()?.id);
        const el = r?.ask, slot = r?.slot;
        if (!el) return null;
        const over = () => { r.ask = null; r.askScroll = false; return null; };
        if (!el.isConnected || !slot.contains(el)) return over();
        if (!slot.clientHeight) return null;  // not shown now: the ask waits
        const box = el.getBoundingClientRect();
        if (!box.height) return over();
        const chrome = stack.element.getBoundingClientRect().height - slot.clientHeight;
        const tall = width === null ? box.height : atWidth(slot, width, () => el.getBoundingClientRect().height);
        return { r, el, px: 8 * Math.ceil((tall + chrome + 12) / 8) };
    }
    // A window's body scrolled to what it asked to have seen, once the layout has given
    // it its room: the element's top at the body's top where it is taller than the
    // body, else moved no further than brings it whole into view.
    function scrollToAsked() {
        for (const r of records.values()) {
            if (!r.ask || !r.askScroll || !r.container?.visible) continue;
            const slot = r.slot, el = r.ask;
            if (!el.isConnected || !slot.clientHeight) continue;
            const box = el.getBoundingClientRect(), view = slot.getBoundingClientRect();
            if (!box.height) continue;
            const top = box.top - view.top - 6, bottom = box.bottom - (view.top + slot.clientHeight) + 6;
            if (top < 0 || box.height + 12 > slot.clientHeight) slot.scrollTop += top;
            else if (bottom > 0) slot.scrollTop += Math.min(bottom, top);
            r.askScroll = false;
        }
    }
    // What a column's windows hold, in a word: which is in front of each stack, what it
    // wants to the nearest eight pixels, and which is in use.
    function holds(column, bare = false) {
        return column.contentItems.filter(takesPart).map((c) => { const px = wants(c); const must = asked(c); return `${c.getActiveComponentItem()?.id}:${px === null ? "-" : Math.round(px / 8)}${must ? `!${Math.round(must.px / 8)}` : ""}`; }).join("|") + (bare ? "" : `|${inUse?.getActiveComponentItem?.()?.id || ""}`);
    }
    // A column or row sized by hand before the page was loaded (`sizedBefore`): it
    // stands as sized while its windows fill. Once they hold what they held when it
    // was sized (`now`, said without the window in use), it is quiet as one sized
    // just now is; a person working in one of its windows has it follow them at once.
    // Whether it stands for now.
    function standsAsRemembered(parent, now, full = now) {
        if (!sizedBefore.has(parent)) return false;
        if (now === sizedBefore.get(parent).bare) { quiet.set(parent, full); sizedBefore.delete(parent); return true; }
        if (inUse && (inUse.parent === parent || inUse.parent?.parent === parent)) { sizedBefore.delete(parent); remember(); return false; }
        return true;
    }
    // The sizes a layout is remembered with (`node`, of the layout as saved; `it`, the
    // item it was saved from): each stack's own, without what it has borrowed or given.
    // A held stack is remembered at the size it is held at, and the others of its
    // column share what that leaves as they shared the rest.
    function ownSizesIn(node, it) {
        const kids = it?.contentItems || [], nodes = node?.content || [];
        if (it?.isStack || kids.length !== nodes.length) return;
        const kept = kids.filter((c) => held.has(c) && lent.has(c));
        const loan = kept.reduce((a, c) => a + lent.get(c), 0);
        const own = kids.map((c) => (kept.includes(c) ? c.size : c.size - (lent.get(c) || 0)));
        const sum = kids.reduce((a, c, i) => a + (kept.includes(c) ? 0 : own[i]), 0);
        kids.forEach((c, i) => {
            if (typeof nodes[i].size === "number" && (lent.has(c) || loan)) nodes[i].size = kept.includes(c) || !(sum > 0 && sum - loan > 0) ? own[i] : own[i] * ((sum - loan) / sum);
            ownSizesIn(nodes[i], c);
        });
    }
    // The columns and rows sized by hand, as they are remembered: each by a window
    // that stands in it and what its windows held when it was sized.
    const firstIn = (it) => (it.isStack ? it.contentItems.map((c) => c.id).find((id) => !TRANSIENT.has(id)) : it.contentItems.map(firstIn).find(Boolean));
    function sizedThen() {
        const out = [];
        for (const [parent, saw] of quiet) if (parent.parent || parent === layout.rootItem) out.push({ of: firstIn(parent), row: !!parent.isRow, held: parent.isRow ? saw : saw.slice(0, saw.lastIndexOf("|")) });
        for (const [parent, saw] of sizedBefore) if (parent.parent || parent === layout.rootItem) out.push({ of: firstIn(parent), row: !!parent.isRow, held: saw.bare });
        return out.filter((o) => o.of).sort((a, b) => (a.of < b.of ? -1 : a.of > b.of ? 1 : Number(a.row) - Number(b.row)));
    }
    // Every loan of a column taken back, before something else sizes it.
    function unlend(column) {
        const kids = column?.contentItems || [];
        for (const c of kids) if (lent.has(c) && !held.has(c)) { c.size -= lent.get(c); lent.delete(c); fitDirty = true; }
        // A held stack keeps the size it has: its loan is its own from here, and the
        // others share what that leaves as they shared the rest.
        const kept = kids.filter((c) => held.has(c) && lent.has(c));
        if (kept.length) {
            const loan = kept.reduce((a, c) => a + lent.get(c), 0);
            const others = kids.filter((c) => !kept.includes(c)), sum = others.reduce((a, c) => a + c.size, 0);
            if (sum > 0 && sum - loan > 0) for (const c of others) c.size *= (sum - loan) / sum;
            for (const c of kept) lent.delete(c);
            fitDirty = true;
        }
        scheduleFit();
    }
    // A column or row whose loans no longer come to nothing -- a stack that had lent or
    // borrowed is gone from it -- stands as it is: every size in it is its own.
    function whole(parent) {
        const sum = parent.contentItems.reduce((a, c) => a + (lent.get(c) || 0), 0);
        if (Math.abs(sum) > 0.05) for (const c of parent.contentItems) lent.delete(c);
    }
    // The width a stack wants, pixels, were it `own` pixels wide: that, and how far the
    // controls of its front window's body reach beyond it. Null where none is cut off.
    const WIDE_LEAST = 12;  // pixels a control reaches beyond the width before any is borrowed
    const CONTROLS = "button, select, input, textarea, a[href], summary";
    function wantsWide(stack, own) {
        const slot = records.get(stack.getActiveComponentItem()?.id)?.slot;
        if (!slot || !slot.isConnected || !slot.clientWidth || !slot.clientHeight) return null;
        const pad = stack.element.getBoundingClientRect().width - slot.offsetWidth;
        const width = slot.style.width, at = slot.scrollLeft;
        slot.style.width = `${Math.max(40, own - pad)}px`;
        let over = 0;
        if (slot.scrollWidth - slot.clientWidth >= WIDE_LEAST) {
            const edge = slot.getBoundingClientRect().left + slot.clientLeft + slot.clientWidth;
            for (const c of slot.querySelectorAll(CONTROLS)) {
                const b = c.getBoundingClientRect();
                if (b.width && b.height) over = Math.max(over, b.right + 8 - edge);
            }
        }
        slot.style.width = width;
        if (slot.scrollLeft !== at) slot.scrollLeft = at;
        return over >= WIDE_LEAST ? 8 * Math.ceil((own + over) / 8) : null;
    }
    // The world's row: what stands beside the world in it, each with the width it has of
    // its own and the width its windows want, per cent of the row. Null where the world
    // is not in this row.
    function besideTheWorld(row) {
        const ws = worldSpot();
        if (!ws || ws.parent !== row) return null;
        const span = row.element.getBoundingClientRect().width - LAYOUT_SETTINGS.dimensions.borderWidth * (row.contentItems.length - 1);
        if (span <= 0) return null;
        const pc = (px) => (100 * px) / span;
        const takers = row.contentItems.filter((c) => c !== ws).map((c) => {
            const base = c.size - (lent.get(c) || 0), own = (base * span) / 100;
            const stacks = (c.isStack ? [c] : c.isColumn ? c.contentItems : []).filter(takesPart);
            const px = stacks.reduce((a, st) => Math.max(a, wantsWide(st, own) || 0), 0);
            return { c, base, short: px ? Math.max(0, pc(px) - base) : 0, front: stacks.map((st) => st.getActiveComponentItem()?.id).join(",") };
        });
        return { ws, pc, takers, said: takers.map((t) => `${t.front}:${Math.round((t.short * span) / 1600)}`).join("|") };
    }
    function fitRow(row) {
        whole(row);
        const there = besideTheWorld(row);
        if (!there) return false;
        const { ws, pc, takers } = there;
        if (standsAsRemembered(row, there.said)) return false;
        if (quiet.has(row)) { if (quiet.get(row) === there.said) return false; quiet.delete(row); remember(); }
        const base = ws.size - (lent.get(ws) || 0);
        const short = takers.reduce((a, t) => a + t.short, 0);
        const given = Math.min(short, Math.max(0, base - pc(WORLD_LEAST)));
        let changed = false;
        const set = (c, own, loan) => {
            if (Math.abs(own + loan - c.size) > 0.15) changed = true;
            c.size = own + loan;
            if (Math.abs(loan) > 0.01) lent.set(c, loan); else lent.delete(c);
        };
        for (const t of takers) set(t.c, t.base, short ? given * (t.short / short) : 0);
        set(ws, base, -given);
        return changed;
    }
    function fitColumn(column) {
        const theWorld = worldStack();
        const stacks = column.contentItems.filter((c) => takesPart(c) || c === theWorld);
        whole(column);
        for (const c of column.contentItems) if (!stacks.includes(c) && !held.has(c) && lent.has(c)) { c.size -= lent.get(c); lent.delete(c); }
        if (stacks.length < 2) { for (const c of stacks) lent.delete(c); return false; }
        const span = column.element.getBoundingClientRect().height - LAYOUT_SETTINGS.dimensions.borderWidth * (column.contentItems.length - 1);
        if (span <= 0) return false;
        const pc = (px) => (100 * px) / span;
        const rows = stacks.map((c) => {
            const base = c.size - (lent.get(c) || 0);
            // The world holds nothing and wants its floor: all it has above that is
            // spare, and under it the world is the one that is short. It keeps that
            // floor whatever is asked.
            if (c === theWorld) { const floor = pc(WORLD_LEAST); return { c, base, own: base, need: floor, must: 0, floor, tabs: floor }; }
            const px = wants(c), must = asked(c);
            // What must be seen is wanted whatever else the window holds.
            const mustPc = must ? pc(must.px) : 0;
            const need = Math.max(px === null ? base : pc(px), mustPc);
            return { c, base, own: base, need, must: Math.max(0, mustPc - base), floor: pc(GIVER_LEAST), tabs: pc(LOWEST) };
        });
        if (standsAsRemembered(column, holds(column, true), holds(column))) return false;
        if (quiet.has(column)) { if (quiet.get(column) === holds(column)) return false; quiet.delete(column); remember(); }
        // What the held stacks of the column keep of what they had borrowed (or had
        // given) is carried by the others: from what they show beyond what they hold,
        // then from each down to the least a giver keeps; what was given comes back
        // to them in their shares.
        const debt = column.contentItems.reduce((a, c) => a + (held.has(c) ? lent.get(c) || 0 : 0), 0);
        if (Math.abs(debt) > 0.01) {
            let owed = debt;
            for (const room of [(r) => r.own - Math.max(r.need, r.floor), (r) => r.own - r.floor, (r) => r.own - r.tabs]) {
                if (owed <= 0.01) break;
                const rooms = new Map(rows.map((r) => [r, Math.max(0, room(r))]));
                const all = [...rooms.values()].reduce((a, b) => a + b, 0), part = Math.min(owed, all);
                if (part > 0) for (const r of rows) r.own -= part * (rooms.get(r) / all);
                owed -= part;
            }
            if (debt < 0) { const sum = rows.reduce((a, r) => a + r.own, 0); for (const r of rows) r.own -= debt * (r.own / sum); }
        }
        // A window's ask first, before any other is served: what its stack is short of
        // for the thing that must be seen, from the stacks that show more than they
        // hold, then from every other stack -- the window in use too -- each keeping
        // the least a giver keeps, then each down to its tabs. From here on a stack's own size is what that left it.
        const mustSum = rows.reduce((a, r) => a + r.must, 0);
        if (mustSum > 0.01) {
            const give = (room) => {
                const want = rows.reduce((a, r) => a + (r.must > 0 ? Math.max(0, r.base + r.must - r.own) : 0), 0);
                const rooms = new Map(rows.map((r) => [r, r.must > 0 ? 0 : Math.max(0, room(r))]));
                const all = [...rooms.values()].reduce((a, b) => a + b, 0), part = Math.min(want, all);
                if (part <= 0.01) return;
                for (const r of rows) {
                    if (r.must > 0) r.own += part * (Math.max(0, r.base + r.must - r.own) / want);
                    else r.own -= part * (rooms.get(r) / all);
                }
            };
            give((r) => r.own - Math.max(r.need, r.floor));
            give((r) => r.own - r.floor);
            // And where that is still short, down to their tabs: what must be seen is.
            give((r) => r.own - r.tabs);
        }
        // The window in use gives nothing more: what a person is reading or pressing
        // stays where it is. Nor does one that asked.
        for (const r of rows) {
            r.short = Math.max(0, r.need - r.own);
            r.spare = r.c === inUse || r.must > 0 ? 0 : Math.max(0, r.own - Math.max(r.need, r.floor));
        }
        const spare = rows.reduce((a, r) => a + r.spare, 0);
        const delta = new Map(rows.map((r) => [r.c, 0]));
        // The window in use first: what it is short of, as far as the spare goes, and
        // never less than it has borrowed already while it still holds that much -- a
        // window being read does not move because another came to want more.
        const using = rows.find((r) => r.c === inUse);
        const kept = using ? Math.min(Math.max(0, lent.get(using.c) || 0), using.short) : 0;
        const first = using ? Math.max(kept, Math.min(using.short, spare)) : 0;
        if (using) delta.set(using.c, first);
        // Then the others in their shares of what spare is left.
        const left = Math.max(0, spare - first);
        const rest = rows.filter((r) => r !== using && r.short > 0), shortSum = rest.reduce((a, r) => a + r.short, 0);
        const shared = Math.min(shortSum, left);
        for (const r of rest) delta.set(r.c, shortSum ? shared * (r.short / shortSum) : 0);
        // Given by those with spare, in their shares; and where the window in use keeps
        // more than the spare covers, by the others down to the least a giver keeps.
        const taken = first + shared, fromSpare = Math.min(taken, spare);
        for (const r of rows) if (r.spare > 0 && spare) delta.set(r.c, delta.get(r.c) - fromSpare * (r.spare / spare));
        const owed = taken - fromSpare;
        if (owed > 0.01) {
            const room = (r) => (r === using || r.must > 0 ? 0 : Math.max(0, r.own + delta.get(r.c) - r.floor));
            const all = rows.reduce((a, r) => a + room(r), 0), part = Math.min(owed, all);
            const rooms = new Map(rows.map((r) => [r, room(r)]));
            for (const r of rows) if (all) delta.set(r.c, delta.get(r.c) - part * (rooms.get(r) / all));
            if (using) delta.set(using.c, delta.get(using.c) - (owed - part));
        }
        let changed = false;
        for (const r of rows) {
            const size = r.own + delta.get(r.c), loan = size - r.base;
            if (Math.abs(size - r.c.size) > 0.15) changed = true;
            r.c.size = size;
            if (Math.abs(loan) > 0.01) lent.set(r.c, loan); else lent.delete(r.c);
        }
        return changed;
    }
    // A stack held at the size it has, or let go. Held, it keeps what it had borrowed
    // (fitColumn has the others carry it), and gives it back when it is let go.
    function hold(stack, on) {
        if (!stack?.isStack || stack === worldStack() || held.has(stack) === !!on) return false;
        if (on) {
            if (minimised.has(stack)) unminimise(stack);
            if (aside.delete(stack)) layAsideUp(stack.parent);
            held.add(stack);
        } else held.delete(stack);
        markHeld(stack);
        remember();
        scheduleFit();
        return true;
    }
    function markHeld(stack) {
        const on = held.has(stack);
        stack.element.classList.toggle("held", on);
        const b = stack.element.querySelector(":scope > .lm_header .lm_controls .lm_hold");
        if (!b) return;
        b.setAttribute("aria-pressed", String(on));
        b.title = on ? "Held: this stack keeps its size while the others make room. Pressed, it follows what its windows hold again"
            : "Hold this stack at the size it has while the others make room";
    }
    function fitNow() {
        fitTimer = null;
        // A stack maximised covers the layout, which is sized again when it is restored.
        if (!layout.rootItem || host.querySelector(".lm_maximised")) { scrollToAsked(); return; }
        for (const c of [...lent.keys()]) if (!c.parent) lent.delete(c);
        for (const c of [...quiet.keys()]) if (!c.parent && c !== layout.rootItem) quiet.delete(c);
        for (const c of [...sizedBefore.keys()]) if (!c.parent && c !== layout.rootItem) sizedBefore.delete(c);
        for (const c of [...held]) if (!c.parent) held.delete(c);
        const pass = () => {
            const columns = [], rows = [];
            const walk = (it) => { if (it.isColumn) columns.push(it); if (it.isRow) rows.push(it); if (!it.isStack) it.contentItems.forEach(walk); };
            walk(layout.rootItem);
            fitting = true;
            try {
                // Widths first: a window made wider holds less height.
                for (const row of rows) if (fitRow(row) || fitDirty) row.updateSize(false);
                for (const column of columns) if (fitColumn(column) || fitDirty) column.updateSize(false);
            }
            finally { fitting = false; fitDirty = false; }
        };
        pass();
        // A window its column has no room for is moved, or one moved goes back; then
        // the layout it left and the one it came to are sized for it.
        if (relocate()) { clearTimeout(fitTimer); fitTimer = null; pass(); }
        scrollToAsked();
    }
    // ---- a window moved where there is room (see the header) -------------------------
    const MOVE_SHORT = 24;    // pixels short of what it needs before a window is moved
    const OPENED_FOR = 3000;  // ms a window counts as just opened
    const OPENED_LEAST = 200; // pixels of height under which a window just opened has no room
    const pointerOver = (r) => r.el.matches(":hover") || !!r.container?.tab?.element?.matches(":hover");
    // Looked at again once the pointer has left the window.
    function later(r) {
        if (r.waitsLeave) return;
        r.waitsLeave = true;
        r.el.addEventListener("pointerleave", () => { r.waitsLeave = false; scheduleFit(); }, { once: true });
    }
    // What a stack's front window needs that could move it, pixels, and why: what it
    // asked to have seen, else all it holds while it counts as just opened.
    function needOf(r, stack, width = null) {
        const must = asked(stack, width);
        if (must) return { px: must.px, why: "ask" };
        if (!moveOpened || !r.opened || performance.now() - r.opened > OPENED_FOR) return null;
        const px = wants(stack, width);
        return px === null ? null : { px, why: "opened" };
    }
    // Where `px` pixels of height are to be had for a window: "beside" the world, else
    // "under" it, else null.
    function roomFor(r, px) {
        const ws = worldStack(), row = worldSpot()?.parent;
        if (!ws || !row?.isRow) return null;
        // A stack a window may be put in front of: not held, and its front window not
        // one that must be seen itself.
        const free = (st) => {
            const front = records.get(st.getActiveComponentItem()?.id);
            return !held.has(st) && !(front && (front.loud || front.ask || moved.has(front.id)));
        };
        const world = ws.element.getBoundingClientRect();
        if (px <= row.element.getBoundingClientRect().height) {
            const shared = besideStack(r.id);
            if (shared ? free(shared) : world.width - WORLD_LEAST >= BESIDE_LEAST) return "beside";
        }
        const column = ws.parent?.isColumn ? ws.parent : null;
        const shared = column?.contentItems.find((c) => c !== ws && docked(c));
        const there = shared ? shared.element.getBoundingClientRect().height : 0;
        if (px <= there + world.height - WORLD_LEAST && (!shared || free(shared))) return "under";
        return null;
    }
    const configOf = (r) => ({ type: "component", componentType: r.id, id: r.id, title: r.tab || r.title });
    // Taken out of the layout without its window being told it was closed.
    function lift(r) {
        r.releasing = true;
        try { item(r.id)?.remove(); } finally { r.releasing = false; }
    }
    function moveTo(r, stack, column, at, why) {
        const ci = item(r.id);
        const m = {
            why, at, to: null, index: stack.contentItems.indexOf(ci), stackAt: column.contentItems.indexOf(stack),
            mates: stack.contentItems.filter((c) => c !== ci).map((c) => c.id),
            others: column.contentItems.filter((c) => c !== stack && c.isStack).map((c) => c.contentItems[0]?.id).filter(Boolean),
        };
        const using = inUse === stack;
        lift(r);
        moved.set(r.id, m);
        addAt(r, true, at);
        m.to = item(r.id)?.parentItem || null;
        if (!m.to) { moved.delete(r.id); return; }
        show(r.id);
        if (minimised.has(m.to)) unminimise(m.to);
        if (aside.delete(m.to)) layAsideUp(m.to.parent);
        if (using) inUse = m.to;
        if (r.ask) r.askScroll = true;
        r.opened = 0;
    }
    // The stack a moved window left, where it still stands, and the column it left.
    function cameFrom(m) {
        const home = m.mates.map((id) => item(id)?.parentItem).find(Boolean) || null;
        const column = home?.parent?.isColumn ? home.parent
            : m.others.map((id) => item(id)?.parentItem?.parent).find((p) => p?.isColumn) || null;
        return { home, column };
    }
    // The height a column has for a window coming back to it, pixels: what its stacks
    // show beyond what they hold, each keeping the least a giver keeps, and all of the
    // stack the window left, which it is the front of again.
    function roomIn(column, home) {
        if (!column) return home ? home.element.getBoundingClientRect().height : 0;
        const span = column.element.getBoundingClientRect().height - LAYOUT_SETTINGS.dimensions.borderWidth * (column.contentItems.length - 1);
        let room = 0;
        for (const c of column.contentItems) {
            const own = ((c.size - (lent.get(c) || 0)) * span) / 100;
            if (c === home) room += own;
            else if (takesPart(c)) room += Math.max(0, own - Math.max(wants(c) ?? own, GIVER_LEAST));
        }
        return room;
    }
    function goBack(r, m, column, home) {
        const config = configOf(r);
        lift(r);
        moved.delete(r.id);
        if (home?.parent) addTab(home, config, true, Math.min(m.index, home.contentItems.length));
        else column.addItem({ type: "stack", content: [config] }, Math.min(m.stackAt, column.contentItems.length));
        show(r.id);
        if (r.ask) r.askScroll = true;
    }
    // One window moved, or one moved window taken back, where either is due. Whether
    // the layout changed.
    function relocate() {
        for (const [id, m] of [...moved]) {
            const r = records.get(id), ci = item(id);
            // Closed, or dragged elsewhere: it is where a person put it.
            if (!r || !ci || ci.parentItem !== m.to) { moved.delete(id); continue; }
            const { home, column } = cameFrom(m);
            if (!home && !column) { moved.delete(id); continue; }
            if (m.to.getActiveComponentItem() !== ci) continue;  // behind a tab: read when it is in front
            // What it needs, were it as wide as where it came from.
            const wide = (home || column).element.getBoundingClientRect().width - (m.to.element.getBoundingClientRect().width - r.slot.clientWidth);
            const need = m.why === "ask" ? asked(m.to, wide)?.px ?? 0 : wants(m.to, wide);
            if (need === null || need + 16 > roomIn(column, home)) continue;
            if (pointerOver(r)) { later(r); continue; }
            goBack(r, m, column, home);
            return true;
        }
        const own = worldStack()?.parent;
        const columns = [];
        const walk = (it) => { if (it.isColumn && it !== own) columns.push(it); if (!it.isStack) it.contentItems.forEach(walk); };
        walk(layout.rootItem);
        for (const column of columns) {
            for (const stack of column.contentItems.filter(takesPart)) {
                const r = records.get(stack.getActiveComponentItem()?.id);
                if (!r || r.least || moved.has(r.id)) continue;
                const need = needOf(r, stack), has = stack.element.getBoundingClientRect().height;
                if (!need || has >= need.px - MOVE_SHORT || (need.why === "opened" && has >= OPENED_LEAST)) continue;
                const at = roomFor(r, need.px);
                if (!at) continue;
                if (pointerOver(r)) { later(r); continue; }
                moveTo(r, stack, column, at, need.why);
                return true;
            }
        }
        return false;
    }
    // A window's ask (see the header): `el`, an element in one of the windows, must be
    // seen; null for `id`, that window asks for nothing.
    function ask(el, id = null) {
        const r = records.get(el ? el.closest?.(".panel")?.dataset.panel : id);
        if (!r || (el && !r.slot.contains(el))) return false;
        r.ask = el || null;
        r.askScroll = !!el;
        scheduleFit();
        return true;
    }
    const onAsk = (e) => { ask(e.detail?.over ? null : e.target, e.target.closest?.(".panel")?.dataset.panel); };
    host.addEventListener("panels:ask", onAsk);
    function scheduleFit() {
        if (fitting || fitTimer) return;
        fitTimer = setTimeout(fitNow, FIT_SETTLE);
    }
    // A person's drag of a splitter: the columns stand as dragged, loans and all, until
    // what their windows hold changes.
    function sizedByHand() {
        const walk = (it) => {
            if (it.isColumn) {
                for (const c of it.contentItems) {
                    lent.delete(c);
                    for (const ci of c.isStack ? c.contentItems : []) { const r = records.get(ci.id); if (r) { r.ask = null; r.askScroll = false; } }
                }
                quiet.delete(it);
                sizedBefore.delete(it);
                quiet.set(it, holds(it));
            }
            if (it.isRow) {
                for (const c of it.contentItems) lent.delete(c);
                quiet.delete(it);
                sizedBefore.delete(it);
                const there = besideTheWorld(it);
                if (there) quiet.set(it, there.said);
            }
            if (!it.isStack) it.contentItems.forEach(walk);
        };
        if (layout.rootItem) walk(layout.rootItem);
        remember();
    }
    let handDrag = false, pressedAt = -Infinity;
    const onFitDown = (e) => {
        const t = e.target;
        if (!t?.closest) return;
        if (t.closest(".lm_splitter")) { handDrag = true; return; }
        const id = (t.closest(".panel") || t.closest(".lm_tab"))?.dataset.panel;
        const stack = id && layout.findFirstComponentItemById(id)?.parentItem;
        if (stack) pressedAt = performance.now();
        if (stack && stack !== inUse) { inUse = stack; scheduleFit(); }
    };
    const onFitUp = () => { if (handDrag) { handDrag = false; setTimeout(sizedByHand, 0); } };
    host.addEventListener("pointerdown", onFitDown, true);
    host.addEventListener("focusin", onFitDown, true);
    // The layout's own element hears the drag end and is watched for its size. The
    // window is listened to for the tilde and the page going, and nothing else.
    host.addEventListener("pointerup", onFitUp, true);
    const fitSized = new ResizeObserver(scheduleFit);
    fitSized.observe(host);
    const fitWatch = new MutationObserver(() => { if (!fitting) scheduleFit(); });
    fitWatch.observe(host, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ["hidden", "open", "class"] });
    layout.on("stateChanged", scheduleFit);
    const isLow = (stack) => minimised.has(stack) || (aside.has(stack) && stack.element.classList.contains("minimised"));
    const isEmpty = (ci) => !!records.get(ci.id)?.empty;
    function setLow(stack, low) {
        const items = stack.element.querySelector(":scope > .lm_items");
        if (items) items.style.visibility = low ? "hidden" : "";
        stack.element.classList.toggle("minimised", low);
    }
    // Sizes the column's stacks so `stack` has `size`, the others keeping their shares --
    // but for a held stack and the window in use, which a person is pressing in: what
    // they have stays where it is while another stack can give.
    function resize(stack, size) {
        const column = stack.parent;
        unlend(column);
        const free = column.contentItems.filter((c) => c !== stack && !held.has(c) && c !== inUse);
        const others = free.length ? free : column.contentItems.filter((c) => c !== stack);
        const sum = others.reduce((a, c) => a + c.size, 0);
        if (!sum) return;
        const room = stack.size - size;
        for (const c of others) c.size += room * (c.size / sum);
        stack.size = size;
        column.updateSize(false);
    }
    function minimise(stack) {
        const column = stack.parent;
        if (minimised.has(stack) || held.has(stack) || !column?.isColumn || column.contentItems.length < 2) return;
        const height = column.element.getBoundingClientRect().height - LAYOUT_SETTINGS.dimensions.borderWidth * (column.contentItems.length - 1);
        if (height <= 0) return;
        const low = (100 * LOWEST) / height;
        if (stack.size <= low) return;
        minimised.set(stack, stack.size);
        resize(stack, low);
        setLow(stack, true);
    }
    function unminimise(stack) {
        if (!minimised.has(stack)) return;
        const was = minimised.get(stack);
        minimised.delete(stack);
        setLow(stack, false);
        if (stack.parent?.isColumn) resize(stack, was);
    }
    // A stack minimised when every window in it is empty, its height back otherwise.
    function fitEmpty(stack) {
        if (!stack?.isStack || stack === worldStack()) return;
        if (stack.contentItems.length && stack.contentItems.every(isEmpty)) {
            const was = gaveFront.get(stack);
            if (was && stack.contentItems.includes(was)) stack.setActiveComponentItem(was, false);
            minimise(stack);
        } else unminimise(stack);
        if (stack.parent?.isColumn) layAside(stack.parent);
    }
    // A window with a least height (`least`) whose stack stands lower in a column: given
    // it from the stacks beside it in their shares -- none minimised, each keeping its
    // tabs' height.
    function keepLeast() {
        for (const r of records.values()) {
            if (!r.least || !r.registered) continue;
            const stack = item(r.id)?.parentItem, column = stack?.parent;
            if (!column?.isColumn || minimised.has(stack)) continue;
            unlend(column);
            const has = stack.element.getBoundingClientRect().height;
            if (!has || has >= r.least - 1) continue;
            const height = column.element.getBoundingClientRect().height - LAYOUT_SETTINGS.dimensions.borderWidth * (column.contentItems.length - 1);
            const others = column.contentItems.filter((c) => c !== stack && !minimised.has(c) && !held.has(c));
            const sum = others.reduce((a, c) => a + c.size, 0);
            if (height <= 0 || !sum) continue;
            const want = Math.min((100 * r.least) / height, stack.size + sum - (100 * LOWEST * others.length) / height);
            if (want <= stack.size) continue;
            for (const c of others) c.size -= (want - stack.size) * (c.size / sum);
            stack.size = want;
            column.updateSize(false);
        }
    }
    function fitEveryEmpty() {
        for (const stack of [...minimised.keys()]) if (!stack.parent) minimised.delete(stack);
        const stacks = new Set([...records.values()].filter((r) => r.empty).map((r) => item(r.id)?.parentItem).filter(Boolean));
        for (const stack of stacks) fitEmpty(stack);
    }
    // What a browser remembers is each minimised stack at the height it had.
    function unminimisedIn(root) {
        const was = new Map();
        for (const [stack, size] of minimised) if (stack.parent && stack.contentItems[0]) was.set(stack.contentItems[0].id, size);
        if (!was.size) return;
        const walk = (node) => {
            const kids = node.content || [];
            const hits = kids.filter((k) => k.type === "stack" && was.has(k.content?.[0]?.componentType));
            if (hits.length) {
                const total = kids.reduce((a, k) => a + (k.size || 0), 0);
                const now = hits.reduce((a, k) => a + k.size, 0);
                const then = hits.reduce((a, k) => a + was.get(k.content[0].componentType), 0);
                const scale = total - now > 0 ? (total - then) / (total - now) : 1;
                for (const k of kids) k.size = hits.includes(k) ? was.get(k.content[0].componentType) : k.size * scale;
            }
            kids.forEach(walk);
        };
        walk(root);
    }

    function show(id) {
        const ci = item(id);
        if (!ci) return false;
        if (isWorldAlone() && id !== WORLD) worldStack().toggleMaximise();
        ci.parentItem.setActiveComponentItem(ci, false);
        return true;
    }

    // The tilde: the world alone, or everything back -- unless a person is typing.
    // Matched by the key's place as well (Backquote, left of 1), so a layout where that
    // key prints something else, or is a dead key, still reaches it.
    const onKey = (ev) => {
        if (!(TILDE_KEYS.has(ev.key) || ev.code === "Backquote") || ev.ctrlKey || ev.metaKey || ev.altKey) return;
        if (!mayAct(ev)) return;
        ev.preventDefault();
        const alone = api.worldAlone(!isWorldAlone());
        // The page says which it is now (`onWorldAlone`), as it does for the ring's cell.
        if (onWorldAlone) onWorldAlone(alone);
    };
    window.addEventListener("keydown", onKey);

    // ---- views ----------------------------------------------------------------
    // A view is written in window ids: "site" is a window (a stack of its own where it
    // stands in a row or a column); { stack: [...ids], size, active } a stack of tabs,
    // `active` the one in front; { row: [...] } and { column: [...] } split, each child
    // with an optional `size` (per cent of its row or column). "world", or
    // { world: true, size }, is the world's window, tabless. A window the page has not
    // registered is left out, and a stack, row or column left empty goes with it.
    // The page's own is listed as the ring's cell that lays it out is named.
    const views = new Map([["default", { title: "Default", label: "Reset layout", spec: null }]]);
    const worldItem = () => ({ type: "component", componentType: WORLD, id: WORLD, title: "World", isClosable: false });
    function resolveView(spec, parent = "row") {
        const sized = (out, size) => { if (size) out[parent === "column" ? "height" : "width"] = size; return out; };
        if (typeof spec === "string") {
            if (spec === WORLD) return { type: "stack", header: { show: false }, content: [worldItem()] };
            const r = records.get(spec);
            if (!r || !r.registered) return null;
            return { type: "stack", content: [{ type: "component", componentType: spec, id: spec, title: r.tab || r.title }] };
        }
        if (spec.world) return sized({ type: "stack", header: { show: false }, content: [worldItem()] }, spec.size);
        if (spec.stack) {
            const ids = spec.stack.filter((id) => records.get(id)?.registered);
            if (!ids.length) return null;
            const content = ids.map((id) => ({ type: "component", componentType: id, id, title: records.get(id).tab || records.get(id).title }));
            const out = { type: "stack", content };
            if (spec.active && ids.includes(spec.active)) out.activeItemIndex = ids.indexOf(spec.active);
            return sized(out, spec.size);
        }
        const type = spec.row ? "row" : "column";
        const content = (spec.row || spec.column).map((child) => resolveView(child, type)).filter(Boolean);
        if (!content.length) return null;
        return sized({ type, content }, spec.size);
    }

    // ---- spawning a window ----------------------------------------------------
    // Every stack but the world's wears a + among its buttons: pressed, a list of the
    // windows, by group; a closed one chosen opens as a tab of that stack, an open one
    // comes in front where it is.
    // The list listens to itself alone: Escape, or the focus leaving it (a press
    // anywhere else), closes it.
    let spawnOpen = null;
    function closeSpawn() {
        if (!spawnOpen) return;
        const list = spawnOpen;
        spawnOpen = null;
        list.remove();
    }
    // Up and down move along a list's buttons, Home and End to its ends -- unless what
    // has the focus takes the key itself (a slider, its arrows).
    function stepFocus(list, ev) {
        const keys = { ArrowDown: 1, ArrowUp: -1, Home: -Infinity, End: Infinity };
        if (!list || !(ev.key in keys) || takes(ev.target, ev.key)) return;
        const buttons = [...list.querySelectorAll("button:not(:disabled)")];
        if (!buttons.length) return;
        ev.preventDefault();
        const at = buttons.indexOf(document.activeElement);
        const step = keys[ev.key];
        const to = Number.isFinite(step) ? (at + step + buttons.length) % buttons.length : (step < 0 ? 0 : buttons.length - 1);
        buttons[to].focus();
    }
    function windowsByGroup() {
        const groups = new Map();
        for (const r of records.values()) {
            if (!r.registered) continue;
            const g = r.group || "Panels";
            if (!groups.has(g)) groups.set(g, []);
            groups.get(g).push(r);
        }
        return groups;
    }
    // Whose a thing is: its group's colour is tokens.css's, read from data-group.
    function wearGroup(el, group) {
        if (group) el.dataset.group = group; else delete el.dataset.group;
    }
    // A window's entry in ⊞ Windows or a stack's +, greyed or not as the window is: one
    // that does not apply to what is selected says why (can.js), and is pressed all the
    // same, since it opens and says so itself. So it is disabled to assistive technology
    // alone, as a view that cannot be laid out is. Marked again when the answer changes
    // while a list is open (setApplies), so a list never holds an older answer.
    function markEntry(b, r) {
        b.classList.toggle("off", !!r.off);
        setReason(b, r.off || null, b.dataset.tip ?? b.title);
        b.disabled = false;
    }
    function windowButton(r, into) {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "window-item";
        b.dataset.window = r.id;
        wearGroup(b, r.group);
        const open = !!item(r.id);
        b.classList.toggle("open", open);
        b.textContent = (open ? "● " : "○ ") + (r.tab || r.title);
        b.title = `${r.hint || r.title} · ${open ? "open: brought in front" : into ? "opens here" : "opens at its place"}`;
        markEntry(b, r);
        return b;
    }
    function spawnInto(stack, button) {
        closeSpawn();
        const list = document.createElement("div");
        list.className = "spawn-list";
        list.setAttribute("role", "menu");
        list.tabIndex = -1;  // a press inside it keeps the focus in it, a browser's buttons focusable or not
        for (const [group, rs] of windowsByGroup()) {
            const head = document.createElement("div");
            head.className = "spawn-group";
            head.textContent = group;
            wearGroup(head, group);
            list.append(head);
            for (const r of rs) {
                const b = windowButton(r, true);
                b.addEventListener("click", () => {
                    closeSpawn();
                    if (!item(r.id) && stack.element.isConnected) {
                        stack.addItem({ type: "component", componentType: r.id, id: r.id, title: r.tab || r.title });
                    }
                    api.open(r.id);
                    chosen(r.id);
                });
                list.append(b);
            }
        }
        // It floats over the layout, wherever the page's styles say it looks.
        Object.assign(list.style, { position: "fixed", zIndex: "1000" });
        document.body.append(list);
        const at = button.getBoundingClientRect();
        // Below the +, or as low as the page lets it stand.
        list.style.top = `${Math.round(Math.max(8, Math.min(at.bottom + 4, innerHeight - list.offsetHeight - 8)))}px`;
        list.style.left = `${Math.round(Math.max(8, Math.min(at.right - list.offsetWidth, innerWidth - list.offsetWidth - 8)))}px`;
        spawnOpen = list;
        list.addEventListener("keydown", (ev) => {
            if (ev.key === "Escape") { ev.preventDefault(); ev.stopPropagation(); closeSpawn(); button.focus(); return; }
            stepFocus(list, ev);
        });
        // The + itself toggles the list, on its click.
        list.addEventListener("focusout", (ev) => {
            if (!list.contains(ev.relatedTarget) && ev.relatedTarget !== button && spawnOpen === list) closeSpawn();
        });
        list.querySelector("button")?.focus();
    }
    function stacksOf(itemNode, out = []) {
        if (!itemNode) return out;
        if (itemNode.isStack) out.push(itemNode);
        for (const c of itemNode.contentItems || []) stacksOf(c, out);
        return out;
    }
    function spawnButtons() {
        const ws = worldStack();
        for (const stack of stacksOf(layout.rootItem)) {
            if (stack === ws) continue;
            const controls = stack.element.querySelector(":scope > .lm_header .lm_controls");
            if (!controls || controls.querySelector(".lm_spawn")) continue;
            const b = document.createElement("button");
            b.type = "button";
            b.className = "lm_spawn";
            b.textContent = "+";
            b.title = "Open a window here: every window, by its group";
            b.setAttribute("aria-label", "Open a window here");
            b.addEventListener("pointerdown", (ev) => ev.stopPropagation());
            b.addEventListener("click", (ev) => { ev.stopPropagation(); if (spawnOpen) closeSpawn(); else spawnInto(stack, b); });
            controls.prepend(b);
            const h = document.createElement("button");
            h.type = "button";
            h.className = "lm_hold";
            h.textContent = "\u2693\uFE0E";  // an anchor, drawn as text
            h.setAttribute("aria-label", "Hold this stack's size");
            h.addEventListener("pointerdown", (ev) => ev.stopPropagation());
            h.addEventListener("click", (ev) => { ev.stopPropagation(); hold(stack, !held.has(stack)); });
            controls.prepend(h);
            markHeld(stack);
        }
    }
    spawnButtons();
    layout.on("stateChanged", spawnButtons);

    // A window a person chooses -- its tab pressed, or its entry in ⊞ Windows or a
    // stack's + -- told to whoever asked (onChoose), after it is in front. A window the
    // page brings forward itself is not chosen, and a tab's ✕ chooses nothing.
    const choosers = [];
    function chosen(id) { for (const fn of choosers) fn(id); }
    host.addEventListener("pointerdown", (ev) => {
        const tab = ev.target.closest(".lm_tab");
        if (!tab || ev.target.closest(".lm_close_tab")) return;
        for (const stack of stacksOf(layout.rootItem)) {
            const found = (stack.header?.tabs || []).find((t) => t.element === tab);
            if (found && found.componentItem) { const id = found.componentItem.id; setTimeout(() => chosen(id), 0); return; }
        }
    });

    // ⊞ Windows' first row, given the page's own see-through (`look`): its switch, and
    // how opaque a window is then, a slider that turns it on as it moves. The page keeps
    // both and calls seeThrough; the row says what it was told.
    function seeThroughRow(look) {
        const row = document.createElement("div");
        row.className = "see-through-row";
        const b = document.createElement("button");
        b.type = "button";
        b.className = "window-item see-through-item";
        const range = document.createElement("input");
        range.type = "range";
        range.className = "see-through-level";
        Object.assign(range, { min: String(look.min ?? 10), max: String(look.max ?? 90), step: String(look.step ?? 5) });
        range.setAttribute("aria-label", "How opaque a window is, see-through");
        const said = document.createElement("span");
        said.className = "see-through-said";
        let on = !!look.on, level = Math.round(Number(look.opacity) * 100);
        const paint = () => {
            b.textContent = `${on ? "◉" : "○"} See-through`;
            b.setAttribute("aria-pressed", String(on));
            b.title = on ? `See-through: the world shows through every window, each ${level}% opaque. Pressed, the windows are solid again${look.key ? ` (${look.key})` : ""}`
                : `Solid windows. Pressed, the world is drawn under every window and shows through it, each ${level}% opaque${look.key ? ` (${look.key})` : ""}`;
            range.value = String(level);
            range.title = `How opaque a window is, see-through: ${level}%. Moved, see-through is on`;
            said.textContent = `${level}%`;
        };
        b.addEventListener("click", () => { on = !on; look.set({ on }); paint(); });
        range.addEventListener("input", () => { on = true; level = Number(range.value); look.set({ on, opacity: level / 100 }); paint(); });
        paint();
        row.append(b, range, said);
        return row;
    }

    // The views, each an entry that lays its windows out: drawn into a menu of the
    // page's (its ⚙ View), under their heading.
    function fillViews(into, done, own) {
        into.replaceChildren();
        const viewsHead = document.createElement("div");
        viewsHead.className = "spawn-group";
        viewsHead.textContent = "Views";
        into.append(viewsHead);
        for (const [id, v] of views) {
            if (v.listed === false) continue;  // a journey's, laid out by the Tour box going to it
            const b = document.createElement("button");
            b.type = "button";
            b.className = "window-item view-item";
            b.dataset.view = id;
            b.textContent = v.label || v.title;
            const missing = api.viewMissing(id);
            const offer = own ? own.offer(id) : { refused: missing ? `${v.title} lays out ${missing.title}'s windows: open ${missing.title} first${missing.hint ? ` (${missing.hint})` : ""}` : null };
            // Greyed where it cannot be laid out now, as every control the page greys is
            // (can.js): "Disabled: <why>. <what it does>". The page's own press says why
            // as well, so its entry is pressed all the same, disabled to assistive
            // technology alone (aria-disabled); without one it is disabled.
            setReason(b, offer.refused || null, offer.title || `The windows laid out as ${v.title}`);
            if (own) b.disabled = false;
            b.addEventListener("click", () => { if (own) own.press(id); else api.applyView(id); if (done) done(); });
            into.append(b);
        }
    }

    function fillMenu(into, done, look) {
        into.replaceChildren();
        if (look) into.append(seeThroughRow(look));
        for (const [group, rs] of windowsByGroup()) {
            const head = document.createElement("div");
            head.className = "spawn-group";
            head.textContent = group;
            wearGroup(head, group);
            into.append(head);
            for (const r of rs) {
                const b = windowButton(r, false);
                b.addEventListener("click", () => { api.open(r.id); chosen(r.id); if (done) done(); });
                into.append(b);
            }
        }
    }

    const api = {
        layout,
        /* Register a panel. `body` is an element the panel adopts or a function given
         * the slot to fill the first time the panel is in front of a person. `title`
         * is its tab, `hint` its tab's tooltip (else the title); `home` where it opens
         * ("column", "tabs", "beside", or another panel's id: a tab beside it), and
         * `after` the window it opens right under, in the column; `open`
         * whether it opens now when the layout does not hold it; `loud` a panel whose
         * tab and frame say it must be seen; `least` the least height of its stack, in
         * pixels, where it stands in a column (see the header). `onClose` is called when
         * it is closed; `onOpen` when its filled body is in front of a person again. */
        register(id, { title, tab = null, hint = null, body, home = "tabs", after = null, group = null, open = true, loud = false, least = 0, onClose = null, onOpen = null } = {}) {
            if (!knownTypes.has(id)) {
                // Not given in `known` or `transient`: the remembered layout was laid
                // out without it, so a reload has closed it, its room kept from the world.
                console.warn(`The window ${id} is not one the page gave panels.js as known or transient: a reload closes it.`);
                knownTypes.add(id); layout.registerComponentFactoryFunction(id, factory);
            }
            const r = record(id);
            r.title = title || id; r.tab = tab; r.hint = hint; r.loud = !!loud; r.group = group; r.after = after; r.least = Math.max(0, Number(least) || 0);
            r.home = HOMES.has(home) || (typeof home === "string" && home && home !== id) ? home : "tabs";
            r.onClose = onClose; r.onOpen = onOpen; r.registered = true;
            if (typeof body === "function") { r.mount = body; r.filled = false; } else if (body) {
                r.slot.appendChild(body);
                // Already in front of a person: told now, as a tab pressed would tell it.
                if (r.onOpen && r.container?.visible) queueMicrotask(() => { if (r.container?.visible && r.onOpen) r.onOpen(); });
            }
            const ci = item(id);
            if (ci) {
                ci.setTitle(r.tab || r.title);
                r.container?.tab && (r.container.tab.element.title = tipOf(r));
                if (r.container?.tab) wearGroup(r.container.tab.element, r.group);
                if (r.container) wearGroup(r.container.element, r.group);
                r.container?.element.classList.toggle("loud", r.loud);
                if (r.container?.visible && r.mount) { const mount = r.mount; r.mount = null; mount(r.slot); r.filled = true; }
            } else if (open && (!fromMemory || TRANSIENT.has(id) || !rememberedPanels.has(id))) {
                addAt(r, false);
            }
            return r.el;
        },
        /* Take a panel away for good; its onClose is called when it was open. Called
         * from its own onClose (its ✕), GoldenLayout is already taking it away. */
        unregister(id) {
            const r = records.get(id);
            if (!r) return;
            const ci = r.container ? item(id) : null;
            r.releasing = true;
            ci?.remove();
            r.el.remove();
            records.delete(id);
            if (ci && r.onClose) r.onClose();
        },
        /* Open a panel: shown where it is, else opened at its home -- or at `at`, a home
         * given for this once (a window the page opens of its own accord, in the column
         * rather than beside the world) -- its tab in front, its body filled before this
         * returns, so a verb sent to it next finds it. */
        open(id, { at = null } = {}) {
            const r = records.get(id);
            if (!r || !r.registered) return false;
            if (!item(id)) addAt(r, true, at && at !== id ? at : r.home);
            const shown = show(id);
            const stack = item(id)?.parentItem;
            if (minimised.has(stack)) unminimise(stack);
            if (aside.delete(stack)) layAsideUp(stack?.parent);
            // Opened in the wake of a press in another window (a row pressed in Site
            // fills Selected), that window stays the one in use.
            if (stack) { if (performance.now() - pressedAt > 600) { inUse = stack; r.opened = performance.now(); } scheduleFit(); }
            if (shown && r.mount && r.container?.visible) { const mount = r.mount; r.mount = null; mount(r.slot); r.filled = true; }
            return shown;
        },
        close(id) {
            const ci = item(id);
            if (!ci) return false;
            ci.remove();
            return true;
        },
        /* Every stack but those holding one of `keep`'s windows put aside: minimised to
         * its tabs whatever it holds, where it stands in a column beside a stack that is
         * kept. A column that keeps none is narrowed whole, to its tabs' width, in its
         * row. A loud window's stack is kept, and so is the world's. `null` puts none
         * aside. A stack put aside comes back when it is wanted by the next call, a tab
         * of it is pressed, or a window of it is opened. The ids put aside. */
        setAside(keep) {
            for (const stack of [...aside]) if (!stack.parent) aside.delete(stack);
            const wanted = keep ? new Set(keep) : null;
            const stacks = new Set([...records.values()].filter((r) => r.registered).map((r) => item(r.id)?.parentItem).filter(Boolean));
            const kept = (stack) => !wanted || stack === worldStack() || held.has(stack) || stack.contentItems.some((c) => wanted.has(c.id) || records.get(c.id)?.loud);
            const out = [];
            for (const stack of stacks) {
                if (kept(stack)) aside.delete(stack);
                else { aside.add(stack); out.push(...stack.contentItems.map((c) => c.id)); }
            }
            // Every column and row, the deepest first.
            const holders = [];
            const walk = (it, depth) => { if (it.isColumn || it.isRow) holders.push([depth, it]); if (!it.isStack) it.contentItems.forEach((c) => walk(c, depth + 1)); };
            if (layout.rootItem) walk(layout.rootItem, 0);
            for (const [, it] of holders.sort((a, b) => b[0] - a[0])) layAside(it);
            return out;
        },
        /* The window has nothing to show (`empty`), or has again: see the header. */
        setEmpty(id, empty = true) {
            const r = records.get(id);
            if (!r || r.empty === !!empty) return false;
            r.empty = !!empty;
            r.container?.tab?.element.classList.toggle("empty", r.empty);
            const ci = item(id);
            if (!ci) return true;
            const stack = ci.parentItem;
            if (r.empty && stack.getActiveComponentItem() === ci) {
                const full = stack.contentItems.find((c) => !isEmpty(c));
                if (full) {
                    if (!gaveFront.has(stack)) gaveFront.set(stack, ci);
                    stack.setActiveComponentItem(full, false);
                }
            }
            if (!r.empty && gaveFront.get(stack) === ci) {
                gaveFront.delete(stack);
                stack.setActiveComponentItem(ci, false);
            }
            fitEmpty(stack);
            return true;
        },
        /* The window does not apply to what is selected, and `why` says so in one
         * sentence with no full stop; or it applies again (`why` null). Greyed, it says
         * the sentence in place of its own content -- over it, with `keep`, where the
         * window has something of its own to offer still -- and its tab and its entry
         * in ⊞ Windows and a stack's + are greyed with it. It opens all the same. */
        setApplies(id, why = null, { keep = false } = {}) {
            const r = records.get(id);
            if (!r) return false;
            why = why || null;
            if (r.off === why && !!r.offKeeps === !!(why && keep)) return false;
            r.off = why; r.offKeeps = !!(why && keep);
            r.el.classList.toggle("off", !!why);
            r.el.classList.toggle("off-keeps", r.offKeeps);
            if (why) {
                if (!r.note) { r.note = document.createElement("p"); r.note.className = "panel-off"; }
                r.note.textContent = `${why}.`;
                if (r.note.parentElement !== r.el) r.el.insertBefore(r.note, r.slot);
            } else r.note?.remove();
            const element = r.container?.tab?.element;
            if (element) { element.classList.toggle("off", !!why); element.title = tipOf(r); }
            for (const b of document.querySelectorAll(".window-item[data-window]")) if (b.dataset.window === id) markEntry(b, r);
            return true;
        },
        /* A panel's tab says something new -- a count -- and wears `flag` as a class
         * while it is given (Problems' count, red). */
        retitle(id, title, { flag = null } = {}) {
            const r = records.get(id);
            if (!r) return false;
            r.title = title;
            const element = r.container?.tab?.element;
            if (element && r.flag) element.classList.remove(r.flag);
            r.flag = flag;
            const ci = item(id);
            if (ci) ci.setTitle(r.tab || title);
            if (element) { if (flag) element.classList.add(flag); element.title = r.hint || title; }
            return true;
        },
        /* The panel's frame pulses, for a loud one that has just opened. */
        alert(id) {
            const el = records.get(id)?.container?.element;
            if (!el) return false;
            el.classList.remove("alert");
            void el.offsetWidth;  // the animation starts again
            el.classList.add("alert");
            return true;
        },
        /* Open and in front, closed; else opened. */
        toggle(id) { return this.isShown(id) ? this.close(id) : this.open(id); },
        /* The world alone (its stack maximised), or everything back. */
        worldAlone(on = true) {
            const ws = worldStack();
            if (!ws) return false;
            if (!!on !== isWorldAlone()) ws.toggleMaximise();
            return isWorldAlone();
        },
        isWorldAlone,
        /* A window's stack maximised over the layout, the window in front in it, as its
         * stack's own button and a double-click on its tab do; or put back. Whether it is
         * maximised now. */
        maximise(id, on = true) {
            const ci = item(id);
            const stack = ci?.parentItem;
            if (!stack) return false;
            if (on) stack.setActiveComponentItem(ci, false);
            if (!!on !== !!stack.isMaximised) stack.toggleMaximise();
            return !!stack.isMaximised;
        },
        isMaximised(id) { return !!item(id)?.parentItem?.isMaximised; },
        isOpen(id) { return !!item(id); },
        /* In the layout, its tab in front, and not behind the world alone. */
        isShown(id) {
            const ci = item(id);
            if (!ci) return false;
            if (isWorldAlone() && id !== WORLD) return false;
            return ci.parentItem.getActiveComponentItem() === ci;
        },
        /* The panel's pinned slot: above its body, out of its scrolling. */
        pinnedSlot(id) { const r = records.get(id); return r ? r.el.querySelector(":scope > .panel-pinned") : null; },
        state(id) {
            const r = records.get(id);
            if (!r && id !== WORLD) return null;
            const ci = item(id);
            const stack = ci?.parentItem;
            return {
                id, title: r ? r.title : "World", home: r ? r.home : "world", group: r ? r.group : null, loud: !!(r && r.loud),
                // A window a remembered layout names is known before it is registered.
                registered: r ? r.registered : true,
                empty: !!(r && r.empty), off: r ? r.off || null : null, minimised: !!(ci && isLow(ci.parentItem)), aside: !!(ci && aside.has(ci.parentItem)), inUse: !!(stack && stack === inUse), asking: !!(r && r.ask), moved: moved.get(id)?.at || null, held: !!(stack && held.has(stack)), lent: stack ? lent.get(stack) || 0 : 0,
                open: !!ci, shown: this.isShown(id), where: ci ? "layout" : "closed",
                stack: stack ? stack.contentItems.map((c) => c.id) : [],
            };
        },
        list() { return [WORLD, ...records.keys()].map((id) => this.state(id)); },
        /* The page's own layout again, whatever a person made of it. */
        reset() { return this.applyView("default"); },
        /* Whether the browser holds the layout as it stands: false while a change is
         * waiting to be written, and while one has been made that the layout has not
         * yet said it made. True where nothing can be remembered. */
        remembered() {
            try {
                const out = remembering();
                return !saving && (!out || localStorage.getItem(storageKey) === out);
            } catch (e) { return true; }
        },
        /* A view: a named arrangement of windows, the page's own ("default") or one a
         * page defines -- `layout` in rows, columns and stacks of window ids (see
         * resolveView), the window it cannot be laid out without (`requires`) and how a
         * person opens that window (`hint`), said where the view is refused; `label` is
         * its entry's words where a list names it otherwise than its title (the ring's
         * cell's, "Part view"). A window a view leaves out is closed; one made for the
         * moment that was open stays open, at its home. */
        defineView(id, { title, label = null, layout: spec, requires = null, hint = null, listed = true }) { views.set(id, { title: title || id, label, spec, requires, hint, listed }); },
        views() { return [...views].map(([id, v]) => ({ id, title: v.title, label: v.label || v.title, requires: v.requires, listed: v.listed })); },
        /* The window a view needs and the page has not got now ({ id, title, hint }), else null. */
        viewMissing(id) {
            const view = views.get(id);
            if (!view || !view.requires || records.get(view.requires)?.registered) return null;
            return { id: view.requires, title: view.title, hint: view.hint };
        },
        applyView(id) {
            const view = views.get(id);
            if (!view || this.viewMissing(id)) return false;
            const root = view.spec ? resolveView(view.spec) : null;
            if (view.spec && !root) return false;
            fromMemory = false;
            const wereOpen = new Set([...records.values()].filter((r) => TRANSIENT.has(r.id) && item(r.id)).map((r) => r.id));
            for (const r of records.values()) r.releasing = true;
            layout.loadLayout(root ? { ...DEFAULT_LAYOUT, root } : DEFAULT_LAYOUT);
            tabsForDrops();
            for (const r of records.values()) {
                r.releasing = false;
                if (wereOpen.has(r.id) && r.registered && !item(r.id)) addAt(r, false);
            }
            for (const r of records.values()) if (r.container?.visible && r.onOpen && r.filled) r.onOpen();
            minimised.clear(); aside.clear(); asideBase.clear(); lent.clear(); quiet.clear(); held.clear(); sizedBefore.clear(); moved.clear();
            gaveFront.clear();
            fitEveryEmpty();
            keepLeast();
            remember();
            for (const fn of viewers) fn(id);
            return true;
        },
        /* The header's Windows menu, drawn into `into` each time it opens: every window
         * by its group, each opened (or brought in front) by a press. `done()` is called
         * after a press. `seeThrough`, the page's: { on, opacity
         * (a fraction), min, max, step (per cent), key (its shortcut, as said),
         * set({ on, opacity }) }, a row above them: its switch, and a slider of how
         * opaque a window is. */
        fillMenu(into, { done = null, seeThrough: look = null } = {}) { fillMenu(into, done, look); },
        /* The views, drawn into `into` each time the menu that holds them opens: a
         * heading, then an entry a view (`.view-item[data-view]`), its windows laid out
         * by a press. `done()` is called after a press. `views` is the page's own way
         * with a view, where it has one: { offer(id) -> { refused, title }, press(id) }
         * -- why the view cannot be laid out now (else null) and what its entry says,
         * and the press itself, which may open the window the view needs and says what
         * came of it. Without it a view is laid out by applyView, and one whose window
         * the page has not got is disabled. */
        fillViews(into, { done = null, views: own = null } = {}) { fillViews(into, done, own); },
        /* See-through windows (see the header): on, every window but the world's drawn
         * `opacity` opaque (a fraction) over the world laid under the whole layout; off,
         * solid, the world in its own window. */
        seeThrough(on = true, { opacity = null } = {}) { seeThrough(!!on, opacity); return !!through; },
        isSeeThrough() { return !!through; },
        /* `fn(frame)` is told where the world's window stands in the world's element --
         * { x, y, width, height }, pixels -- each time that changes while see-through,
         * and null when it is not; at once, with where it stands now. */
        onFrame(fn) { framers.push(fn); fn(JSON.parse(framed)); },
        /* `fn(id)` is told of each window closed by its ✕ or by the page; a window a view
         * leaves out as it is laid out is not told. */
        onClosed(fn) { closers.push(fn); },
        /* `fn(id)` is told of each view laid out, after its windows stand. */
        onView(fn) { viewers.push(fn); },
        /* `fn(id, front)` is told as a window comes in front of its stack (true) and as
         * another takes its place there (false), whoever brought that about. */
        onFront(fn) { fronters.push(fn); },
        /* `fn(id)` is told of each window a person chooses: its tab, ⊞ Windows, a +. */
        onChoose(fn) { choosers.push(fn); },
        /* Up, down, Home and End along a list's buttons: a menu's keys. */
        stepFocus,
        /* How many pixels of height the column under window `id` could give a stack
         * opened in it: what its stacks show beyond what they hold, each keeping the
         * least a giver keeps, less a splitter -- the window in use and a held stack
         * giving nothing. 0 where `id` stands in no column. */
        roomUnder(id) {
            const column = item(id)?.parentItem?.parent;
            if (!column?.isColumn) return 0;
            const span = column.element.getBoundingClientRect().height - LAYOUT_SETTINGS.dimensions.borderWidth * (column.contentItems.length - 1);
            let room = -LAYOUT_SETTINGS.dimensions.borderWidth;
            for (const c of column.contentItems) {
                if (!takesPart(c) || c === inUse) continue;
                const own = ((c.size - (lent.get(c) || 0)) * span) / 100, px = wants(c);
                room += Math.max(0, own - Math.max(px ?? own, GIVER_LEAST));
            }
            return Math.max(0, Math.round(room));
        },
        /* The columns sized to what their windows hold, now, without waiting for the
         * settle: see "a window follows what it holds" above. */
        fit() { clearTimeout(fitTimer); fitNow(); },
        /* A window's stack held at the size it has (see the header), or let go. Whether
         * it is held now. */
        hold(id, on = true) { const stack = item(id)?.parentItem; hold(stack, on); return !!stack && held.has(stack); },
        /* A window asks for room: `el`, an element in it, must be seen (see the header).
         * An element anywhere in a window says the same by a `panels:ask` event that
         * bubbles, and that it need not be seen any more by one whose detail is
         * { over: true }. Whether a window took the ask. */
        ask(el) { return ask(el); },
        /* The window asks for nothing any more. */
        askOver(id) { return ask(null, id); },
        destroy() {
            clearTimeout(fitTimer);
            fitWatch.disconnect();
            fitSized.disconnect();
            host.removeEventListener("pointerdown", onFitDown, true);
            host.removeEventListener("focusin", onFitDown, true);
            host.removeEventListener("pointerup", onFitUp, true);
            host.removeEventListener("panels:ask", onAsk);
            closeSpawn();
            seeThrough(false);
            watcher?.disconnect();
            window.removeEventListener("keydown", onKey);
            window.removeEventListener("pagehide", flush);
            for (const r of records.values()) r.releasing = true;
            layout.destroy();
        },
    };
    return api;
}
