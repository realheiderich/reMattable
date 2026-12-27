.pragma library

// Der Spielstand als PDF, damit ihn die reMarkable-Cloud wie jedes Dokument abgleicht. Er steckt als Anhang darin:
//   SCHACH-SICHERUNG 1 <Zeit in ms> <Bytes> <CRC-32>, Zeilenumbruch, JSON
// Alles ist reines ASCII, also ist ein Zeichen ein Byte. backend/entry.c sucht dieselbe Kennung.

var KENNUNG = "SCHACH-SICHERUNG 1 ";
var TAFEL = tafel();

function tafel() {
    const t = [];
    for (let i = 0; i < 256; i++) {
        let c = i;
        for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xEDB88320 : c >>> 1;
        t.push(c);
    }
    return t;
}

function crc32(text) {
    let c = -1;
    for (let i = 0; i < text.length; i++) c = TAFEL[(c ^ text.charCodeAt(i)) & 255] ^ (c >>> 8);
    return ("0000000" + ((c ^ -1) >>> 0).toString(16)).slice(-8);
}

function stellen(zahl, n) {
    return ("0000" + zahl).slice(-n);
}

// "2026-12-27"
function tag(jetzt) {
    const d = new Date(jetzt);
    return d.getFullYear() + "-" + stellen(d.getMonth() + 1, 2) + "-" + stellen(d.getDate(), 2);
}

// "27.12.2026"
function datum(jetzt) {
    return tag(jetzt).split("-").reverse().join(".");
}

// inhalte: Name -> Text oder null
function packe(inhalte, jetzt) {
    const json = JSON.stringify(inhalte).replace(/[\u007f-\uffff]/g, z => "\\u" + ("000" + z.charCodeAt(0).toString(16)).slice(-4));
    return KENNUNG + jetzt + " " + json.length + " " + crc32(json) + "\n" + json;
}

// Liefert {zeit, inhalte} oder null, wenn etwas fehlt oder beschädigt ist.
function lies(text) {
    const m = /^SCHACH-SICHERUNG 1 (\d{1,15}) (\d{1,9}) ([0-9a-f]{8})\n/.exec(text || "");
    if (!m) return null;
    const json = text.substr(m[0].length, Number(m[2]));
    if (json.length !== Number(m[2]) || crc32(json) !== m[3]) return null;
    try {
        const inhalte = JSON.parse(json);
        return inhalte && typeof inhalte.stand === "string" ? { zeit: Number(m[1]), inhalte: inhalte } : null;
    } catch (fehler) {
        return null;
    }
}

function strom(kopf, inhalt) {
    return "<< " + kopf + "/Length " + inhalt.length + " >>\nstream\n" + inhalt + "\nendstream";
}

// Eine Seite im Format des Tablets, der Stand als Anhang
function pdf(inhalte, jetzt) {
    const seite = "BT /F 20 Tf 24 400 Td (Schach-Sicherung) Tj /F 13 Tf 0 -28 Td (" + datum(jetzt) + ") Tj "
        + "0 -40 Td (Die neueste nicht l\\366schen,) Tj 0 -18 Td (\\344ltere k\\366nnen weg.) Tj ET";
    const teile = [
        "<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles << /Names [(schach.txt) 6 0 R] >> >> >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 260 462] /Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        strom("", seite),
        "<< /Type /Filespec /F (schach.txt) /EF << /F 7 0 R >> >>",
        strom("/Type /EmbeddedFile ", packe(inhalte, jetzt))
    ];
    let text = "%PDF-1.4\n", verzeichnis = "0000000000 65535 f \n";
    teile.forEach((t, i) => {
        verzeichnis += ("000000000" + text.length).slice(-10) + " 00000 n \n";
        text += (i + 1) + " 0 obj\n" + t + "\nendobj\n";
    });
    return text + "xref\n0 " + (teile.length + 1) + "\n" + verzeichnis
        + "trailer\n<< /Size " + (teile.length + 1) + " /Root 1 0 R >>\nstartxref\n" + text.length + "\n%%EOF\n";
}
