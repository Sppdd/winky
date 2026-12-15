/* intentd: guesses whether the driver is about to take the next turn (SPEC.md, Phase 2).
 *
 * Every 100 ms it asks winky for the car state (MsgSend, INTENT_GET), runs a 6-8-1 MLP trained on
 * simulated drives (tools/train_intent.py -> intent_weights.h) and sends back p_turn (INTENT_PUT),
 * tagged with the state's timestamp. Advisory and untrusted, like the ear: SCHED_FIFO 15, below
 * every winky thread except http, and winky ignores it when it is late or gone.
 *
 *   intentd      run
 *   intentd -t   check this C model against the Python one (vectors in intent_weights.h)
 */
#include <errno.h>
#include <math.h>
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include "intent.h"
#include "intent_weights.h"

#define PRIO_INTENT 15
#define PERIOD_NS   100000000L

static double angdiff(double a, double b) { return fmod(a - b + 540.0, 360.0) - 180.0; }
static double clip(double v, double lo, double hi) { return v < lo ? lo : v > hi ? hi : v; }

/* Same arithmetic as features() in tools/train_intent.py: keep them in step. */
static double p_turn(double spd, double acc, double yaw, double dist, double hdg, double hin, double hout) {
    double turn = angdiff(hout, hin), side = turn < 0 ? -1 : 1;
    if (fabs(turn) < 1) turn = side;
    /* before the turn zone, yaw and heading are the road's own bends, not the driver's choice */
    int near = dist <= 15;
    double x[INTENT_NF] = { spd, acc, near ? yaw * side : 0, clip(dist, -20, 250), clip(dist / fmax(spd, 1.0), -5, 30),
                            near ? clip(angdiff(hdg, hin) / turn, -2, 2) : 0 };
    double z = INTENT_B2;
    for (int i = 0; i < INTENT_NF; i++) x[i] = (x[i] - INTENT_MU[i]) / INTENT_SD[i];
    for (int h = 0; h < INTENT_NH; h++) {
        double a = INTENT_B1[h];
        for (int i = 0; i < INTENT_NF; i++) a += INTENT_W1[h][i] * x[i];
        z += INTENT_W2[h] * tanh(a);
    }
    return 1 / (1 + exp(-z));
}

static int self_test(void) {
    double worst = 0;
    for (unsigned k = 0; k < sizeof INTENT_TEST / sizeof INTENT_TEST[0]; k++) {
        const double *v = INTENT_TEST[k];
        double p = p_turn(v[0], v[1], v[2], v[3], v[4], v[5], v[6]);
        printf("p_turn %.6f  python %.6f\n", p, v[7]);
        worst = fmax(worst, fabs(p - v[7]));
    }
    printf("intentd -t: worst difference %.2e %s\n", worst, worst < 1e-6 ? "PASS" : "FAIL");
    return worst < 1e-6 ? 0 : 1;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "-t")) return self_test();
    struct sched_param sp = { .sched_priority = PRIO_INTENT };
    int e = pthread_setschedparam(pthread_self(), SCHED_FIFO, &sp);
    if (e) fprintf(stderr, "intentd: priority %d: %s\n", PRIO_INTENT, strerror(e));
    for (;;) {
        int coid = name_open(INTENT_NAME, 0);
        if (coid == -1) { sleep(1); continue; }  /* winky not up yet, or restarting */
        printf("intentd: connected to winky\n");
        fflush(stdout);
        int last_mi = -1;
        double ema = 0;
        struct timespec next;
        clock_gettime(CLOCK_MONOTONIC, &next);
        for (;;) {
            intent_req q = { .type = INTENT_GET };
            intent_car c;
            if (MsgSend(coid, &q, sizeof q, &c, sizeof c) == -1) break;
            if (c.valid) {
                double p = p_turn(c.spd, c.acc, c.yaw, c.dist, c.hdg, c.hin, c.hout);
                /* smoothed, so one noisy sample cannot silence Winky; restarts at each maneuver */
                ema = c.mi == last_mi ? INTENT_EMA * p + (1 - INTENT_EMA) * ema : p;
                last_mi = c.mi;
                q = (intent_req){ .type = INTENT_PUT, .mi = c.mi, .t_ms = c.t_ms, .p = ema };
                if (MsgSend(coid, &q, sizeof q, NULL, 0) == -1) break;
            }
            next.tv_nsec += PERIOD_NS;
            if (next.tv_nsec >= 1000000000L) { next.tv_sec++; next.tv_nsec -= 1000000000L; }
            clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, NULL);
        }
        fprintf(stderr, "intentd: lost winky (%s), reconnecting\n", strerror(errno));
        name_close(coid);
    }
}
