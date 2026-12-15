/* winky <-> intentd messages. winky name_attach()es "winky"; intentd name_open()s it and MsgSends.
 * intentd is the only client and winky only replies, so winky never waits on intentd. */
#include <stdint.h>
#include <sys/iomsg.h>

#define INTENT_NAME "winky"
#define INTENT_GET  (_IO_MAX + 0x100)  /* reply: intent_car */
#define INTENT_PUT  (_IO_MAX + 0x101)  /* p_turn for the car state sampled at t_ms; empty reply */

typedef struct { uint16_t type, zero; int mi; int64_t t_ms; double p; } intent_req;
typedef struct { int valid, mi; int64_t t_ms; double spd, acc, yaw, dist, hdg, hin, hout; } intent_car;
