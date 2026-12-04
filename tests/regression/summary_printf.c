/* Issue #78 step 3 (functional summaries): printf.
   - functional (modifies nothing) replaced by preserves-all-memory; the
     stdout FILE object (C11 7.21.6.3p2) is modified but is not an argument
     and cannot be named in a summary (gap recorded in #78).
   - new postcondition geq(return, 0) with error postcondition lt(return, 0)
     (C11 7.21.6.3p3: negative on an output or encoding error).
   ret_unchecked: index lower bound open. ret_checked: proven from the guard.
   with_n: no-write-conversion violated. */

#include <stdio.h>

int arr[100];

int ret_unchecked(void) {
  int r = printf("abc");
  return arr[r];
}

int ret_checked(void) {
  int r = printf("abc");
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_n(void) {
  int count;
  printf("abc%n", &count);
}

void fmt_plain(long v) {
  printf("value: %d", v);
}

void fmt_newline(long v) {
  printf("value: %d\n", v);
}

void fmt_tab(long v) {
  printf("value:\t%d", v);
}
