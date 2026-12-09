/* Issue 111: a postcondition is stated over the argument values of the
   call. At a return site, a formal that may be modified in the body is
   instantiated with its value on entry (initial-value term), not with its
   current value.
   - keep_entry: r = n; n = 0; return r: return <= n holds against the entry
     value of n (proven), but would fail against the current value (0);
   - grow: n = n + 10; return n: return <= n fails against the entry value
     (must not be proven: before the fix the PO was n <= n);
   - unmodified: n is never assigned: instantiated with n itself;
   - strnlen_like: OSAL OS_strnlen pattern (maxlen reassigned). */

#include <stddef.h>
#include <string.h>

int keep_entry(int n)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_requires_none__))
  __attribute__((__chkc_post__(chkc_return <= chkc_arg(1))));

int keep_entry(int n) {
  int r = n;
  n = 0;
  return r;
}

int grow(int n)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_requires_none__))
  __attribute__((__chkc_post__(chkc_return <= chkc_arg(1))));

int grow(int n) {
  if (n > 1000) {
    return 0;
  }
  n = n + 10;
  return n;
}

int unmodified(int n)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_requires_none__))
  __attribute__((__chkc_post__(chkc_return <= chkc_arg(1))));

int unmodified(int n) {
  return n;
}

size_t strnlen_like(const char *s, size_t maxlen)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_bounded_string_arg__(1, chkc_arg(2))))
  __attribute__((__chkc_post__(chkc_return <= chkc_arg(2))));

size_t strnlen_like(const char *s, size_t maxlen) {
  const char *end = memchr(s, 0, maxlen);
  if (end != NULL) {
    maxlen = (size_t)(end - s);
  }
  return maxlen;
}
