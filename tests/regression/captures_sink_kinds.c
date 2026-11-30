/* Analyzer issue #79 (ctests/chc-analyzer-issues.md), design captures(i, C)
   step 6: one function per capture sink kind and per non-sink of a pointer
   parameter p, complementing captures_param_sinks.c (store, return,
   conversion, local struct), captures_callee.c (call arguments, indirect
   call, memcpy), captures_inferred.c (recursion), captures_exported.c
   (declared captures violated in an exported function) and
   escape_captures.c (aliased arguments on the caller side).

   Expected statuses of the no-capture supporting proof obligations:
   - violation (the value is p, possibly with an offset, on every execution
     that reaches the sink): store of p->arr (array decay), &p->y, &p[2],
     p + 1; g = c ? p : 0 (CIL lowers it to branches; the sink is the store
     g = p); store through a pointer (*pp = p); store into an address-taken
     local (q = p with &q taken, also in addr_of_copy: a copy whose address
     is taken is not a copy, so the sink is the store, not &q); conversion in
     (uintptr_t)p == 0x1000; inline assembly operand; g = strcpy(p, s)
     (strcpy returns its first argument on every outcome);
   - open: variadic argument; g = strchr(p, 'a'): the relation return >= p
     holds only on the success outcome (the error outcome returns NULL), so
     there is no violation without a witness that the byte is found; the
     address of the parameter (&p, in repr_access and after p = &h in
     addr_param_reassigned): the exposed value is the content of p, which is
     represented by the memory variable at the stack address of p (p is
     address-taken), and that variable has no exact value (the facts of the
     local variable p are stale for an address-taken p and are not used);
     p = &h is not a sink (&h is not derived from p);
   - safe: q = p; q = &h; g = q (the stored value has a global base); the
     arguments of strcpy and strchr (captures ret, pointer return type;
     captures none for s);
   - none: dereferences, pointer comparison, sizeof. */

#include <stdint.h>
#include <string.h>

struct a { int arr[4]; };
struct s2 { int x; int y; };

int *g;
char *gc;
uintptr_t gu;
int h;

void use_pp(int **pp);
void vlog(const char *fmt, ...);

void arr_decay(struct a *p) { g = p->arr; }

void field_addr(struct s2 *p) { g = &p->y; }

void index_addr(int *p) { g = &p[2]; }

void ptr_arith(int *p) { g = p + 1; }

void ternary(int *p, int c) { g = c ? p : 0; }

void store_mem(int *p, int **pp) { *pp = p; }

void store_addrtaken(int *p) {
  int *q;
  int **r = &q;
  q = p;
  use_pp(r);
}

int cmp_int(int *p) { return (uintptr_t)p == 0x1000; }

void addr_of_copy(int *p) {
  int *q = p;
  use_pp(&q);
}

void repr_access(int *p) {
  uintptr_t b;
  memcpy(&b, &p, sizeof p);
  gu = b;
}

void addr_param_reassigned(int *p) {
  p = &h;
  use_pp(&p);
}

void asm_operand(int *p) { __asm__ volatile("" : : "r"(p)); }

void variadic(int *p) { vlog("%p", p); }

void reassigned_global(int *p) {
  int *q = p;
  q = &h;
  g = q;
}

int nonsinks(int *p, int *q) {
  int k = (int) sizeof(p);
  if (p < q) {
    return p[1] + *p + k;
  }
  return 0;
}

void lib_strcpy_ignored(char *p, const char *s) { strcpy(p, s); }

void lib_strcpy_stored(char *p, const char *s) { gc = strcpy(p, s); }

void lib_strchr_stored(char *p) { gc = strchr(p, 'a'); }
