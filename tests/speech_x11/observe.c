#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <link.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

/* Test-only observer. Every intercepted call delegates to the real library. */
static int log_fd = -1;
static void begin(void);

static void event(const char *name, int value)
{
    if (log_fd < 0)
        begin();
    char line[128];
    int size = snprintf(line, sizeof(line), "%s %d\n", name, value);
    if (log_fd >= 0 && size > 0 && (size_t)size < sizeof(line)) {
        if (write(log_fd, line, (size_t)size) != size)
            _exit(125);
    }
}

static int object(struct dl_phdr_info *info, size_t size, void *context)
{
    (void)size;
    (void)context;
    if (info->dlpi_name && info->dlpi_name[0]) {
        char line[1024];
        int length = snprintf(line, sizeof(line), "object %s\n", info->dlpi_name);
        if (length <= 0 || (size_t)length >= sizeof(line) || write(log_fd, line, (size_t)length) != length)
            _exit(125);
    }
    return 0;
}

__attribute__((constructor)) static void begin(void)
{
    if (log_fd >= 0)
        return;
    const char *path = getenv("SPEECH_OBSERVER_LOG");
    if (!path)
        _exit(125);
    log_fd = open(path, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
    if (log_fd < 0)
        _exit(125);
    event("loaded", 1);
    dl_iterate_phdr(object, NULL);
}

int connect(int socket_fd, const struct sockaddr *address, socklen_t length)
{
    int (*next)(int, const struct sockaddr *, socklen_t) = dlsym(RTLD_NEXT, "connect");
    if (!next) {
        event("lookup_failed", 1);
        errno = ENOSYS;
        return -1;
    }
    event("connect", address && length >= sizeof(address->sa_family) ? address->sa_family : -1);
    if (address && address->sa_family == AF_UNIX && length > offsetof(struct sockaddr_un, sun_path)) {
        const unsigned char *path = (const unsigned char *)((const struct sockaddr_un *)address)->sun_path;
        size_t bytes = length - offsetof(struct sockaddr_un, sun_path);
        char line[256];
        size_t position = 5;
        line[0] = 'u'; line[1] = 'n'; line[2] = 'i'; line[3] = 'x'; line[4] = ' ';
        if (bytes > sizeof(((struct sockaddr_un *)address)->sun_path))
            bytes = sizeof(((struct sockaddr_un *)address)->sun_path);
        if (bytes > 0 && path[0] != 0)
            bytes = strnlen((const char *)path, bytes);
        for (size_t i = 0; i < bytes; ++i) {
            const char digits[] = "0123456789abcdef";
            line[position++] = digits[path[i] >> 4];
            line[position++] = digits[path[i] & 15];
        }
        line[position++] = '\n';
        if (write(log_fd, line, position) != (ssize_t)position)
            _exit(125);
    }
    int result = next(socket_fd, address, length);
    int saved_errno = errno;
    event("connect_result", result);
    if (result < 0)
        event("connect_errno", saved_errno);
    errno = saved_errno;
    return result;
}

void *XOpenDisplay(const char *name)
{
    void *(*next)(const char *) = dlsym(RTLD_NEXT, "XOpenDisplay");
    event("XOpenDisplay", 1);
    if (!next) {
        event("lookup_failed", 1);
        return NULL;
    }
    return next(name);
}
