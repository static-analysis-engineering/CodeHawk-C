/* Analyzer issue #79 (ctests/chc-analyzer-issues.md), design captures(i, C)
   step 3: declared captures of exported functions (chkc_exported) are
   guarantees of the module, checked by primary proof obligations
   (PPOguarantee) at the capture sinks, and used by the callers in the same
   file instead of inferred ones.

   Expected:
   - exp_none_bad (g = p) and exp_none_returns (return p, declared none):
     guarantee violations (primary);
   - exp_ret (return p, declared ret): the return sink is covered by the
     declaration (supporting proof obligation, channel ret);
   - call_exp_none: safe (declared captures none of exp_none);
   - call_exp_undeclared: open (exported without captures: inferred
     captures are not used). */

int *g;

void exp_none(int *p) __attribute__((chkc_exported, chkc_captures_none(1)));
void exp_none_bad(int *p) __attribute__((chkc_exported, chkc_captures_none(1)));
int *exp_ret(int *p) __attribute__((chkc_exported, chkc_captures_ret(1)));
int *exp_none_returns(int *p) __attribute__((chkc_exported, chkc_captures_none(1)));
void exp_undeclared(int *p) __attribute__((chkc_exported));

void exp_none(int *p) { *p = 1; }
void exp_none_bad(int *p) { g = p; }
int *exp_ret(int *p) { return p; }
int *exp_none_returns(int *p) { return p; }
void exp_undeclared(int *p) { *p = 2; }

void call_exp_none(int *p) { exp_none(p); }
void call_exp_undeclared(int *p) { exp_undeclared(p); }
