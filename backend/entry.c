// Hintergrundprogramm: verbindet die Oberfläche (AppLoad), das Schachprogramm und den Speicher.
// Protokoll und Verhalten: BAUENTWURF.md, Abschnitt "Hintergrundprogramm".

#define _GNU_SOURCE
#define _DARWIN_C_SOURCE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#endif

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif

enum { EIN_MAX = 128 * 1024 };          // größtes Paket von der Oberfläche
enum { BLOCK_MAX = 32000 };             // Engine-Zeilen je Nachricht (< 32 KB)
enum { TEIL_MAX = 8000 };               // Dateiinhalt je Nachricht
enum { DATEI_MAX = 4 * 1024 * 1024 };
enum { SICHERUNG_MAX = 16 * 1024 * 1024 };
enum { STAU_MAX = 1024 * 1024 };        // ab so viel Ungesendetem muss die Engine warten
enum { AN_ENGINE_MAX = 256 * 1024 };
enum { MULTIPV_MAX = 256 };
#ifdef TEST_FD
enum { WARTEN_MS = 1000 };  // am Mac weckt das Verschwinden der Gegenseite poll nicht
#else
enum { WARTEN_MS = -1 };
#endif

static long long jetzt_ms(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

static void schlafe_ms(int ms) {
    struct timespec t = { ms / 1000, (ms % 1000) * 1000000L };
    nanosleep(&t, NULL);
}

static void *speicher(void *alt, size_t n) {
    void *p = realloc(alt, n);
    if (!p) exit(1);
    return p;
}

static void stelle_fd_ein(int fd) {
    fcntl(fd, F_SETFD, FD_CLOEXEC);
    fcntl(fd, F_SETFL, fcntl(fd, F_GETFL) | O_NONBLOCK);
}

// ---------- Nachrichten an die Oberfläche ----------

struct paket { struct paket *weiter; size_t n; char daten[]; };
static struct paket *erstes, *letztes;
static size_t stau;
static int sock = -1;
static int sock_voll;   // ENOBUFS (nur Datagramm am Mac): kurz warten statt auf POLLOUT
static int sock_tot;    // Senden geht nicht mehr; schon Angekommenes wird noch ausgeführt

static void reihe_ein(const void *a, size_t na, const void *b, size_t nb) {
    struct paket *p = speicher(NULL, sizeof *p + na + nb);
    p->weiter = NULL;
    p->n = na + nb;
    memcpy(p->daten, a, na);
    if (nb) memcpy(p->daten + na, b, nb);
    if (letztes) letztes->weiter = p; else erstes = p;
    letztes = p;
    stau += p->n;
}

// Nachricht aus Vorspann und Inhalt; zusammen nie leer und < 32 KB.
static void sende2(int32_t typ, const char *a, size_t na, const char *b, size_t nb) {
    if (na + nb == 0 || sock_tot) return;
    int32_t kopf[2] = { typ, (int32_t)(na + nb) };
    reihe_ein(kopf, sizeof kopf, NULL, 0);
    reihe_ein(a, na, b, nb);
}

static void sende(int32_t typ, const char *text) {
    sende2(typ, text, strlen(text), NULL, 0);
}

static void schreibe_an_oberflaeche(void) {
    sock_voll = 0;
    while (erstes) {
        ssize_t r = send(sock, erstes->daten, erstes->n, MSG_NOSIGNAL);
        if (r < 0) {
            if (errno == EINTR) continue;
            if (errno == ENOBUFS) sock_voll = 1;
            else if (errno != EAGAIN && errno != EWOULDBLOCK) sock_tot = 1;
            return;
        }
        struct paket *p = erstes;
        erstes = p->weiter;
        if (!erstes) letztes = NULL;
        stau -= p->n;
        free(p);
    }
}

// ---------- Schachprogramm ----------

static pid_t engine_pid = -1;
static int engine_ein = -1, engine_aus = -1;    // stdin und stdout der Engine
static char an_engine[AN_ENGINE_MAX];
static size_t an_engine_n;
static char zeile[BLOCK_MAX];
static size_t zeile_n;
static int zeile_zu_lang;
static char *infos[MULTIPV_MAX + 1];
static char block[BLOCK_MAX];
static size_t block_n;
static long long neustarts[3];                  // Zeitpunkte der letzten Neustarts, 0 = frei

static void verwirf_infos(void) {
    for (int i = 0; i <= MULTIPV_MAX; i++) {
        free(infos[i]);
        infos[i] = NULL;
    }
}

static void sende_block(void) {
    sende2(101, block, block_n, NULL, 0);
    block_n = 0;
}

static void in_block(const char *s, size_t n) {
    if (block_n + n + 1 > sizeof block) sende_block();
    memcpy(block + block_n, s, n);
    block_n += n;
    block[block_n++] = '\n';
}

// Behält eine info-Zeile, wenn sie eine vollständige Bewertung mit Zugfolge ist.
static void merke_info(const char *s) {
    int score = 0, pv = 0;
    long nr = 1;
    const char *w = s + 5;
    if (!strncmp(w, "string ", 7)) return;
    while (*w && !pv) {
        size_t n = strcspn(w, " ");
        if (n == 5 && !memcmp(w, "score", 5)) score = 1;
        else if (n == 2 && !memcmp(w, "pv", 2)) pv = 1;
        else if (n == 10 && (!memcmp(w, "lowerbound", 10) || !memcmp(w, "upperbound", 10))) return;
        else if (n == 7 && !memcmp(w, "multipv", 7)) nr = strtol(w + n, NULL, 10);
        w += n;
        w += strspn(w, " ");
    }
    if (!score || !pv || nr < 1 || nr > MULTIPV_MAX) return;
    size_t n = strlen(s) + 1;
    infos[nr] = speicher(infos[nr], n);
    memcpy(infos[nr], s, n);
}

static void engine_zeile(const char *s, size_t n) {
    if (n == 0) return;
    if (!strncmp(s, "info ", 5)) {
        merke_info(s);
        return;
    }
    if (!strncmp(s, "bestmove", 8)) {
        for (int i = 1; i <= MULTIPV_MAX; i++)
            if (infos[i]) in_block(infos[i], strlen(infos[i]));
        verwirf_infos();
    }
    in_block(s, n);
}

// Liest, was da ist. Rückgabe 0: die Engine hat ihre Ausgabe geschlossen.
static int lies_engine(void) {
    char puffer[16384];
    ssize_t r = read(engine_aus, puffer, sizeof puffer);
    if (r < 0) return errno == EAGAIN || errno == EINTR;
    if (r == 0) return 0;
    for (ssize_t i = 0; i < r; i++) {
        char c = puffer[i];
        if (c == '\n') {
            if (zeile_n && zeile[zeile_n - 1] == '\r') zeile_n--;
            zeile[zeile_n] = 0;
            if (!zeile_zu_lang) engine_zeile(zeile, zeile_n);
            zeile_n = 0;
            zeile_zu_lang = 0;
        } else if (zeile_n < sizeof zeile - 1) {
            zeile[zeile_n++] = c;
        } else {
            zeile_zu_lang = 1;
        }
    }
    if (block_n) sende_block();
    return 1;
}

static void schreibe_an_engine(void) {
    while (an_engine_n) {
        ssize_t r = write(engine_ein, an_engine, an_engine_n);
        if (r < 0) {
            if (errno == EINTR) continue;
            if (errno != EAGAIN) an_engine_n = 0;   // Engine weg: das Lesende merkt es
            return;
        }
        an_engine_n -= (size_t)r;
        memmove(an_engine, an_engine + r, an_engine_n);
    }
}

static int starte_engine(void) {
    const char *pfad = getenv("SCHACH_ENGINE");
    if (!pfad || !*pfad) pfad = "./backend/stockfish";
    int ein[2], aus[2];
    if (pipe(ein)) return 0;
    if (pipe(aus)) {
        close(ein[0]);
        close(ein[1]);
        return 0;
    }
    pid_t eltern = getpid();
    pid_t pid = fork();
    if (pid == 0) {
        dup2(ein[0], 0);
        dup2(aus[1], 1);
        close(ein[0]); close(ein[1]); close(aus[0]); close(aus[1]);
        signal(SIGPIPE, SIG_DFL);
#ifdef __linux__
        prctl(PR_SET_PDEATHSIG, SIGKILL);
        if (getppid() != eltern) _exit(1);
#else
        (void)eltern;
#endif
        execl(pfad, pfad, (char *)NULL);
        _exit(127);
    }
    close(ein[0]);
    close(aus[1]);
    if (pid < 0) {
        close(ein[1]);
        close(aus[0]);
        return 0;
    }
    engine_pid = pid;
    engine_ein = ein[1];
    engine_aus = aus[0];
    stelle_fd_ein(engine_ein);
    stelle_fd_ein(engine_aus);
    return 1;
}

// Schließt die Leitungen, beendet den Prozess notfalls hart und sammelt ihn ein.
static void raeume_engine_auf(int schon_beendet) {
    if (!schon_beendet) {
        kill(engine_pid, SIGKILL);
        while (waitpid(engine_pid, NULL, 0) < 0 && errno == EINTR) {}
    }
    close(engine_ein);
    close(engine_aus);
    engine_pid = -1;
    engine_ein = engine_aus = -1;
    an_engine_n = zeile_n = 0;
    zeile_zu_lang = 0;
    verwirf_infos();
}

// Gewolltes Ende: quit, höchstens 500 ms warten.
static void beende_engine(void) {
    if (engine_pid < 0) return;
    schreibe_an_engine();
    if (write(engine_ein, "quit\n", 5) < 0) {}     // sonst reicht das Schließen
    close(engine_ein);
    engine_ein = -1;
    int fertig = 0;
    long long bis = jetzt_ms() + 500;
    while (!fertig && jetzt_ms() < bis) {
        char weg[4096];
        while (read(engine_aus, weg, sizeof weg) > 0 && jetzt_ms() < bis) {}
        fertig = waitpid(engine_pid, NULL, WNOHANG) == engine_pid;
        if (!fertig) schlafe_ms(5);
    }
    raeume_engine_auf(fertig);
}

// Die Engine ist unerwartet gestorben oder hängt: höchstens 3-mal in 60 s neu starten.
static void engine_gestorben(void) {
    raeume_engine_auf(0);
    long long t = jetzt_ms();
    for (int i = 0; i < 3; i++) {
        if (neustarts[i] && t - neustarts[i] < 60000) continue;
        neustarts[i] = t;
        sende(104, starte_engine() ? "neu" : "aus");
        return;
    }
    sende(104, "aus");
}

static void zur_engine(const char *d, size_t n) {
    if (n == 0) return;
    if (engine_pid < 0) {
        sende(104, "aus");
        return;
    }
    size_t zusatz = d[n - 1] != '\n';
    if (an_engine_n + n + zusatz > sizeof an_engine) {  // sie liest nicht mehr
        engine_gestorben();
        return;
    }
    memcpy(an_engine + an_engine_n, d, n);
    an_engine_n += n;
    if (zusatz) an_engine[an_engine_n++] = '\n';
}

// ---------- Ablage ----------

static char ordner[1024];

static int name_gueltig(const char *s, size_t n) {
    if (n < 1 || n > 32) return 0;
    for (size_t i = 0; i < n; i++)
        if (!((s[i] >= 'a' && s[i] <= 'z') || (s[i] >= '0' && s[i] <= '9') || s[i] == '-')) return 0;
    return 1;
}

static void pfad_zu(char *ziel, size_t platz, const char *name, const char *endung) {
    snprintf(ziel, platz, "%s/%s%s", ordner, name, endung);
}

static void lege_ordner_an(void) {
    char p[sizeof ordner];
    memcpy(p, ordner, sizeof p);
    for (char *s = p + 1; *s; s++) {
        if (*s != '/') continue;
        *s = 0;
        mkdir(p, 0755);
        *s = '/';
    }
    mkdir(p, 0755);
}

// NULL, wenn nicht lesbar (errno ENOENT nur, wenn es sie nicht gibt); sonst mit free freigeben.
static char *lies_datei(const char *pfad, size_t *n, off_t max) {
    int fd = open(pfad, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return NULL;
    struct stat st;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size > max) {
        close(fd);
        errno = EIO;
        return NULL;
    }
    char *d = speicher(NULL, (size_t)st.st_size + 1);
    size_t da = 0;
    while (da < (size_t)st.st_size) {
        ssize_t r = read(fd, d + da, (size_t)st.st_size - da);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) break;
        da += (size_t)r;
    }
    close(fd);
    if (da < (size_t)st.st_size) {
        free(d);
        errno = EIO;
        return NULL;
    }
    d[da] = 0;
    *n = da;
    return d;
}

// Fehlt die Datei, ist sie unlesbar oder leer, gilt die vorige Fassung. NULL mit errno ENOENT nur, wenn es beide nicht gibt.
static char *lies_fassung(const char *name, size_t *n) {
    char p[1100];
    pfad_zu(p, sizeof p, name, "");
    char *d = lies_datei(p, n, DATEI_MAX);
    if (d && *n) return d;
    int grund = d ? 0 : errno;
    size_t alt_n = 0;
    pfad_zu(p, sizeof p, name, ".alt");
    char *alt = lies_datei(p, &alt_n, DATEI_MAX);
    if (!alt || (d && !alt_n)) {
        free(alt);
        if (grund && grund != ENOENT) errno = grund;
        return d;
    }
    free(d);
    *n = alt_n;
    return alt;
}

static int schreibe_alles(int fd, const char *d, size_t n) {
    while (n) {
        ssize_t r = write(fd, d, n);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) return 0;
        d += r;
        n -= (size_t)r;
    }
    return 1;
}

static int schreibe_datei(const char *name, const char *d, size_t n) {
    char ziel[1100], neu[1100], alt[1100];
    pfad_zu(ziel, sizeof ziel, name, "");
    pfad_zu(neu, sizeof neu, name, ".neu");
    pfad_zu(alt, sizeof alt, name, ".alt");
    lege_ordner_an();
    int fd = open(neu, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (fd < 0) return 0;
    int gut = schreibe_alles(fd, d, n) && fsync(fd) == 0;
    if (close(fd)) gut = 0;
    if (gut && rename(ziel, alt) && errno != ENOENT) gut = 0;
    if (gut && rename(neu, ziel)) gut = 0;
    if (!gut) {
        unlink(neu);
        return 0;
    }
    // Erst damit überstehen auch die Umbenennungen einen Stromausfall.
    fd = open(ordner, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 0;
    gut = fsync(fd) == 0;
    close(fd);
    return gut;
}

static void melde_gespeichert(const char *name, size_t n, int gut) {
    if (n > 100) n = 100;
    sende2(102, name, n, "\nfehler", gut ? 0 : 7);
}

// Legt die Sicherung als PDF in "export", von dort holt sie der Import der Tablet-Oberfläche. Nur die letzte bleibt liegen.
static void schreibe_sicherung(const char *tag, const char *d, size_t n) {
    char p[1400];
    lege_ordner_an();
    snprintf(p, sizeof p, "%s/export", ordner);
    mkdir(p, 0755);
    DIR *v = opendir(p);
    for (struct dirent *e; v && (e = readdir(v));) {
        if (strncmp(e->d_name, "Schach-Sicherung-", 17)) continue;
        snprintf(p, sizeof p, "%s/export/%s", ordner, e->d_name);
        unlink(p);
    }
    if (v) closedir(v);
    snprintf(p, sizeof p, "%s/export/Schach-Sicherung-%s.pdf", ordner, tag);
    int fd = open(p, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    int gut = fd >= 0 && schreibe_alles(fd, d, n);
    if (fd >= 0 && close(fd)) gut = 0;
    sende(105, gut ? p : "fehler");
}

// Schneidet die nächste Zeile ab; 0, wenn kein Zeilenende da ist.
static int naechstes_feld(const char **d, size_t *n, const char **feld, size_t *feld_n) {
    const char *e = memchr(*d, '\n', *n);
    if (!e) return 0;
    *feld = *d;
    *feld_n = (size_t)(e - *d);
    *n -= *feld_n + 1;
    *d = e + 1;
    return 1;
}

static long zahl(const char *s, size_t n) {
    long z = 0;
    if (n < 1 || n > 6) return -1;
    for (size_t i = 0; i < n; i++) {
        if (s[i] < '0' || s[i] > '9') return -1;
        z = z * 10 + (s[i] - '0');
    }
    return z;
}

// Das gerade in Teilen ankommende Speichern.
static struct {
    int32_t typ;        // 2 Datei, 5 Sicherung
    char name[33];
    long teil, von;     // nächster erwarteter Teil; von = 0: keins
    char *daten;
    size_t n;
} offen;

static void melde_misslungen(int32_t typ, const char *name, size_t n) {
    if (typ == 5) sende(105, "fehler");
    else melde_gespeichert(name, n, 0);
}

static void speichern(int32_t typ, const char *d, size_t n) {
    const char *name, *a, *b;
    size_t name_n, a_n, b_n;
    if (!naechstes_feld(&d, &n, &name, &name_n)) {
        melde_misslungen(typ, d, n);
        return;
    }
    if (!name_gueltig(name, name_n) || !naechstes_feld(&d, &n, &a, &a_n) || !naechstes_feld(&d, &n, &b, &b_n)) {
        melde_misslungen(typ, name, name_n);
        return;
    }
    long teil = zahl(a, a_n), von = zahl(b, b_n);
    if (teil == 0 && von > 0) {
        offen.typ = typ;
        memcpy(offen.name, name, name_n);
        offen.name[name_n] = 0;
        offen.teil = 0;
        offen.von = von;
        offen.n = 0;
    }
    if (!offen.von || typ != offen.typ || teil != offen.teil || von != offen.von || strlen(offen.name) != name_n
        || memcmp(offen.name, name, name_n) || offen.n + n > (typ == 5 ? SICHERUNG_MAX : DATEI_MAX)) {
        offen.von = 0;
        melde_misslungen(typ, name, name_n);
        return;
    }
    offen.daten = speicher(offen.daten, offen.n + n + 1);
    memcpy(offen.daten + offen.n, d, n);
    offen.n += n;
    if (++offen.teil < offen.von) return;
    offen.von = 0;
    if (typ == 5) schreibe_sicherung(offen.name, offen.daten, offen.n);
    else melde_gespeichert(name, name_n, schreibe_datei(offen.name, offen.daten, offen.n));
}

static void anhaengen(const char *d, size_t n) {
    const char *f;
    size_t f_n;
    if (!naechstes_feld(&d, &n, &f, &f_n)) {
        melde_gespeichert(d, n, 0);
        return;
    }
    if (!name_gueltig(f, f_n)) {
        melde_gespeichert(f, f_n, 0);
        return;
    }
    char name[33];
    memcpy(name, f, f_n);
    name[f_n] = 0;

    // Die vorige Fassung nur, wenn die letzte fehlt oder leer ist. Ist diese da, aber nicht lesbar, ginge sonst etwas verloren.
    char p[1100];
    size_t alt_n = 0;
    pfad_zu(p, sizeof p, name, "");
    char *inhalt = lies_datei(p, &alt_n, DATEI_MAX);
    if (inhalt ? !alt_n : errno == ENOENT) {
        free(inhalt);
        pfad_zu(p, sizeof p, name, ".alt");
        inhalt = lies_datei(p, &alt_n, DATEI_MAX);
    }
    if (!inhalt && errno != ENOENT) {
        melde_gespeichert(f, f_n, 0);
        return;
    }
    int gut = 0;
    if (alt_n + n <= DATEI_MAX) {
        inhalt = speicher(inhalt, alt_n + n + 1);
        memcpy(inhalt + alt_n, d, n);
        gut = schreibe_datei(name, inhalt, alt_n + n);
    }
    free(inhalt);
    melde_gespeichert(f, f_n, gut);
}

static void melde_geladen(const char *name, size_t name_n, int teil, int von, const char *d, size_t n) {
    char kopf[200];
    int k = snprintf(kopf, sizeof kopf, "%.*s\n%d\n%d\n", (int)name_n, name, teil, von);
    sende2(103, kopf, (size_t)k, d, n);
}

// Länge des Teils ab d: höchstens TEIL_MAX, nie mitten in einem UTF-8-Zeichen.
static size_t teil_laenge(const char *d, size_t rest) {
    if (rest <= TEIL_MAX) return rest;
    size_t n = TEIL_MAX;
    while (n > TEIL_MAX - 3 && ((unsigned char)d[n] & 0xC0) == 0x80) n--;
    return n;
}

// Schickt den Inhalt in Teilen; NULL: gibt es nicht.
static void sende_inhalt(const char *name, size_t name_n, const char *inhalt, size_t inhalt_n) {
    if (!inhalt) {
        melde_geladen(name, name_n > 100 ? 100 : name_n, 0, 0, NULL, 0);
        return;
    }
    int von = 0;
    size_t i = 0;
    do {
        i += teil_laenge(inhalt + i, inhalt_n - i);
        von++;
    } while (i < inhalt_n);
    i = 0;
    for (int teil = 0; teil < von; teil++) {
        size_t l = teil_laenge(inhalt + i, inhalt_n - i);
        melde_geladen(name, name_n, teil, von, inhalt + i, l);
        i += l;
    }
}

static void laden(const char *d, size_t n) {
    char name[33];
    size_t datei_n = 0;
    char *inhalt = NULL;
    errno = ENOENT;
    if (name_gueltig(d, n)) {
        memcpy(name, d, n);
        name[n] = 0;
        inhalt = lies_fassung(name, &datei_n);
    }
    if (!inhalt && errno != ENOENT) {
        melde_geladen(d, n, 0, 0, "fehler", 6);
        return;
    }
    sende_inhalt(d, n, inhalt, datei_n);
    free(inhalt);
}

// ---------- Sicherung aus den Dokumenten des Tablets (dort nur lesen) ----------

// Ob der Wert von "feld" in den Angaben zu einem Dokument so beginnt
static int feld_beginnt(const char *json, const char *feld, const char *anfang) {
    const char *s = strstr(json, feld);
    if (!s) return 0;
    s += strlen(feld);
    s += strspn(s, " \t\r\n:");
    return !strncmp(s, anfang, strlen(anfang));
}

static uint32_t crc32(const char *d, size_t n) {
    uint32_t c = 0xFFFFFFFF;
    while (n--) {
        c ^= (unsigned char)*d++;
        for (int k = 0; k < 8; k++) c = c & 1 ? (c >> 1) ^ 0xEDB88320 : c >> 1;
    }
    return ~c;
}

// Aufbau wie in app/logik/sicherung.js. Liefert den Beginn der Sicherung im PDF oder NULL.
static const char *finde_sicherung(const char *d, size_t n, size_t *laenge, long long *zeit) {
    static const char kennung[] = "SCHACH-SICHERUNG 1 ";
    const char *k = memmem(d, n, kennung, sizeof kennung - 1);
    if (!k) return NULL;
    char kopf[80];
    size_t rest = n - (size_t)(k - d);
    const char *e = memchr(k, '\n', rest < sizeof kopf ? rest : sizeof kopf);
    if (!e) return NULL;
    size_t kopf_n = (size_t)(e - k) + 1;
    memcpy(kopf, k, kopf_n - 1);
    kopf[kopf_n - 1] = 0;
    unsigned long bytes;
    unsigned int summe;
    if (sscanf(kopf + sizeof kennung - 1, "%15lld %9lu %8x", zeit, &bytes, &summe) != 3) return NULL;
    if (bytes > rest - kopf_n || crc32(e + 1, bytes) != summe) return NULL;
    *laenge = kopf_n + bytes;
    return k;
}

static const char *dokumente_ordner(void) {
    const char *d = getenv("SCHACH_XOCHITL");
    return d && *d ? d : "/home/root/.local/share/remarkable/xochitl";
}

// Gelöscht oder im Papierkorb, auch wenn nur ein Ordner darüber dort liegt. d = Inhalt der eigenen .metadata
static int ist_weg(const char *d) {
    char *eigen = NULL;
    int weg = 1;        // zu tief geschachtelt oder im Kreis
    for (int tiefe = 0; tiefe < 32; tiefe++) {
        if (feld_beginnt(d, "\"parent\"", "\"trash\"") || feld_beginnt(d, "\"deleted\"", "true")) break;
        const char *s = strstr(d, "\"parent\"");
        s = s ? strchr(s + 8, '"') : NULL;
        size_t l = s ? strcspn(++s, "\"/\n") : 0;
        char p[1400];
        if (l == 0 || l > 200) {
            weg = 0;
            break;
        }
        snprintf(p, sizeof p, "%s/%.*s.metadata", dokumente_ordner(), (int)l, s);
        size_t n;
        char *oben = lies_datei(p, &n, DATEI_MAX);
        free(eigen);
        d = eigen = oben;
        if (!oben) {    // Ordner darüber (noch) nicht da
            weg = 0;
            break;
        }
    }
    free(eigen);
    return weg;
}

// Schickt die Kennung des Ordners „reMattable“ in den Dokumenten; nichts, wenn es ihn nicht gibt.
static void suche_ordner(void) {
    char kennung[256] = "";
    DIR *v = opendir(dokumente_ordner());
    for (struct dirent *e; v && (e = readdir(v));) {
        size_t l = strlen(e->d_name), n;
        if (l < 10 || l - 9 >= sizeof kennung || strcmp(e->d_name + l - 9, ".metadata")) continue;
        char p[1400];
        snprintf(p, sizeof p, "%s/%s", dokumente_ordner(), e->d_name);
        char *d = lies_datei(p, &n, DATEI_MAX);
        if (!d) continue;
        int passt = feld_beginnt(d, "\"visibleName\"", "\"reMattable\"") && feld_beginnt(d, "\"type\"", "\"CollectionType\"") && !ist_weg(d);
        free(d);
        e->d_name[l - 9] = 0;
        if (passt && (!*kennung || strcmp(e->d_name, kennung) < 0)) strcpy(kennung, e->d_name);    // bei mehreren immer derselbe
    }
    if (v) closedir(v);
    sende_inhalt("ordner", 6, *kennung ? kennung : NULL, strlen(kennung));
}

// Schickt die neueste Sicherung, mit einer Zeit in ms als Inhalt die neueste davor.
static void suche_sicherung(const char *vor, size_t vor_n) {
    long long grenze = 0;
    for (size_t i = 0; i < vor_n && i < 15 && vor[i] >= '0' && vor[i] <= '9'; i++) grenze = grenze * 10 + (vor[i] - '0');
    const char *dokumente = dokumente_ordner();
    char *beste = NULL;
    size_t beste_n = 0;
    long long beste_zeit = -1;
    DIR *v = opendir(dokumente);
    for (struct dirent *e; v && (e = readdir(v));) {
        size_t l = strlen(e->d_name), n;
        if (l < 10 || strcmp(e->d_name + l - 9, ".metadata")) continue;
        char p[1400];
        snprintf(p, sizeof p, "%s/%s", dokumente, e->d_name);
        char *d = lies_datei(p, &n, DATEI_MAX);
        if (!d) continue;
        int passt = feld_beginnt(d, "\"visibleName\"", "\"Schach-Sicherung") && !ist_weg(d);
        free(d);
        if (!passt) continue;
        snprintf(p, sizeof p, "%s/%.*s.pdf", dokumente, (int)(l - 9), e->d_name);
        d = lies_datei(p, &n, SICHERUNG_MAX);
        if (!d) continue;
        size_t s_n = 0;
        long long zeit = 0;
        const char *s = finde_sicherung(d, n, &s_n, &zeit);
        if (s && zeit > beste_zeit && (!grenze || zeit < grenze)) {
            beste = speicher(beste, s_n);
            memcpy(beste, s, s_n);
            beste_n = s_n;
            beste_zeit = zeit;
        }
        free(d);
    }
    if (v) closedir(v);
    sende_inhalt("sicherung", 9, beste, beste_n);
    free(beste);
}

// ---------- Verbindung und Hauptschleife ----------

static void ende(void) {
    beende_engine();
    exit(0);
}

// Für werkzeuge/geraet.sh. Sofort enden schadet nicht, gespeichert wird immer erst daneben und dann umbenannt.
static void hoere_auf(int signal_nr) {
    (void)signal_nr;
    _exit(0);
}

static void verarbeite(int32_t typ, const char *d, size_t n) {
    switch (typ) {
    case -1:
        ende();
        break;
    case -2:
        sende(100, "bereit");
        if (engine_pid < 0 && !starte_engine()) sende(104, "aus");
        break;
    case -3:
        if (n == 1 && d[0] == '0') beende_engine();
        break;
    case 1: zur_engine(d, n); break;
    case 2:
    case 5: speichern(typ, d, n); break;
    case 3: laden(d, n); break;
    case 4: anhaengen(d, n); break;
    case 6: suche_sicherung(d, n); break;
    case 7: suche_ordner(); break;
    }
}

// Liest ein Paket: abwechselnd Kopf und Inhalt.
static void lies_oberflaeche(void) {
    static char puffer[EIN_MAX];
    static int inhalt_folgt;
    static int32_t typ, laenge;
    struct iovec iov = { puffer, sizeof puffer };
    struct msghdr m = { 0 };
    m.msg_iov = &iov;
    m.msg_iovlen = 1;
    ssize_t r = recvmsg(sock, &m, 0);
    if (r < 0) {
        if (errno == EINTR) return;
        if (errno == ECONNRESET) {  // Gegenseite weg; was sie noch geschickt hat, bleibt lesbar
            sock_tot = 1;
            return;
        }
        if (!sock_tot && (errno == EAGAIN || errno == EWOULDBLOCK)) return;
        ende();
    }
    if (!inhalt_folgt) {
        if (r == 0) ende();                 // Verbindung zu
        if (r != 8) return;
        memcpy(&typ, puffer, 4);
        memcpy(&laenge, puffer + 4, 4);
        inhalt_folgt = 1;
        return;
    }
    // Das zweite Paket darf leer sein.
    inhalt_folgt = 0;
    if (r == 0 && laenge > 0) ende();
    if (m.msg_flags & MSG_TRUNC) return;
    verarbeite(typ, puffer, laenge <= 0 ? 0 : (size_t)r);
}

static int verbinde(const char *pfad) {
#ifdef TEST_FD
    if (strncmp(pfad, "fd:", 3)) return -1;
    int fd = atoi(pfad + 3);
    int gross = 256 * 1024;     // macOS erlaubt sonst nur 2 KB je Datagramm
    setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &gross, sizeof gross);
    setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &gross, sizeof gross);
    return fd;
#else
    struct sockaddr_un a = { 0 };
    a.sun_family = AF_UNIX;
    if (strlen(pfad) >= sizeof a.sun_path) return -1;
    strcpy(a.sun_path, pfad);
    for (int i = 0; i < 100; i++) {
        int fd = socket(AF_UNIX, SOCK_SEQPACKET, 0);
        if (fd < 0) return -1;
        if (!connect(fd, (struct sockaddr *)&a, sizeof a)) return fd;
        close(fd);
        schlafe_ms(20);
    }
    return -1;
#endif
}

int main(int argc, char **argv) {
    // 0 bis 2 müssen belegt sein, sonst geraten die Leitungen zur Engine dorthin.
    int null = open("/dev/null", O_RDWR);
    while (null >= 0 && null <= 2) null = dup(null);
    if (null > 2) close(null);

    // Durch ein Signal sterben hieße für AppLoad Absturz: Dann räumt es doppelt ab und reißt die Tablet-Oberfläche mit,
    // beim Ausschalten startet das Tablet dadurch neu. Darum endet hier alles erst mit der Verbindung (gilt auch für die Engine).
    signal(SIGTERM, SIG_IGN);
    signal(SIGUSR1, hoere_auf);
    signal(SIGPIPE, SIG_IGN);
    signal(SIGCHLD, SIG_DFL);   // könnte ignoriert geerbt sein, dann fände waitpid nichts
    const char *daten = getenv("SCHACH_DATEN");
    if (!daten || !*daten) daten = "/home/root/.local/share/schach";
    snprintf(ordner, sizeof ordner, "%s", daten);

    if (argc < 2 || (sock = verbinde(argv[1])) < 0) {
        fprintf(stderr, "entry: keine Verbindung\n");
        return 1;
    }
    stelle_fd_ein(sock);

    for (;;) {
        // Die Oberfläche wird immer gelesen: sonst warteten bei Stau beide Seiten aufeinander.
        struct pollfd p[3] = {
            { sock, (short)(POLLIN | (erstes && !sock_voll ? POLLOUT : 0)), 0 },
            { an_engine_n ? engine_ein : -1, POLLOUT, 0 },
            { stau < STAU_MAX ? engine_aus : -1, POLLIN, 0 },
        };
        if (poll(p, 3, sock_voll ? 5 : WARTEN_MS) < 0) {
            if (errno == EINTR) continue;
            ende();
        }
        // Erst die Engine: eine Nachricht der Oberfläche kann sie beenden oder neu starten.
        if (p[1].revents) schreibe_an_engine();
        if (p[2].revents && !lies_engine()) engine_gestorben();
        if (p[0].revents & POLLIN) lies_oberflaeche();
        else if (p[0].revents & (POLLHUP | POLLERR | POLLNVAL)) ende();
        schreibe_an_oberflaeche();
        while (sock_tot) lies_oberflaeche();    // endet dort
    }
}
