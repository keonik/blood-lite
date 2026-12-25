/* What Blood's std lacks for forking a working tree: clonefile(2) and chdir(2).
 * Elsewhere than macOS the clone reports "not supported" and the caller checks out instead. */
#include <errno.h>
#include <unistd.h>
#ifdef __APPLE__
#include <sys/clonefile.h>
#endif

int bl_clonefile(const char *src, const char *dst) {
#ifdef __APPLE__
    return clonefile(src, dst, CLONE_NOFOLLOW);
#else
    (void)src;
    (void)dst;
    errno = ENOTSUP;
    return -1;
#endif
}

int bl_chdir(const char *path) {
    return chdir(path);
}
