/* Analyzer issues #81, #82, #83 (ctests/chc-analyzer-issues.md).

   #81: an address-taken formal or global is read and written through its
   memory variable; the plain variable is assigned only at function entry.
   The memory variable is now initialized at entry too, and the facts of the
   plain variable are not used for an address-taken variable:
   - formal_read_addrtaken: all proof obligations on p are safe or
     delegated, as in formal_read_noaddr (before: not-null, valid-mem,
     in-scope and the bounds were open);
   - reassigned formals and globals (to an uninitialized local, to freed
     memory, to an opaque pointer): initialized( *p) and valid-mem stay open,
     never discharged from the entry value.
   #82: formal_freed_noaddr (p = h; free(h); use(p->a)): valid-mem(p) is
   reduced to distinct-region(h, n), a violation: dep-fail in the
   consolidated status (before: proven).
   #83: p = buf with p a formal is not a stack-address escape (parameters
   have automatic storage duration, C11 6.2.4p5); gp = buf with gp a global
   remains a violation (global_reassigned, global_written_reassigned). */

#include <stdlib.h>

int *gp;
struct sa { int a[4]; };
void keep_s(struct sa **pp);
int use_arr(int *a);
void keep(int **pp);

int formal_reassigned(int *p) {
  int buf[4];
  keep(&p);
  p = buf;
  return *p;
}

int global_reassigned(void) {
  int buf[4];
  keep(&gp);
  gp = buf;
  return *gp;
}

int formal_not_addrtaken(int *p) {
  int buf[4];
  p = buf;
  return *p;
}

int formal_written_reassigned(int *p) {
  int buf[4];
  *p = 1;
  keep(&p);
  p = buf;
  return *p;
}

int global_written_reassigned(void) {
  int buf[4];
  *gp = 1;
  keep(&gp);
  gp = buf;
  return *gp;
}

int formal_written_reassigned_noaddr(int *p) {
  int buf[4];
  *p = 1;
  p = buf;
  return *p;
}

int formal_freed(struct sa *p) {
  struct sa *h = malloc(sizeof(struct sa));
  if (h == NULL) {
    return 0;
  }
  keep_s(&p);
  p = h;
  free(h);
  return use_arr(p->a);
}

int formal_freed_noaddr(struct sa *p) {
  struct sa *h = malloc(sizeof(struct sa));
  if (h == NULL) {
    return 0;
  }
  p = h;
  free(h);
  return use_arr(p->a);
}

int formal_read_addrtaken(int *p) {
  int **q = &p;
  (void) q;
  return *p;
}

int formal_read_noaddr(int *p) {
  return *p;
}

int *getptr(void);

int formal_opaque_reassigned(int *p) {
  int **q = &p;
  (void) q;
  p = getptr();
  return *p;
}

int formal_opaque_reassigned_noaddr(int *p) {
  p = getptr();
  return *p;
}
