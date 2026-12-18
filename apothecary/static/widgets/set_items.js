/* A set's items as the Set and Badge windows read and write them (widgets/set.js,
 * widgets/badge.js).
 *
 * One plate's marks as listed are its list, staged whole. A batch's or a joined piece's
 * badges are a grid's cells, and one plate's marks from two words are the words'
 * (`set.grid`): the server answers every item as the part makes it (`item.given`), and
 * the part's list holds only the items changed by hand, each at its place, null where
 * an item is the grid's or the words' own. A list as the part ships it (`set.shipped`,
 * one plate's three marks) holds none changed. An item written is written at its place
 * alone, so the others go on following the grid or the words.
 *
 * itemsOf(set, staged) -> [item]
 * withItem(set, staged, at, item) -> the list to stage
 */

// A value as text whatever order its keys were written in, for comparing two.
const canon = (v) => (Array.isArray(v) ? `[${v.map(canon).join(",")}]`
    : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canon(v[k])}`).join(",")}}`
    : JSON.stringify(v));

// The items changed by hand, each at its place: none where the list is as shipped.
function changed(set, staged) {
    const list = staged?.[set.field] || [];
    return set.shipped && canon(list) === canon(set.shipped) ? [] : list;
}

export function itemsOf(set, staged) {
    if (!set) return [];
    if (!set.grid) return staged?.[set.field] || [];
    const list = changed(set, staged);
    return (set.items || []).map((item, i) => list[i] ?? item.given);
}

export function withItem(set, staged, at, item) {
    const list = (set.grid ? changed(set, staged) : staged?.[set.field] || []).map((one) => (one == null ? null : { ...one }));
    if (set.grid) while (list.length <= at) list.push(null);
    list[at] = item;
    return list;
}
