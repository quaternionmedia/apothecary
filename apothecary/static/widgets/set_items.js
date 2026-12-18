/* A set's items as the Set and Badge windows read and write them (widgets/set.js,
 * widgets/badge.js).
 *
 * One plate's marks are its list, staged whole. A batch's or a joined piece's badges are
 * a grid's cells (`set.grid`): the server answers every cell as the part makes it
 * (`item.given`), and the part's list holds only the cells changed by hand, each at its
 * place, null where a cell is the grid's own. A cell written is written at its place
 * alone, so the others go on following the grid's emoji.
 *
 * itemsOf(set, staged) -> [item]
 * withItem(set, staged, at, item) -> the list to stage
 */

export function itemsOf(set, staged) {
    if (!set) return [];
    const list = staged?.[set.field] || [];
    if (!set.grid) return list;
    return (set.items || []).map((item, i) => list[i] ?? item.given);
}

export function withItem(set, staged, at, item) {
    const list = (staged?.[set.field] || []).map((one) => (one == null ? null : { ...one }));
    if (set.grid) while (list.length <= at) list.push(null);
    list[at] = item;
    return list;
}
