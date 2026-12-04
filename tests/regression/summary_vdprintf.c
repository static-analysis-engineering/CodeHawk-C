/* Issue #78 step 3 (functional summaries): vdprintf (POSIX).
   - removed precondition no-overlap(stream, format): vdprintf has no
     stream parameter (the first argument is an int fd), so the term named
     nothing.
   - functional (modifies nothing) replaced by preserves-all-memory; the
     write to the file descriptor is an I/O effect without a predicate, not
     modeled.
   - new postcondition geq(return, 0) with error postcondition lt(return, 0)
     (POSIX: negative on error).
   ret_unchecked: index lower bound open. ret_checked: proven from the
   guard. with_n: no-write-conversion violated. The format arguments are
   matched against the va_list (analyzer issue #86). */

#define _POSIX_C_SOURCE 200809L
#include <stdarg.h>
#include <stdio.h>

int arr[100];

int ret_unchecked(int fd, va_list ap) {
  int r = vdprintf(fd, "abc %d", ap);
  return arr[r];
}

int ret_checked(int fd, va_list ap) {
  int r = vdprintf(fd, "abc %d", ap);
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_n(int fd, va_list ap) {
  vdprintf(fd, "abc%n", ap);
}
