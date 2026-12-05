/* Issue #78 step 3 (functional summaries): strerror (C11 7.24.6.2).
   - functional (no side effects) removed: the returned string "may be
     overwritten by a subsequent call to the strerror function" (C11
     7.24.6.2p4); glibc (>= 2.32) frees the previous message buffer for an
     unknown error number, so an earlier result may become invalid.
   - not preserves-all-memory; no const/captures (the only parameter is an
     int): empty side-effect list.
   stale_after_call: valid-mem(s1) after the second call: safe -> open.
                     This was an unsound proof ("strerror preserves all
                     memory").
   heap_kept:        valid-mem(p) after the call: safe -> open (precision).
   msg_len, stale_after_call: null-terminated and initialized-range of the
                     result open, although the summary has the post
                     null-terminated(return) (analyzer issue #95);
                     uint-overflow of strlen(s1) + strlen(s2) open. */

#include <stdlib.h>
#include <string.h>

/* postconditions: not-null and null-terminated */
size_t msg_len(int e) {
  return strlen(strerror(e));
}

/* heap memory across the call */
char heap_kept(int e) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  (void) strerror(e);
  c = p[0];
  free(p);
  return c;
}

/* the result of the first call may be freed by the second call (glibc,
   unknown error numbers) */
size_t stale_after_call(int e1, int e2) {
  char *s1 = strerror(e1);
  char *s2 = strerror(e2);
  return strlen(s1) + strlen(s2);
}
