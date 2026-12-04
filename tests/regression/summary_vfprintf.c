/* Issue #78 step 3 (functional summaries): vfprintf.
   - functional (modifies nothing) replaced by preserves-all-memory and
     block-write(stream) (the FILE object, C11 7.21.1p2).
   - geq(return, 0) is now the success postcondition, with error
     postcondition lt(return, 0) (C11 7.21.6.8p3; was unconditional,
     unsound).
   ret_unchecked: index lower bound open (was proven). ret_checked: proven
   from the guard. with_n: no-write-conversion violated; the arguments come
   from the va_list and are not checked. */

#include <stdarg.h>
#include <stdio.h>

int arr[100];

int ret_unchecked(FILE *f, va_list ap) {
  int r = vfprintf(f, "abc %d", ap);
  return arr[r];
}

int ret_checked(FILE *f, va_list ap) {
  int r = vfprintf(f, "abc %d", ap);
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_n(FILE *f, va_list ap) {
  vfprintf(f, "abc%n", ap);
}
