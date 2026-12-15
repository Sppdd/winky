/* lampd: the indicator lamp, a resource manager owning /dev/indicator.
 *
 * It does not blink by itself: the signal process (winky) owns the timing and drives the bulb.
 * Protocol, one write per change:
 *   "L1" / "R1"   that side active, bulb on        "L0" / "R0"   that side active, bulb off
 *   "L"  / "R"    same as "L1" / "R1"              "0"           indicator off
 * A read returns the state as one line: "L lit", "R dark" or "off".
 * Writes arrive as messages; the receiving thread runs at the writer's priority (priority
 * inheritance), so the blink thread's writes are handled at its priority, not lampd's 10.
 * One writer at a time: winky holds the device open for writing, so any other process (a bug,
 * a stray script, `echo R1 > /dev/indicator`) is refused with EBUSY and cannot fake a signal.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>
/* sys/iofunc.h must come before sys/dispatch.h: it makes RESMGR_OCB_T an iofunc_ocb_t. */
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/stat.h>

#define DEVICE_PATH "/dev/indicator"

static char side;  /* 0, 'L' or 'R' */
static int lit;
static char contents[16];
static iofunc_attr_t attr;

static int io_read(resmgr_context_t *ctp, io_read_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_read_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    if (ocb->offset == 0) {  /* a fresh read: take a snapshot of the bulb */
        if (side) snprintf(contents, sizeof contents, "%c %s\n", side, lit ? "lit" : "dark");
        else snprintf(contents, sizeof contents, "off\n");
        attr.nbytes = strlen(contents);
    }
    size_t left = ocb->offset < (off_t)attr.nbytes ? attr.nbytes - ocb->offset : 0;
    size_t nbytes = left < _IO_READ_GET_NBYTES(msg) ? left : _IO_READ_GET_NBYTES(msg);
    if (nbytes == 0) {
        _IO_SET_READ_NBYTES(ctp, 0);
        return _RESMGR_NPARTS(0);
    }
    SETIOV(ctp->iov, contents + ocb->offset, nbytes);
    _IO_SET_READ_NBYTES(ctp, nbytes);
    ocb->offset += nbytes;
    return _RESMGR_NPARTS(1);
}

static int io_open(resmgr_context_t *ctp, io_open_t *msg, RESMGR_HANDLE_T *handle, void *extra) {
    if ((msg->connect.ioflag & _IO_FLAG_WR) && attr.wcount > 0) return EBUSY;
    return iofunc_open_default(ctp, msg, handle, extra);
}

static int io_write(resmgr_context_t *ctp, io_write_t *msg, RESMGR_OCB_T *ocb) {
    int status = iofunc_write_verify(ctp, msg, ocb, NULL);
    if (status != EOK) return status;
    if ((msg->i.xtype & _IO_XTYPE_MASK) != _IO_XTYPE_NONE) return ENOSYS;
    size_t nbytes = _IO_WRITE_GET_NBYTES(msg);
    char buf[2] = { 0, '1' };
    if (nbytes == 0) return EINVAL;
    if (resmgr_msgget(ctp, buf, nbytes < 2 ? nbytes : 2, sizeof msg->i) == -1) return errno;
    if (nbytes == 1 || buf[1] == '\n') buf[1] = '1';
    if (buf[0] == '0') { side = 0; lit = 0; }
    else if ((buf[0] == 'L' || buf[0] == 'R') && (buf[1] == '0' || buf[1] == '1')) { side = buf[0]; lit = buf[1] == '1'; }
    else return EINVAL;
    _IO_SET_WRITE_NBYTES(ctp, nbytes);
    return _RESMGR_NPARTS(0);
}

int main(void) {
    static resmgr_connect_funcs_t connect_funcs;
    static resmgr_io_funcs_t io_funcs;
    dispatch_t *dpp = dispatch_create();
    if (!dpp) { perror("lampd: dispatch_create"); return 1; }
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs);
    connect_funcs.open = io_open;
    io_funcs.read = io_read;
    io_funcs.write = io_write;
    iofunc_attr_init(&attr, S_IFCHR | 0666, NULL, NULL);
    resmgr_attr_t rattr = { .nparts_max = 1, .msg_max_size = 2048 };
    if (resmgr_attach(dpp, &rattr, DEVICE_PATH, _FTYPE_ANY, 0, &connect_funcs, &io_funcs, &attr) == -1) {
        perror("lampd: resmgr_attach " DEVICE_PATH " (are you root?)");
        return 1;
    }
    printf("lampd: serving %s\n", DEVICE_PATH);
    fflush(stdout);
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    for (;;) {
        if ((ctp = dispatch_block(ctp)) == NULL) { perror("lampd: dispatch_block"); return 1; }
        dispatch_handler(ctp);
    }
}
