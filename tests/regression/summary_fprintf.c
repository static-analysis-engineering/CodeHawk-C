/* Issue #78 step 3 (functional summaries): fprintf.
   - fprintf returns a negative value on an output or encoding error
     (C11 7.21.6.1p14): geq(return, 0) is the success postcondition and
     lt(return, 0) the error postcondition (was: geq(return, 0)
     unconditionally, unsound).
   - side effects: preserves-all-memory, block-write(stream) (the FILE
     object, C11 7.21.1p2, 7.21.3), captures(format, none); was functional
     (modifies nothing).
   - precondition no-write-conversion(format) (user decision 2026-12-01): a
     %n conversion (C11 7.21.6.1p8) writes through an argument, which the
     summary does not model; generated for every output format-string
     precondition.
   ret_unchecked: the lower bound of the index is open (was proven from the
   unconditional postcondition). ret_checked: proven from the guard.
   with_newline: no-write-conversion safe (literal with a control character).
   with_n: no-write-conversion violated. nonliteral_fmt: open. */

#include <stdio.h>

int arr[100];

int ret_unchecked(FILE *f) {
  int r = fprintf(f, "abc");
  return arr[r];
}

int ret_checked(FILE *f) {
  int r = fprintf(f, "abc");
  if (r >= 0 && r < 100) {
    return arr[r];
  }
  return 0;
}

void with_newline(FILE *f) {
  fprintf(f, "value: %d\n", 3);
}

void with_n(FILE *f) {
  int count;
  fprintf(f, "abc%n", &count);
}

void nonliteral_fmt(FILE *f, const char *fmt) {
  fprintf(f, fmt);
}
