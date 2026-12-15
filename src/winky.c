/* winky: the turn-signal assistant's QNX core. SPEC.md is the contract (HTTP API, /state names).
 *
 *   blink   (prio 40)  a periodic timer pulse toggles the bulb through /dev/indicator (lampd)
 *   logic   (prio 35)  the signal state machine. Replay ticks arrive as pulses; intents arrive from
 *                      the http thread by MsgSend on a _NTO_CHF_FIXED_PRIORITY channel, so a
 *                      driver's "yes" is handled at 35, not at the http thread's 12
 *   replay  (prio 30)  moves the car along route.txt, 50 Hz x speed_x
 *   hog     (prio 20)  load_on: one busy thread per CPU
 *   intent  (prio 15)  answers intentd (its own process) by MsgReply only: winky never waits on it
 *   http    (prio 12)  the API on port 8790
 *
 * The stalk (src=stalk) always wins: Winky only ever asks, and only touches a lamp it switched on.
 */
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include <sys/syspage.h>
#include "intent.h"

#define HTTP_PORT   8790
#define PRIO_BLINK  40
#define PRIO_LOGIC  35
#define PRIO_REPLAY 30
#define PRIO_HOG    20
#define PRIO_INTENT 15
#define PRIO_HTTP   12
#define HALF_NS     333500000L  /* 90 flashes a minute: 667 ms period, 50 % lit */
#define TICK_NS     20000000L   /* 50 Hz replay and control period */
#define PULSE_GO    _PULSE_CODE_MINAVAIL
#define MAXP        4000
#define MAXM        64
#define NEV         20
#define R_EARTH     6371000.0
#define V_CITY      11.1
#define V_TURN      5.0
#define A_COAST     0.8         /* replay turner's braking, m/s^2: starts ~75 m out, as intentd learned */
#define P_QUIET     0.3
#define P_ASK       0.6  /* after a withdrawal, ask again only when the AI is this sure */
#define INTENT_MAX_AGE 300
#define DEG         (M_PI / 180.0)

enum { IDLE, PROMPT, ON, CANCELLED, EXPIRED, REROUTING };
static const char *phase_name[] = { "idle", "prompt", "on", "cancelled", "expired", "rerouting" };
enum { BY_NONE, BY_STALK, BY_WINKY };
static const char *by_name[] = { "none", "stalk", "winky" };

typedef struct { double lat, lon, s; } point;
typedef struct { double s, hin, hout; char side, type[16], name[96]; } maneuver;
typedef struct { char cmd[8], src[8]; int age_ms; int64_t rx_ms; uint64_t rx_cc; } intent_msg;
typedef struct { int accepted; char reason[64]; } intent_reply;
typedef struct { double last, max; int n; } stat_t;

static point pt[MAXP];
static int np;
static maneuver man[MAXM];
static int nm;

/* Everything below is shared between threads and guarded by mx (priority-inheriting). */
static pthread_mutex_t mx = PTHREAD_MUTEX_INITIALIZER;
static double cps;
static int lamp_fd = -1, blink_chid, logic_chid, logic_coid;
static timer_t blink_timer;

static int playing, speed_x = 1;
static double car_s, car_lat, car_lon, car_hdg, car_spd = V_CITY, car_acc, car_yaw;
static int off_route, deviate_armed, deviating;
static uint64_t tick_cc;  /* when the replay last moved the car: a cancel condition became true then */

static int phase, mi, prompted_mi = -1, winky_on = 1;
static int64_t phase_until, reroute_until;
static char lamp;         /* 0, 'L' or 'R' */
static int lit, lamp_by;
static uint64_t last_rise_cc, last_toggle_cc;
static struct { int id; char side, text[40]; int64_t issued_ms; int window_ms; } pr;

static int64_t last_hb_ms = -100000;
static int ear_muted, ear_alive, load;

static double int_p;                     /* intentd's p_turn for maneuver int_mi, from the state at int_t */
static int int_mi = -1, int_conn, quiet_mi = -1, withdrawn_mi = -1;
static int64_t int_t = -100000, int_seen = -100000;

static stat_t m_confirm, m_cancel;
static double blink_min, blink_max;
static int blink_n, late_rejected, driver_signalled;
static double false_signal_ms;
static struct { int64_t t; char kind[20], text[100], cmd[8], src[8]; } ev[NEV];
static int nev;

static int64_t now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000LL + ts.tv_nsec / 1000000;
}

static double cc_ms(uint64_t from, uint64_t to) { return (double)(to - from) / cps * 1e3; }

static void add_stat(stat_t *s, double v) {
    s->last = v;
    if (v > s->max) s->max = v;
    s->n++;
}

static void vevent(const char *cmd, const char *src, const char *kind, const char *fmt, va_list ap) {
    int i = nev++ % NEV;
    ev[i].t = now_ms();
    snprintf(ev[i].kind, sizeof ev[i].kind, "%s", kind);
    snprintf(ev[i].cmd, sizeof ev[i].cmd, "%s", cmd);
    snprintf(ev[i].src, sizeof ev[i].src, "%s", src);
    vsnprintf(ev[i].text, sizeof ev[i].text, fmt, ap);
}

static void event(const char *kind, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vevent("", "", kind, fmt, ap);
    va_end(ap);
}

/* An event caused by a driver command: the dashboard shows which command and from where. */
static void event_by(const intent_msg *in, const char *kind, const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vevent(in->cmd, in->src, kind, fmt, ap);
    va_end(ap);
}

static double angdiff(double a, double b) { return fmod(a - b + 540.0, 360.0) - 180.0; }

/* ---- lamp ---- */

static void lamp_write(void) {
    char b[2] = { lamp ? lamp : '0', lit ? '1' : '0' };
    if (lamp_fd != -1 && write(lamp_fd, b, lamp ? 2 : 1) == -1) perror("winky: /dev/indicator");
}

/* Switches the indicator; returns the cycle count right after lampd took the write. */
static uint64_t lamp_set_locked(char side, int by) {
    struct itimerspec its = { 0 };
    lamp = side;
    lit = side != 0;
    lamp_by = side ? by : BY_NONE;
    lamp_write();
    uint64_t done = ClockCycles();
    if (side) {
        its.it_value.tv_nsec = its.it_interval.tv_nsec = HALF_NS;
        last_rise_cc = last_toggle_cc = done;
    }
    timer_settime(blink_timer, 0, &its, NULL);
    return done;
}

static void *blink(void *unused) {
    for (;;) {
        struct _pulse p;
        if (MsgReceivePulse(blink_chid, &p, sizeof p, NULL) == -1) continue;
        uint64_t now = ClockCycles();
        pthread_mutex_lock(&mx);
        /* A pulse queued before lamp_set_locked() re-armed the timer is not a half period. */
        if (lamp && cc_ms(last_toggle_cc, now) > HALF_NS * 0.8e-6) {
            lit = !lit;
            lamp_write();
            last_toggle_cc = now;
            if (lit) {
                double per = cc_ms(last_rise_cc, now);
                if (!blink_n || per < blink_min) blink_min = per;
                if (per > blink_max) blink_max = per;
                blink_n++;
                last_rise_cc = now;
            }
        }
        pthread_mutex_unlock(&mx);
    }
    return NULL;
}

/* ---- replay ---- */

static double bearing(const point *a, const point *b) {
    double h = atan2((b->lon - a->lon) * cos(a->lat * DEG), b->lat - a->lat) / DEG;
    return h < 0 ? h + 360 : h;
}

static void place_on_route(double s) {
    int i = 0;
    while (i < np - 2 && pt[i + 1].s <= s) i++;
    double seg = pt[i + 1].s - pt[i].s, f = seg > 0 ? (s - pt[i].s) / seg : 0;
    if (f > 1) f = 1;
    car_lat = pt[i].lat + f * (pt[i + 1].lat - pt[i].lat);
    car_lon = pt[i].lon + f * (pt[i + 1].lon - pt[i].lon);
    car_hdg = bearing(&pt[i], &pt[i + 1]);
}

static void move_locked(void) {
    if (!playing) { car_acc = car_yaw = 0; return; }
    double dt = TICK_NS * 1e-9 * speed_x, want = V_CITY, hdg0 = car_hdg, spd0 = car_spd;
    /* a driver going straight on (deviate) keeps cruising speed through the maneuver; a turner
     * brakes gently from far enough out that intentd can tell the two apart */
    for (int i = 0; i < nm; i++) {
        double d = man[i].s - car_s;
        if (deviate_armed && i == mi) continue;
        if (d > 15) want = fmin(want, sqrt(V_TURN * V_TURN + 2 * A_COAST * (d - 15)));
        else if (d > -30) want = V_TURN;
    }
    car_spd = want < spd0 ? fmax(want, spd0 - 3 * dt) : fmin(want, spd0 + 2 * dt);
    car_s += car_spd * dt;
    car_acc = (car_spd - spd0) / dt;
    if (deviate_armed && !deviating && mi < nm && car_s >= man[mi].s) deviating = 1;
    if (deviating) {  /* the driver missed the turn: straight on from the maneuver point */
        double d = car_s - man[mi].s, h = man[mi].hin * DEG;
        place_on_route(man[mi].s);
        car_lat += d * cos(h) / R_EARTH / DEG;
        car_lon += d * sin(h) / (R_EARTH * cos(car_lat * DEG)) / DEG;
        car_hdg = man[mi].hin;
        off_route = 1;
    } else {
        if (car_s >= pt[np - 1].s) { car_s = pt[np - 1].s; playing = 0; }
        place_on_route(car_s);
    }
    /* smoothed: the polyline's heading steps at each vertex */
    car_yaw = 0.8 * car_yaw + 0.2 * angdiff(car_hdg, hdg0) / dt;
}

static void *replay(void *unused) {
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent sev;
    timer_t t;
    SIGEV_PULSE_INIT(&sev, coid, PRIO_REPLAY, PULSE_GO, 0);
    if (chid == -1 || coid == -1 || timer_create(CLOCK_MONOTONIC, &sev, &t) == -1) {
        perror("winky: replay timer");
        exit(1);
    }
    struct itimerspec its = { { 0, TICK_NS }, { 0, TICK_NS } };
    timer_settime(t, 0, &its, NULL);
    for (;;) {
        struct _pulse p;
        if (MsgReceivePulse(chid, &p, sizeof p, NULL) == -1) continue;
        pthread_mutex_lock(&mx);
        move_locked();
        tick_cc = ClockCycles();
        pthread_mutex_unlock(&mx);
        MsgSendPulse(logic_coid, PRIO_LOGIC, PULSE_GO, 0);
    }
    return NULL;
}

/* ---- signal logic ---- */

static void lamp_off_locked(const char *kind, uint64_t since_cc, const char *why, const intent_msg *in) {
    double ms = cc_ms(since_cc, lamp_set_locked(0, BY_NONE));
    add_stat(&m_cancel, ms);
    if (!strcmp(kind, "cancel_deviation")) false_signal_ms += ms;  /* the lamp still said "turning" */
    if (in) event_by(in, kind, "%s (%.2f ms)", why, ms);
    else event(kind, "%s (%.2f ms)", why, ms);
    event("lamp_off", "Indicator off");
}

static void settle(int ph) {
    phase = ph;
    phase_until = now_ms() + 2000;
}

static void seek_locked(double s) {
    if (lamp) { lamp_set_locked(0, BY_NONE); event("lamp_off", "Indicator off"); }
    car_s = s < 0 ? 0 : s > pt[np - 1].s ? pt[np - 1].s : s;
    car_spd = V_CITY;  /* a jump lands cruising, not mid-brake: intentd would read that as a driver */
    car_acc = car_yaw = 0;
    deviating = deviate_armed = off_route = 0;
    phase = IDLE;
    prompted_mi = quiet_mi = withdrawn_mi = -1;
    for (mi = 0; mi < nm && man[mi].s <= car_s; mi++) {}
    place_on_route(car_s);
}

static void tick_locked(void) {
    int64_t now = now_ms();
    int alive = !ear_muted && now - last_hb_ms < 1000;
    if (alive != ear_alive) {
        ear_alive = alive;
        if (alive) event("ear_back", "Voice is back");
        else event("ear_lost", "No ear heartbeat: quiet mode");
    }
    if ((phase == CANCELLED || phase == EXPIRED) && now >= phase_until) phase = IDLE;
    if (phase == REROUTING) {
        if (now < reroute_until) return;
        car_s = man[mi].s + 15;  /* rejoin the route just past the missed maneuver */
        deviating = deviate_armed = off_route = 0;
        place_on_route(car_s);
        mi++;
        phase = IDLE;
        event("reroute", "Back on the route");
        return;
    }
    if (mi >= nm) return;
    maneuver *m = &man[mi];
    double dist = m->s - car_s;
    /* 8 s of the driver's time, so a faster replay still leaves time to answer */
    double reach = fmax(150, 8 * car_spd * speed_x);
    /* advisory only: a stale or missing prediction leaves route-only prompting */
    double p = int_conn && int_mi == mi && now - int_t <= INTENT_MAX_AGE ? int_p : -1;
    int straight = p >= 0 && p < P_QUIET;
    if (straight && winky_on && dist > 15 && (phase == PROMPT || (prompted_mi != mi && dist <= reach && lamp_by != BY_STALK))) {
        int withdraw = phase == PROMPT;
        if (withdraw) { phase = IDLE; prompted_mi = -1; withdrawn_mi = mi; }  /* unanswered: withdraw it */
        if (withdraw || quiet_mi != mi)
            event("intent_quiet", "Driver looks to be going straight (p_turn %.2f): %s", p, withdraw ? "prompt withdrawn" : "Winky stays quiet");
        quiet_mi = mi;
    }
    else if (playing && winky_on && prompted_mi != mi && dist > 15 && dist <= reach &&
        (withdrawn_mi != mi || p >= P_ASK) &&  /* no flip-flopping prompts around 0.3 */
        (lamp_by == BY_STALK || (phase == IDLE && !lamp))) {
        prompted_mi = mi;
        if (lamp_by == BY_STALK) {
            driver_signalled++;
            event("driver_signalled", "Driver already signalled %s: Winky stays quiet", lamp == 'L' ? "left" : "right");
        } else {
            pr.id++;
            pr.side = m->side;
            snprintf(pr.text, sizeof pr.text, "%s", !strcmp(m->type, "uturn") ? "U-turn ahead. Signal left?"
                     : m->side == 'L' ? "Left turn ahead. Signal?" : "Right turn ahead. Signal?");
            pr.issued_ms = now;
            pr.window_ms = (int)((dist - 15) / (V_CITY * speed_x) * 1000);
            phase = PROMPT;
            event("prompt", "%s", pr.text);
        }
    }
    if (phase == PROMPT && dist < 15) { settle(EXPIRED); event("expired", "No answer before the turn"); }
    if (dist > 0) return;
    double turned = fabs(angdiff(car_hdg, m->hin)), need = fabs(angdiff(m->hout, m->hin));
    if (deviating) {
        if (-dist < 10 || turned >= 20) return;
        if (lamp_by == BY_WINKY) lamp_off_locked("cancel_deviation", tick_cc, "Went straight: signal off", NULL);
        phase = REROUTING;
        reroute_until = now + 3000;
        return;
    }
    if (turned > need / 2 || -dist > 30) {
        int was = lamp != 0;
        /* A stalk lamp self-cancels on the turn too, as the stalk does when the wheel comes back. */
        if (was) lamp_off_locked("cancel_turn_done", tick_cc, lamp_by == BY_STALK ? "Turn done: stalk self-cancel" : "Turn done", NULL);
        mi++;
        if (was) settle(CANCELLED);
        else if (phase == ON) phase = IDLE;
    }
}

static void say(intent_reply *r, int ok, const char *why) {
    r->accepted = ok;
    snprintf(r->reason, sizeof r->reason, "%s", why);
}

static void late(const intent_msg *in, intent_reply *r, const char *why) {
    late_rejected++;
    event_by(in, "late_rejected", "Yes ignored: %s", why);
    say(r, 0, why);
}

static void switch_on_locked(char side, const intent_msg *in) {
    double ms = cc_ms(in->rx_cc, lamp_set_locked(side, BY_WINKY));
    add_stat(&m_confirm, ms);
    event("lamp_on", "%s indicator on (%.2f ms)", side == 'L' ? "Left" : "Right", ms);
    phase = ON;
    prompted_mi = mi;
}

static void stalk_locked(const intent_msg *in, intent_reply *r) {
    const char *c = in->cmd;
    char side = !strcmp(c, "left") ? 'L' : !strcmp(c, "right") ? 'R' : 0;
    if (!side && strcmp(c, "off") && strcmp(c, "cancel") && strcmp(c, "no")) { say(r, 0, "unknown stalk command"); return; }
    double ms = cc_ms(in->rx_cc, lamp_set_locked(side, BY_STALK));
    event_by(in, side == 'L' ? "stalk_left" : side ? "stalk_right" : "stalk_off", "Stalk %s (%.2f ms)", side ? c : "off", ms);
    if (phase == PROMPT) prompted_mi = mi;  /* the driver answered with the stalk */
    phase = side ? ON : IDLE;
    say(r, 1, "stalk");
}

static void intent_locked(const intent_msg *in, intent_reply *r) {
    const char *c = in->cmd;
    if (!strcmp(in->src, "stalk")) { stalk_locked(in, r); return; }
    if (!winky_on) { say(r, 0, "winky is off"); return; }
    if (!strcmp(in->src, "voice") && ear_muted) { say(r, 0, "ear muted"); return; }
    if (lamp_by == BY_STALK) { say(r, 0, "the stalk has the indicator"); return; }
    double dist = mi < nm ? man[mi].s - car_s : -1;
    if (!strcmp(c, "yes")) {
        if (lamp) say(r, lamp == pr.side, "already on");
        /* The AI withdrew a question the driver already heard: the driver's yes still counts. */
        else if (phase != PROMPT && withdrawn_mi != mi) late(in, r, "no open prompt");
        else if (in->age_ms > 1500) late(in, r, "spoken too long ago");
        else if (in->rx_ms - in->age_ms < pr.issued_ms) late(in, r, "spoken before the prompt");
        else if (dist < 15) late(in, r, "too close to the turn");
        else {
            if (phase != PROMPT) event_by(in, "confirm", "Driver: yes (%s) overrules the AI's guess", in->src);
            else event_by(in, "confirm", "Driver: yes (%s, %d ms ago)", in->src, in->age_ms);
            switch_on_locked(pr.side, in);
            say(r, 1, "confirmed");
        }
    } else if (!strcmp(c, "left") || !strcmp(c, "right")) {
        char side = c[0] == 'l' ? 'L' : 'R';
        if (phase == PROMPT && side != pr.side)
            event_by(in, "confirm", "Driver: %s (the route says %s)", c, pr.side == 'L' ? "left" : "right");
        else event_by(in, "confirm", "Driver: %s", c);
        switch_on_locked(side, in);
        say(r, 1, "manual");
    } else if (!strcmp(c, "no") || !strcmp(c, "cancel") || !strcmp(c, "off")) {
        if (lamp) { lamp_off_locked("cancel_driver", in->rx_cc, "Driver: cancel", in); settle(CANCELLED); }
        else if (phase == PROMPT) { event_by(in, "cancel_driver", "Driver: no signal"); settle(CANCELLED); }
        say(r, 1, "off");
    } else say(r, 0, "unknown command");
}

static void *logic(void *unused) {
    for (;;) {
        union { struct _pulse p; intent_msg in; } msg;
        int rcvid = MsgReceive(logic_chid, &msg, sizeof msg, NULL);
        if (rcvid == -1) continue;
        pthread_mutex_lock(&mx);
        if (rcvid == 0) {
            if (msg.p.code == PULSE_GO) tick_locked();
            pthread_mutex_unlock(&mx);
            continue;
        }
        intent_reply r = { 0 };
        intent_locked(&msg.in, &r);
        pthread_mutex_unlock(&mx);
        MsgReply(rcvid, EOK, &r, sizeof r);
    }
    return NULL;
}

/* ---- load ---- */

static void *hog(void *unused) {
    for (;;) {
        if (!__atomic_load_n(&load, __ATOMIC_RELAXED)) { usleep(100000); continue; }
        uint64_t end = ClockCycles() + (uint64_t)(cps * 0.018);
        while (ClockCycles() < end) {}
        /* shortcut: 2 ms off in every 20 so http (prio 12) can still take load_off; a real AI load
         * would be a separate process below the signal logic */
        usleep(2000);
    }
    return NULL;
}

/* ---- intentd ---- */

static void *intent_srv(void *unused) {
    name_attach_t *att = name_attach(NULL, INTENT_NAME, 0);
    if (!att) { perror("winky: name_attach (running without intentd)"); return NULL; }
    for (;;) {
        union { uint16_t type; struct _pulse p; intent_req q; } m;
        int rcvid = MsgReceive(att->chid, &m, sizeof m, NULL);
        if (rcvid == -1) continue;
        if (rcvid == 0) {
            if (m.p.code == _PULSE_CODE_DISCONNECT) {  /* intentd exited or died */
                ConnectDetach(m.p.scoid);
                pthread_mutex_lock(&mx);
                int_conn = 0;
                pthread_mutex_unlock(&mx);
            }
            continue;
        }
        if (m.type == _IO_CONNECT) { MsgReply(rcvid, EOK, NULL, 0); continue; }  /* name_open() */
        if (m.type != INTENT_GET && m.type != INTENT_PUT) { MsgError(rcvid, ENOSYS); continue; }
        intent_car c = { 0 };
        pthread_mutex_lock(&mx);
        int_conn = 1;
        int_seen = now_ms();
        if (m.type == INTENT_PUT) {
            int_p = m.q.p < 0 ? 0 : m.q.p > 1 ? 1 : m.q.p;  /* untrusted, like the ear */
            int_mi = m.q.mi;
            int_t = m.q.t_ms;
        } else if (mi < nm) {
            c = (intent_car){ .valid = phase != REROUTING && playing, .mi = mi, .t_ms = int_seen, .spd = car_spd,
                              .acc = car_acc, .yaw = car_yaw, .dist = man[mi].s - car_s, .hdg = car_hdg,
                              .hin = man[mi].hin, .hout = man[mi].hout };
        }
        pthread_mutex_unlock(&mx);
        MsgReply(rcvid, EOK, &c, m.type == INTENT_GET ? sizeof c : 0);
    }
    return NULL;
}

/* ---- http ---- */

static void send_all(int fd, const char *buf, size_t len) {
    while (len) {
        ssize_t n = send(fd, buf, len, 0);
        if (n <= 0) return;
        buf += n;
        len -= (size_t)n;
    }
}

static void respond(int fd, const char *type, const char *body, size_t len) {
    char head[256];
    int n = snprintf(head, sizeof head, "HTTP/1.1 200 OK\r\nContent-Type: %s\r\nContent-Length: %zu\r\n"
                     "Access-Control-Allow-Origin: *\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n", type, len);
    send_all(fd, head, (size_t)n);
    send_all(fd, body, len);
}

static void send_file(int fd, const char *path, const char *type) {
    char *buf = malloc(512 * 1024);
    FILE *f = buf ? fopen(path, "rb") : NULL;
    if (!f) {
        free(buf);
        const char *ph = !strcmp(path, "dashboard.html") ? "<!doctype html><p>Winky is running; dashboard.html is missing.</p>\n" : "null\n";
        respond(fd, type, ph, strlen(ph));
        return;
    }
    size_t n = fread(buf, 1, 512 * 1024, f);
    fclose(f);
    respond(fd, type, buf, n);
    free(buf);
}

static char *jstr(char *o, const char *s) {  /* s as a JSON string; o needs 2*strlen+3 bytes */
    *o++ = '"';
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') { *o++ = '\\'; *o++ = (char)c; }
        else if (c >= 32) *o++ = (char)c;
    }
    *o++ = '"';
    *o = 0;
    return o;
}

#define AP(...) (p += snprintf(p, (size_t)(end - p), __VA_ARGS__), p = p > end ? end : p)

static void send_state(int fd) {
    char js[16384];
    char *p = js, *end = js + sizeof js - 1, tmp[256];
    pthread_mutex_lock(&mx);
    int64_t now = now_ms();
    AP("{\"t_ms\":%lld,\"playing\":%s,\"speed_x\":%d,", (long long)now, playing ? "true" : "false", speed_x);
    AP("\"car\":{\"lat\":%.6f,\"lon\":%.6f,\"hdg\":%.1f,\"spd\":%.1f,\"s\":%.1f,\"off_route\":%s,"
       "\"acc\":%.2f,\"yaw_rate\":%.1f},",
       car_lat, car_lon, car_hdg, playing ? car_spd : 0.0, car_s, off_route ? "true" : "false",
       playing ? car_acc : 0.0, car_yaw);  /* paused: the car stands still (car_spd keeps the cruise for play) */
    if (mi < nm) {
        jstr(tmp, man[mi].name);
        AP("\"next\":{\"i\":%d,\"s\":%.1f,\"side\":\"%c\",\"type\":\"%s\",\"name\":%s,\"dist\":%.1f},",
           mi, man[mi].s, man[mi].side, man[mi].type, tmp, man[mi].s - car_s);
    } else AP("\"next\":null,");
    AP("\"phase\":\"%s\",\"lamp\":\"%s\",\"lit\":%s,\"lamp_by\":\"%s\",\"winky_on\":%s,", phase_name[phase],
       lamp == 'L' ? "L" : lamp == 'R' ? "R" : "off", lit ? "true" : "false", by_name[lamp_by], winky_on ? "true" : "false");
    if (pr.id)
        AP("\"prompt\":{\"id\":%d,\"text\":\"%s\",\"side\":\"%c\",\"issued_ms\":%lld,\"window_ms\":%d},",
           pr.id, pr.text, pr.side, (long long)pr.issued_ms, pr.window_ms);
    else AP("\"prompt\":null,");
    AP("\"ear\":{\"alive\":%s,\"hb_age_ms\":%lld,\"muted\":%s},\"mode\":\"%s\",\"load\":%s,",
       ear_alive ? "true" : "false", (long long)(now - last_hb_ms), ear_muted ? "true" : "false",
       ear_alive ? "voice" : "quiet", load ? "true" : "false");
    int ialive = int_conn && now - int_seen < 1000;
    if (ialive && int_mi == mi) AP("\"intent\":{\"p_turn\":%.3f,", int_p);
    else AP("\"intent\":{\"p_turn\":null,");
    AP("\"age_ms\":%lld,\"alive\":%s},", (long long)(now - int_t), ialive ? "true" : "false");
    AP("\"metrics\":{\"confirm_to_lamp_ms\":{\"last\":%.3f,\"max\":%.3f,\"n\":%d},"
       "\"cancel_ms\":{\"last\":%.3f,\"max\":%.3f,\"n\":%d},\"blink_period_ms\":{\"min\":%.2f,\"max\":%.2f,\"n\":%d},"
       "\"late_rejected\":%d,\"wrong_side_rejected\":0,\"false_signal_ms\":%.3f,\"driver_signalled\":%d},",
       m_confirm.last, m_confirm.max, m_confirm.n, m_cancel.last, m_cancel.max, m_cancel.n,
       blink_min, blink_max, blink_n, late_rejected, false_signal_ms, driver_signalled);
    AP("\"events\":[");
    for (int k = nev > NEV ? nev - NEV : 0; k < nev; k++) {
        int i = k % NEV;
        jstr(tmp, ev[i].text);
        AP("%s{\"t_ms\":%lld,\"kind\":\"%s\",\"text\":%s", k == (nev > NEV ? nev - NEV : 0) ? "" : ",",
           (long long)ev[i].t, ev[i].kind, tmp);
        if (ev[i].cmd[0]) {
            char c[20], sr[20];
            jstr(c, ev[i].cmd);
            jstr(sr, ev[i].src);
            AP(",\"cmd\":%s,\"src\":%s", c, sr);
        }
        AP("}");
    }
    AP("]}");
    pthread_mutex_unlock(&mx);
    respond(fd, "application/json", js, (size_t)(p - js));
}

/* The value of key in a query string ("a=1&b=2"), copied into out; "" if absent. */
static const char *qval(const char *q, const char *key, char *out, size_t size) {
    size_t k = strlen(key);
    out[0] = 0;
    for (const char *s = q; s && *s; s = strchr(s, '&'), s = s ? s + 1 : NULL) {
        if (!strncmp(s, key, k) && s[k] == '=') {
            size_t n = strcspn(s + k + 1, "&");
            if (n >= size) n = size - 1;
            memcpy(out, s + k + 1, n);
            out[n] = 0;
            break;
        }
    }
    return out;
}

static void command(const char *q) {
    char a[16], v[16];
    qval(q, "a", a, sizeof a);
    pthread_mutex_lock(&mx);
    if (!strcmp(a, "play")) playing = 1;
    else if (!strcmp(a, "pause")) playing = 0;
    else if (!strcmp(a, "reset")) { seek_locked(0); playing = 0; }
    else if (!strcmp(a, "speed")) {
        int x = atoi(qval(q, "x", v, sizeof v));
        speed_x = x < 1 ? 1 : x > 8 ? 8 : x;
    }
    else if (!strcmp(a, "seek")) seek_locked(atof(qval(q, "s", v, sizeof v)) - 200);
    else if (!strcmp(a, "deviate")) { deviate_armed = 1; event("deviate", "At the next turn the driver goes straight"); }
    else if (!strcmp(a, "load_on") || !strcmp(a, "load_off")) {
        __atomic_store_n(&load, a[6] == 'n', __ATOMIC_RELAXED);
        event(a, load ? "CPU hog on at priority %d" : "CPU hog off", PRIO_HOG);
    }
    else if (!strcmp(a, "clear")) {  /* fresh metrics, e.g. so "under load" covers only the loaded run */
        memset(&m_confirm, 0, sizeof m_confirm);
        memset(&m_cancel, 0, sizeof m_cancel);
        blink_n = late_rejected = driver_signalled = 0;
        blink_max = 0;
        false_signal_ms = 0;
    }
    else if (!strcmp(a, "ear_mute")) ear_muted = 1;
    else if (!strcmp(a, "ear_unmute")) ear_muted = 0;
    else if (!strcmp(a, "winky_off") && winky_on) {
        winky_on = 0;
        if (lamp_by == BY_WINKY) { lamp_set_locked(0, BY_NONE); event("lamp_off", "Indicator off"); }
        if (phase != REROUTING && lamp_by != BY_STALK) phase = IDLE;
        event("winky_off", "Assistant off: the stalk works as always");
    }
    else if (!strcmp(a, "winky_on") && !winky_on) { winky_on = 1; event("winky_on", "Assistant on"); }
    pthread_mutex_unlock(&mx);
}

static void intent(int fd, const char *q, int64_t rx_ms, uint64_t rx_cc) {
    intent_msg in = { .rx_ms = rx_ms, .rx_cc = rx_cc };
    intent_reply r = { 0 };
    char age[16], js[160];
    qval(q, "cmd", in.cmd, sizeof in.cmd);
    qval(q, "src", in.src, sizeof in.src);
    in.age_ms = atoi(qval(q, "age_ms", age, sizeof age));
    if (MsgSend(logic_coid, &in, sizeof in, &r, sizeof r) == -1) say(&r, 0, "logic unavailable");
    pthread_mutex_lock(&mx);
    int n = snprintf(js, sizeof js, "{\"accepted\":%s,\"reason\":\"%s\",\"phase\":\"%s\"}",
                     r.accepted ? "true" : "false", r.reason, phase_name[phase]);
    pthread_mutex_unlock(&mx);
    respond(fd, "application/json", js, (size_t)n);
}

static void *conn(void *arg) {
    int fd = (int)(intptr_t)arg;
    struct timeval tv = { 1, 0 };
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    char req[1024], path[256];
    ssize_t n = recv(fd, req, sizeof req - 1, 0);
    uint64_t rx_cc = ClockCycles();
    int64_t rx_ms = now_ms();
    if (n > 0) {
        req[n] = 0;
        if (sscanf(req, "GET %255s", path) != 1) respond(fd, "application/json", "{}", 2);
        else if (!strcmp(path, "/") || !strncmp(path, "/?", 2)) send_file(fd, "dashboard.html", "text/html; charset=utf-8");
        else if (!strcmp(path, "/route")) send_file(fd, "route.json", "application/json");
        else if (!strcmp(path, "/state")) send_state(fd);
        else if (!strncmp(path, "/intent?", 8)) intent(fd, path + 8, rx_ms, rx_cc);
        else if (!strncmp(path, "/hb", 3)) {
            pthread_mutex_lock(&mx);
            if (!ear_muted) last_hb_ms = rx_ms;  /* muted: as if the ear had died */
            pthread_mutex_unlock(&mx);
            respond(fd, "application/json", "{\"ok\":true}", 11);
        }
        else if (!strncmp(path, "/cmd?", 5)) { command(path + 5); send_state(fd); }
        else respond(fd, "application/json", "{\"error\":\"not found\"}", 21);
    }
    close(fd);
    return NULL;
}

static void *http(void *unused) {
    int ls = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    setsockopt(ls, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    struct sockaddr_in addr = { .sin_family = AF_INET, .sin_port = htons(HTTP_PORT),
                                .sin_addr.s_addr = htonl(INADDR_ANY) };
    if (ls == -1 || bind(ls, (struct sockaddr *)&addr, sizeof addr) == -1 || listen(ls, 16) == -1) {
        perror("winky: port 8790 (another program, such as balance-bot's plant, may hold it)");
        exit(1);
    }
    pthread_attr_t attr;
    pthread_attr_init(&attr);
    pthread_attr_setdetachstate(&attr, PTHREAD_CREATE_DETACHED);
    for (;;) {
        int fd = accept(ls, NULL, NULL);
        pthread_t t;
        if (fd == -1) continue;
        /* one thread per connection (inheriting prio 12): an idle client cannot stall the ear's heartbeats */
        if (pthread_create(&t, &attr, conn, (void *)(intptr_t)fd)) close(fd);
    }
    return NULL;
}

/* ---- start ---- */

static int load_route(const char *path) {
    FILE *f = fopen(path, "r");
    char line[512];
    if (!f) return -1;
    while (fgets(line, sizeof line, f)) {
        maneuver *m = &man[nm];
        if (line[0] == 'P' && np < MAXP && sscanf(line, "P %lf %lf %lf", &pt[np].lat, &pt[np].lon, &pt[np].s) == 3) np++;
        else if (line[0] == 'M' && nm < MAXM &&
                 sscanf(line, "M %lf %c %15s %lf %lf %95s", &m->s, &m->side, m->type, &m->hin, &m->hout, m->name) == 6) nm++;
    }
    fclose(f);
    return np >= 2 ? 0 : -1;
}

static void start(void *(*fn)(void *), int prio, const char *name) {
    pthread_attr_t attr;
    struct sched_param param = { .sched_priority = prio };
    pthread_attr_init(&attr);
    pthread_attr_setinheritsched(&attr, PTHREAD_EXPLICIT_SCHED);
    pthread_attr_setschedpolicy(&attr, SCHED_FIFO);
    pthread_attr_setschedparam(&attr, &param);
    pthread_t t;
    int e = pthread_create(&t, &attr, fn, NULL);
    if (e) { fprintf(stderr, "winky: pthread_create: %s\n", strerror(e)); exit(1); }
    pthread_setname_np(t, name);
}

int main(void) {
    cps = (double)SYSPAGE_ENTRY(qtime)->cycles_per_sec;
    signal(SIGPIPE, SIG_IGN);
    if (load_route("route.txt")) { fprintf(stderr, "winky: cannot read route.txt\n"); return 1; }
    lamp_fd = open("/dev/indicator", O_WRONLY);
    if (lamp_fd == -1) perror("winky: /dev/indicator (start lampd first); running without the lamp");
    seek_locked(0);

    blink_chid = ChannelCreate(_NTO_CHF_PRIVATE);
    int bcoid = ConnectAttach(0, 0, blink_chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent sev;
    SIGEV_PULSE_INIT(&sev, bcoid, PRIO_BLINK, PULSE_GO, 0);
    /* Fixed priority: a "yes" from the http thread (12) is handled at the logic's own 35. */
    logic_chid = ChannelCreate(_NTO_CHF_PRIVATE | _NTO_CHF_FIXED_PRIORITY);
    logic_coid = ConnectAttach(0, 0, logic_chid, _NTO_SIDE_CHANNEL, 0);
    if (blink_chid == -1 || bcoid == -1 || logic_chid == -1 || logic_coid == -1 ||
        timer_create(CLOCK_MONOTONIC, &sev, &blink_timer) == -1) {
        perror("winky: channels and timers");
        return 1;
    }

    start(blink, PRIO_BLINK, "blink");
    start(logic, PRIO_LOGIC, "logic");
    start(replay, PRIO_REPLAY, "replay");
    for (int i = 0; i < (int)_syspage_ptr->num_cpu && i < 64; i++) start(hog, PRIO_HOG, "hog");
    start(intent_srv, PRIO_INTENT, "intent");
    start(http, PRIO_HTTP, "http");
    printf("winky: %d route points, %d maneuvers, %.0f m; http on port %d\n", np, nm, pt[np - 1].s, HTTP_PORT);
    fflush(stdout);
    for (;;) pause();
}
