/* Issue #78 step 3 (functional summaries): vprintf.
   - functional (modifies nothing) replaced by preserves-all-memory; the
     stdout FILE object (C11 7.21.6.10p2) is modified but cannot be named
     in a summary (gap recorded in #78, as for printf).
   - postcondition geq(return, 0) and error postcondition lt(return, 0)
     were already present (C11 7.21.6.10p3).
   ret_unchecked: index lower bound open. ret_checked: proven from the
   guard. with_n: no-write-conversion violated. The format arguments are
   matched against the va_list (analyzer issue #86). */

#include <stdarg.h>
#include <stdio.h>

int arr[100];

int ret_unchecked(va_list ap) {
  int r = vprintf("abc %d", ap);
  return arr[r];
}

int ret_checked(va_list ap) {
  int r = vprintf("abc %d", ap);
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_n(va_list ap) {
  vprintf("abc%n", ap);
}
