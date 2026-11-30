/* Issue 77: out-parameter postconditions of exported functions.
   Provider interface: both functions are exported (chkc_exported) and
   declare an out-parameter postcondition (chkc_initializes). */

typedef int status_t;

/* success (return >= 0): *id initialized */
status_t get_id(int *id)
  __attribute__((chkc_exported, chkc_requires_none, chkc_preserves_all_memory,
                 chkc_error_returns_lt(0), chkc_initializes(1)));

/* unconditional: *v initialized */
int get_val(int *v)
  __attribute__((chkc_exported, chkc_requires_none, chkc_preserves_all_memory,
                 chkc_nonnull(1), chkc_initializes(1)));
