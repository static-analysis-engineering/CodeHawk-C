/* memchr reads sequentially and stops at the first match (C23 7.26.5.2p2;
   finding O8, OSAL OS_strnlen). The summary has two guarded preconditions:
     c == 0:  deref-read(s, min(n, nullterminator-pos(s) + 1))
     c != 0:  deref-read(s, n)
   evaluated on the syntax of the argument c (constant or not); if c is not
   a constant both apply (C11 7.24.5.1 strength, sound). */

#include <stddef.h>
#include <string.h>

/* OS_strnlen: c == 0, s a parameter: the min-length condition is delegated
   to the callers, not the condition on maxlen alone */
static size_t my_strnlen(const char *s, size_t maxlen) {
  const char *end = memchr(s, 0, maxlen);
  if (end != NULL) {
    maxlen = (size_t)(end - s);
  }
  return maxlen;
}

/* string literal shorter than the bound: safe, directly */
int lit_zero(void) {
  return memchr("abc", 0, 64) != NULL;
}

/* and through the delegated condition */
size_t call_strnlen(void) {
  return my_strnlen("TASK_NAME", 20);
}

/* c != 0: n readable bytes are needed (64 > 4: violation) */
int lit_char(void) {
  return memchr("abc", 'x', 64) != NULL;
}

/* c unknown: both preconditions (64 bytes: violation) */
int lit_unknown(int c) {
  return memchr("abc", c, 64) != NULL;
}

/* c != 0 within bounds: safe */
int lit_char_ok(void) {
  return memchr("abc", 'x', 4) != NULL;
}
