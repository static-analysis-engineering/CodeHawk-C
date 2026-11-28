/* C11 6.7.6.3p7: for a parameter declared T a[static N], the argument must
   point to the first element of an array of at least N elements (hence it
   is non-null); otherwise the behavior is undefined.

   Analyzer issue #80 (ctests/chc-analyzer-issues.md). The parser keeps the
   size (CIL: TPtr with attributes arraylen(4), static); the analyzer turns
   it into the preconditions not-null(a) and buffer(a, N * sizeof(T)), so
   that the call first4(b), with only 2 elements, is a violation even though
   first4 reads only a[0]. Without static (plain4) the size is discarded by
   the adjustment to a pointer, so no precondition may be derived. With a
   size parameter (lastn), the buffer size is n * sizeof(int). */

int first4(int a[static 4]) {
  return a[0];
}

/* control: no static, the declared size has no meaning */
int plain4(int a[4]) {
  return a[0];
}

int lastn(int n, int a[static n]) {
  return a[0];
}

int caller(void) {
  int b[2] = {1, 2};
  int c[4] = {1, 2, 3, 4};
  int r = first4(c);   /* ok: 4 elements */
  r += first4(b);      /* violation: fewer than 4 elements */
  r += plain4(b);      /* ok: no static */
  r += lastn(2, b);    /* ok: 2 elements */
  r += lastn(3, b);    /* violation: fewer than 3 elements */
  return r;
}
