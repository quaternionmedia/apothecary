/* What was done in the world, to take back and put again.
 *
 * One list for the page: a piece moved, a camera moved, turned or tilted, a layer
 * shown or hidden, a depth changed, the Workspace's slider moved. Each entry says what
 * was done (`said`) and holds two acts, `undo` and `redo`, which may be asynchronous
 * (a move is sent to the server). Undo runs the newest entry's `undo` and moves it to
 * the redo side; Redo runs it forward again. A new entry empties the redo side, as a
 * text editor's does.
 *
 * An act that fails leaves its entry where it was and says why. While an act runs,
 * nothing is recorded: what the act itself changes is not a new thing done.
 *
 *   makeWorldHistory({ keep })   { record, undo, redo, depth, clear }
 *   record({ said, undo, redo }) true when it was kept
 *   undo(), redo()               a promise of { ok, said }
 *   depth()                      { undo, redo }: how many of each wait
 *
 * Plain ES module, no dependencies.
 */

export const WORLD_HISTORY_KEEP = 100;

export function makeWorldHistory({ keep = WORLD_HISTORY_KEEP } = {}) {
    const done = [];
    const undone = [];
    let busy = false;

    function record(entry) {
        if (busy || !entry || typeof entry.undo !== "function" || typeof entry.redo !== "function") return false;
        done.push(entry);
        if (done.length > keep) done.shift();
        undone.length = 0;
        return true;
    }

    async function step(from, to, verb) {
        if (busy) return { ok: false, said: `Still ${verb}ing the last one` };
        const entry = from[from.length - 1];
        if (!entry) return { ok: false, said: `Nothing to ${verb}` };
        busy = true;
        try {
            await entry[verb]();
            from.pop();
            to.push(entry);
            return { ok: true, said: `${verb === "undo" ? "Undid" : "Redid"}: ${entry.said}` };
        } catch (err) {
            return { ok: false, said: `Could not ${verb} "${entry.said}": ${err && err.message ? err.message : err}` };
        } finally {
            busy = false;
        }
    }

    return {
        record,
        undo: () => step(done, undone, "undo"),
        redo: () => step(undone, done, "redo"),
        depth: () => ({ undo: done.length, redo: undone.length }),
        clear() { done.length = 0; undone.length = 0; },
    };
}
