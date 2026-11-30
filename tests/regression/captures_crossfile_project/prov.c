/* Analyzer issue #84 (ctests/chc-analyzer-issues.md): provider. sum3 and
   first are not exported; the analyzer infers the side-effect guarantees
   captures(par-3, none) and captures(par-2, none) (the pointer parameters
   are only dereferenced), which Python distributes to the call sites in
   client.c (#79 follow-up). */

int sum3(int a, int b, const int *p) {
  return a + b + *p;
}

int first(int n, const int *p) {
  return n > 0 ? p[0] : 0;
}
