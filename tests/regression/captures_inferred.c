/* Analyzer issue #79 (ctests/chc-analyzer-issues.md), design captures(i, C)
   step 3: captures inferred for functions that are not exported, from their
   capture proof obligations (none if all are safe, ret if only return sinks
   are not), recorded as guarantees in their api and distributed by the
   python front end to the call sites, where the callers' capture proof
   obligations use them in the next round.

   Expected statuses of the no-capture supporting proof obligations:
   - helper_ret (return q): violation (channel ret), helper_cap (g = q):
     violation;
   - caller_none, caller_ret: safe (round 1, guarantees none and ret of the
     helpers); chain: safe (round 2, guarantee none of caller_none);
   - caller_cap: open (helper_cap captures q); caller_ret_stored: the
     argument is safe, the stored result is open (the inferred guarantee has
     no ensures return == q);
   - helper_rec, caller_rec: open (recursion: no guarantee under the
     pessimistic rounds). */

int *g;

static void helper_none(int *q) { *q = 1; }
static int *helper_ret(int *q) { return q; }
static void helper_cap(int *q) { g = q; }
static void helper_rec(int *q, int n) { if (n > 0) { helper_rec(q, n - 1); } }

void caller_none(int *p) { helper_none(p); }
void caller_ret(int *p) { helper_ret(p); }
void caller_ret_stored(int *p) { g = helper_ret(p); }
void caller_cap(int *p) { helper_cap(p); }
void caller_rec(int *p) { helper_rec(p, 3); }
void chain(int *p) { caller_none(p); }
