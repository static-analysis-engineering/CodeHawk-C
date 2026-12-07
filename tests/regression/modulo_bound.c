/* Unsigned e1 % e2 with a non-constant divisor (C11 6.5.5p6): the result r
   satisfies 0 <= r <= e1 and r < e2 when e2 != 0; e2 == 0 is undefined
   (6.5.5p5) and reported by the not-zero proof obligation on e2.
   mod_param, mod_call: index bounds safe (were open).
   mod_too_large: the divisor may exceed the array size: open.
   mod_signed: signed operands not handled: open.
   unguarded, twice: not-zero(m) must be delegated to the api, not proven
   from the constraint r < m itself (a basic block is analyzed
   forward-backward; an unconditional r < m would refine m >= 1 at the
   location of the proof obligation). */

int tbl[16];
int tbl2[8];

unsigned int max_for(int k) { return (k == 1) ? 16 : 0; }

int mod_param(unsigned int x, unsigned int m) {
  if (m == 0 || m > 16) return 0;
  return tbl[x % m];
}

int mod_call(unsigned int x) {
  unsigned int m = max_for(1);
  if (m == 0 || m > 16) return 0;
  return tbl[x % m];
}

int mod_too_large(unsigned int x, unsigned int m) {
  if (m == 0 || m > 16) return 0;
  return tbl2[x % m];
}

int mod_signed(int x, int m) {
  if (x < 0 || m <= 0 || m > 16) return 0;
  return tbl[x % m];
}

unsigned int unguarded(unsigned int x, unsigned int m) {
  return x % m;
}

unsigned int twice(unsigned int x, unsigned int y, unsigned int m) {
  unsigned int a = x % m;
  return a + y % m;
}
