/* A local whose address has escaped (stored in a global) can be written
   through any pointer whose target is unknown, not only by callees.

   In f, after the call h() the global g may still hold &x (h may not have
   changed it), so the store *g = 2 may write x; afterwards x is 1 or 2
   (or g points elsewhere), so a[x] is not provably within bounds.

   Analyzer issue #79 (ctests/chc-analyzer-issues.md), follow-up: check
   whether the abstraction at a store with an unknown target
   (cCHAssignmentTranslator.ml) includes the escaped locals. */

int *g;

void h(void);

int f(void) {
  int a[2] = {0, 0};
  int x = 0;
  g = &x;
  h();
  x = 1;
  *g = 2;
  return a[x];
}

/* control: x does not escape; the store *g = 2 cannot write x, so a[x] is
   within bounds */
int f_control(void) {
  int a[2] = {0, 0};
  int x = 0;
  h();
  x = 1;
  *g = 2;
  return a[x];
}
