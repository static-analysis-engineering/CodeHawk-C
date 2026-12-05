/* Analyzer issue #88(c): the initialized-range fact of a call (memset,
   memcpy, ...) is recorded for a length argument that is an integer constant
   expression: constants, sizeof, casts, +, -, * (before: integer constants
   only). The value is used only if it is representable in the type of
   every cast and operation (it is then the value in C).
   sizeof_var:    memset(a, 0, sizeof(a))            40 of 40 bytes: proven
   sizeof_type:   memset(a, 0, 10 * sizeof(int))     40 of 40 bytes: proven
   sizeof_minus:  memset(a, 0, sizeof(a) - 4)        36 of 40 bytes: open
   narrowing:     memset(b, 0, (unsigned char) 300)  44 of 300 bytes in C:
                  open (CIL folds the cast to 44 at parse time, so the
                  representability check is not exercised here)
   variable_len:  memset(a, 0, n) with n == 40: no fact for a variable
                  length (remaining gap): open. ptr-upper-bound(&a, n) of
                  memset proven (40 <= 40); was a false violation before
                  analyzer issue #90 was fixed (size of int a[10] taken as
                  10 bytes). */

#include <string.h>

void sizeof_var(int *dst) {
  int a[10];
  memset(a, 0, sizeof(a));
  memcpy(dst, a, sizeof(a));
}

void sizeof_type(int *dst) {
  int a[10];
  memset(a, 0, 10 * sizeof(int));
  memcpy(dst, a, sizeof(a));
}

void sizeof_minus(int *dst) {
  int a[10];
  memset(a, 0, sizeof(a) - 4);
  memcpy(dst, a, sizeof(a));
}

void narrowing(char *dst) {
  char b[300];
  memset(b, 0, (unsigned char) 300);
  memcpy(dst, b, sizeof(b));
}

void variable_len(int *dst, unsigned int n) {
  int a[10];
  if (n != sizeof(a)) return;
  memset(a, 0, n);
  memcpy(dst, a, sizeof(a));
}
