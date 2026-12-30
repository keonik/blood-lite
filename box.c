/* Finds what a sandboxed command left running, which no process group can promise: a process
 * that called setsid(2) has left its group but not its sandbox. The profile of one command
 * allows looking up one made-up Mach service name and denies its twin, so only processes under
 * it answer that way: an unsandboxed one may do both, any other sandbox neither. */
#include <stddef.h>
#ifdef __APPLE__
#include <libproc.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

extern int sandbox_check(pid_t pid, const char *operation, int type, ...);
extern const int SANDBOX_CHECK_NO_REPORT;
#define SANDBOX_FILTER_GLOBAL_NAME 2

static int under(pid_t pid, const char *allowed, const char *denied) {
    int type = SANDBOX_FILTER_GLOBAL_NAME | SANDBOX_CHECK_NO_REPORT;
    return sandbox_check(pid, "mach-lookup", type, denied) == 1 &&
           sandbox_check(pid, "mach-lookup", type, allowed) == 0;
}

/* This program's own file; answers its length, or -1. */
int bl_self(unsigned char *out, size_t len) {
    int got = proc_pidpath(getpid(), out, (uint32_t)len);
    return got > 0 ? got : -1;
}

/* Kills the group, then every process under the profile. Answers how many it found outside the
 * group, or -1 if it cannot look. */
int bl_reap(int group, const unsigned char *allowed, size_t allowed_len, const unsigned char *denied, size_t denied_len) {
    char yes[256], no[256];
    static pid_t pids[65536];
    if (allowed_len >= sizeof yes || denied_len >= sizeof no) return -1;
    memcpy(yes, allowed, allowed_len);
    yes[allowed_len] = 0;
    memcpy(no, denied, denied_len);
    no[denied_len] = 0;
    if (group > 1) kill(-group, SIGKILL);
    int found = 0;
    /* Again until a pass finds none: one found may have forked while being looked for. */
    for (int pass = 0; pass < 100; pass++) {
        int count = proc_listallpids(pids, sizeof pids);
        if (count <= 0) return -1;
        int hit = 0;
        for (int i = 0; i < count; i++) {
            if (pids[i] <= 1 || pids[i] == getpid() || !under(pids[i], yes, no)) continue;
            if (kill(pids[i], SIGKILL) == 0) hit++;
        }
        if (hit == 0) break;
        found += hit;
        usleep(2000);
    }
    return found;
}
#else
int bl_self(unsigned char *out, size_t len) {
    (void)out;
    (void)len;
    return -1;
}

int bl_reap(int group, const unsigned char *allowed, size_t allowed_len, const unsigned char *denied, size_t denied_len) {
    (void)group;
    (void)allowed;
    (void)allowed_len;
    (void)denied;
    (void)denied_len;
    return -1;
}
#endif
