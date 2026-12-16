.pragma library

const ACCENTS = /[̀-ͯ]/g;

function fold(text) {
    return String(text || "").normalize("NFD").replace(ACCENTS, "").toLowerCase();
}

// 0 when `query` is not a subsequence of `text`, otherwise a score in ]0, 10].
// Prefixes rank above word starts, which rank above plain substrings and scattered letters.
function score(query, text) {
    const q = fold(query).trim();
    const t = fold(text);
    if (!q || !t)
        return 0;
    if (t === q)
        return 10;
    if (t.startsWith(q))
        return 8 + q.length / t.length;
    const at = t.indexOf(q);
    if (at > 0)
        return (/[\s\-_.]/.test(t[at - 1]) ? 6 : 4) + q.length / t.length;

    let points = 0;
    let position = -1;
    let run = 0;
    for (const letter of q) {
        if (letter === " ")
            continue;
        const next = t.indexOf(letter, position + 1);
        if (next < 0)
            return 0;
        run = next === position + 1 ? run + 1 : 0;
        const wordStart = next === 0 || /[\s\-_.]/.test(t[next - 1]);
        points += 1 + run + (wordStart ? 2 : 0);
        position = next;
    }
    return Math.min(3, points / (q.length * 3) + 0.2);
}
