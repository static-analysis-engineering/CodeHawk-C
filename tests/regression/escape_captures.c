/* Analyzer issue #79 (ctests/chc-analyzer-issues.md), design captures(i, C)
   step 4 (caller relaxation, phase 1): the address of a local passed
   directly to a callee (f(&x)) does not escape if the callee has
   captures(j, none), or captures(j, ret) and the result is discarded; x is
   then not abstracted at the later call other(), and a[x] (x == 2) is safe.

   Expected for a[x] (index-upper-bound) and the consolidated status:
   - safe: f_none, f_ret_discarded (trust-lib: attribute on an external
     function), f_inferred (proven: the inferred captures of helper rest on
     its own capture proof obligations), f_inferred_ext (trust-lib, through
     helper_ext, whose captures rest on the attribute of get_none), f_memset
     (proven: standard library summary);
   - open: f_ret_stored (the result may carry &x), f_all, f_undeclared,
     f_aliased (the second parameter of get_pair may capture), f_copy
     (q = &x is an escape in phase 1);
   - f_strchr: a[buf[0]] is open: the stored result of strchr may point
     into buf, and use(p) may write through it (before step 4, buf did not
     escape and the write was not attributed to it). */

#include <string.h>

int a[10];
int *g;

void get_none(int *p) __attribute__((chkc_captures_none(1)));
int *get_ret(int *p) __attribute__((chkc_captures_ret(1)));
void get_all(int *p) __attribute__((chkc_captures_all(1)));
void get_undeclared(int *p);
void get_pair(int *p, int *q) __attribute__((chkc_captures_none(1)));
void other(void);
void use(char *p);

static void helper(int *p) { *p = 0; }
static void helper_ext(int *p) { get_none(p); }

int f_none(void) { int x = 1; get_none(&x); x = 2; other(); return a[x]; }
int f_ret_discarded(void) { int x = 1; get_ret(&x); x = 2; other(); return a[x]; }
int f_ret_stored(void) { int x = 1; g = get_ret(&x); x = 2; other(); return a[x]; }
int f_all(void) { int x = 1; get_all(&x); x = 2; other(); return a[x]; }
int f_undeclared(void) { int x = 1; get_undeclared(&x); x = 2; other(); return a[x]; }
int f_aliased(void) { int x = 1; get_pair(&x, &x); x = 2; other(); return a[x]; }
int f_copy(void) { int x = 1; int *q = &x; get_none(q); x = 2; other(); return a[x]; }
int f_inferred(void) { int x = 1; helper(&x); x = 2; other(); return a[x]; }
int f_inferred_ext(void) { int x = 1; helper_ext(&x); x = 2; other(); return a[x]; }
int f_memset(void) { int x; memset(&x, 0, sizeof x); x = 2; other(); return a[x]; }
int f_strchr(void) {
  char buf[4];
  char *p;
  buf[0] = 1; buf[1] = 0;
  p = strchr(buf, 2);
  use(p);
  return a[buf[0]];
}
