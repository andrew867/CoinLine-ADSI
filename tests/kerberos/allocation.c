/* Linux/glibc-only observation of the actual shared decoder's allocations. */
#include <stddef.h>

extern void *__libc_realloc(void *, size_t);
extern void *__libc_calloc(size_t, size_t);

static _Thread_local int active;
static _Thread_local size_t calls, matching_callocs, array_bytes;

void allocation_begin(size_t bytes)
{
    calls = matching_callocs = 0;
    array_bytes = bytes;
    active = 1;
}

void allocation_end(size_t *reallocs, size_t *calloc_arrays)
{
    active = 0;
    *reallocs = calls;
    *calloc_arrays = matching_callocs;
}

void *realloc(void *pointer, size_t bytes)
{
    if (active)
        calls++;
    return __libc_realloc(pointer, bytes);
}

void *calloc(size_t count, size_t bytes)
{
    if (active && count && bytes == array_bytes / count &&
        count * bytes == array_bytes)
        matching_callocs++;
    return __libc_calloc(count, bytes);
}
