.pragma library

// Schachuhr, Zeiten in ms: {w, b, bonus}. "w" und "b" sind die Restzeiten vor dem jetzigen Zug.

var MINUTEN = [0, 5, 10, 15, 30, 60];   // 0 = ohne Uhr
var BONUS = [0, 5, 10, 30];             // Sekunden je Zug
var LUECKE = 15000;                     // länger liegt nie zwischen zwei Takten: dann hat das Tablet geschlafen

function neu(minuten, bonus) {
    return minuten ? { w: minuten * 60000, b: minuten * 60000, bonus: (bonus || 0) * 1000 } : null;
}

function gueltig(uhr) {
    return !uhr || ["w", "b", "bonus"].every(n => Number.isFinite(uhr[n]) && uhr[n] >= 0);
}

// Schlaf und eine zurückgestellte Geräteuhr zählen nicht.
function vergangen(seit, jetzt) {
    const ms = jetzt - seit;
    return ms > 0 && ms < LUECKE ? ms : 0;
}

// Über einer Minute springt die laufende Anzeige nur alle zehn Sekunden, damit das Display ruhig bleibt.
function schritt(rest) {
    return rest > 60000 ? 10000 : 1000;
}

// ms bis zum nächsten Sprung der Anzeige
function bisSprung(rest) {
    return rest % schritt(rest) || schritt(rest);
}

// "9:50", "0:07", "1:00:00"
function text(rest, laeuft) {
    const weite = laeuft ? schritt(rest) : 1000;
    const s = Math.ceil(Math.max(0, rest) / weite) * weite / 1000;
    const zwei = n => (n < 10 ? "0" : "") + n;
    const m = Math.floor(s / 60);
    return (m >= 60 ? Math.floor(m / 60) + ":" + zwei(m % 60) : m) + ":" + zwei(s % 60);
}
