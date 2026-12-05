/* Analyzer issue #90: the size (and offset) in bytes of a named array is its
   element count times the size of ITS element type, not times the size of
   the type of the proof obligation (which differs after a cast).
   memset_var:   int a[10]; memset(a, 0, n) with n == 40: ptr-upper-bound
                 (typ void, 40 bytes of 40) proven; before: size taken as
                 10 bytes, violation.
   memset_over:  n == 44: violation (44 bytes of 40).
   end_ptr:      char b[10]; ((int *) b) + 3: 12 bytes > 10: violation;
                 before: size taken as 40 bytes.
   read_oob:     char b[10]; ((int *) b)[2] reads bytes 8..11:
                 violation (12 <= 10). Analyzer issue #91 (fixed):
                 ptr-upper-bound-deref requires the end of the accessed
                 element, offset + sizeof(T), to be within the buffer; it
                 checked only the first byte (8 < 10) and was proven safe
                 (before #90: with size 40). */

#include <string.h>

void memset_var(unsigned int n) {
  int a[10];
  if (n != sizeof(a)) return;
  memset(a, 0, n);
}

void memset_over(unsigned int n) {
  int a[10];
  if (n != sizeof(a) + 4) return;
  memset(a, 0, n);
}

char b[10];

int *end_ptr(void) {
  return ((int *) b) + 3;
}

int read_oob(void) {
  return ((int *) b)[2];
}
