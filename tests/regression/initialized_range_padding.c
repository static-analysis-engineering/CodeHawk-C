/* Analyzer issue #88(d) (user decision: option 1): initialized-range
   (deref-read of memcpy, sendto, write, ...) requires every byte to have
   been written, including padding bytes. Padding takes unspecified values
   when a member is stored (C11 6.2.6.1p6) and may be a "wobbly"
   (indeterminate) representation (WG14 DR 451). Element stores prove the
   range only for element types without padding bytes (integer, enum,
   pointer, float, double); long double (x87: 10 of 16 bytes) and struct
   element types are excluded.
   int_elems:     int a[3], all elements stored: proven (element values of
                  an address-taken array; before: not found, open)
   int_read:      int a[3], a[2] read but not stored: open (initialized(a[2])
                  open as well)
   int_after_call: int a[3], all elements stored, then a passed to an
                  external function (contents abstracted): open
   ldbl_elems:    long double a[2], all elements stored: open
   struct_elems:  struct S a[2] (3 padding bytes each), members stored: open
   struct_memset: struct S a[2], memset over all bytes: proven
   struct_member: struct S s, members stored: open
   Whole-object initialization (memset, memcpy, read, ...) of a struct or
   scalar variable: proven if it covers sizeof(T) bytes, unless a part of
   the object was stored and the type may have padding bytes (a member store
   makes padding unspecified again, C11 6.2.6.1p6; the order of the stores
   and the initialization is not known). Also applied to the array rule.
   struct_var_memset:       memset(&s, 0, sizeof(s)): proven
   struct_var_memset_store: memset, then s.c = 1: open
   struct_arr_memset_store: struct S a[2]; memset, then a[0].c = 1: open
                            (was proven before)
   struct_var_short:        memset(&s, 0, 4) of 8 bytes: open
   int_var_memset:          int x; memset(&x, 0, sizeof(x)): proven
   nopad_memset_store:      struct P (no padding); memset, then p.a = 1:
                            proven
   struct_store_memset:     s.c = 1, then memset: open (conservative: order
                            not known) */

#include <string.h>

struct S { char c; int i; };

void int_elems(int *dst) {
  int a[3];
  a[0] = 1; a[1] = 2; a[2] = 3;
  memcpy(dst, a, sizeof(a));
}

void int_read(int *dst, int *y) {
  int a[3];
  a[0] = 1; a[1] = 2;
  *y = a[2];
  memcpy(dst, a, sizeof(a));
}

extern void ext_update(int *p);

void int_after_call(int *dst) {
  int a[3];
  a[0] = 1; a[1] = 2; a[2] = 3;
  ext_update(a);
  memcpy(dst, a, sizeof(a));
}

void ldbl_elems(long double *dst) {
  long double a[2];
  a[0] = 1.0L; a[1] = 2.0L;
  memcpy(dst, a, sizeof(a));
}

void struct_elems(struct S *dst) {
  struct S a[2];
  a[0].c = 1; a[0].i = 2; a[1].c = 3; a[1].i = 4;
  memcpy(dst, a, sizeof(a));
}

void struct_memset(struct S *dst) {
  struct S a[2];
  memset(a, 0, sizeof(a));
  memcpy(dst, a, sizeof(a));
}

void struct_member(struct S *dst) {
  struct S s;
  s.c = 1; s.i = 2;
  memcpy(dst, &s, sizeof(s));
}

void struct_var_memset(struct S *dst) {
  struct S s;
  memset(&s, 0, sizeof(s));
  memcpy(dst, &s, sizeof(s));
}

void struct_var_memset_store(struct S *dst) {
  struct S s;
  memset(&s, 0, sizeof(s));
  s.c = 1;
  memcpy(dst, &s, sizeof(s));
}

void struct_arr_memset_store(struct S *dst) {
  struct S a[2];
  memset(a, 0, sizeof(a));
  a[0].c = 1;
  memcpy(dst, a, sizeof(a));
}

void struct_var_short(struct S *dst) {
  struct S s;
  memset(&s, 0, 4);
  memcpy(dst, &s, sizeof(s));
}

void int_var_memset(int *dst) {
  int x;
  memset(&x, 0, sizeof(x));
  memcpy(dst, &x, sizeof(x));
}

struct P { int a; int b; };          /* no padding bytes */

void nopad_memset_store(struct P *dst) {
  struct P p;
  memset(&p, 0, sizeof(p));
  p.a = 1;
  memcpy(dst, &p, sizeof(p));
}

void struct_store_memset(struct S *dst) {
  struct S s;
  s.c = 1;
  memset(&s, 0, sizeof(s));
  memcpy(dst, &s, sizeof(s));
}
