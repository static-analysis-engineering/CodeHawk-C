/* Issue #78 step 3 (functional summaries): dprintf (POSIX).
   - functional (modifies nothing) replaced by preserves-all-memory and
     captures(format, none); the write to the file descriptor is an I/O
     (observable) effect with no predicate, not modeled (as for write).
   - geq(return, 0) is now the success postcondition, with error
     postcondition lt(return, 0) (POSIX: negative on error; was
     unconditional, unsound).
   ret_unchecked: index lower bound open (was proven). ret_checked: proven
   from the guard. with_n: no-write-conversion violated. */

#define _POSIX_C_SOURCE 200809L
#include <stdio.h>

int arr[100];

int ret_unchecked(int fd) {
  int r = dprintf(fd, "abc");
  return arr[r];
}

int ret_checked(int fd) {
  int r = dprintf(fd, "abc");
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_n(int fd) {
  int count;
  dprintf(fd, "abc%n", &count);
}
