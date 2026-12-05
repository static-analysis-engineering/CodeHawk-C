/* Issue #78 step 3 (functional summaries): unsetenv (POSIX).
   - functional (modifies nothing) removed, not replaced by
     preserves-all-memory: a pointer returned by getenv "might be
     invalidated or the string content might be overwritten by a subsequent
     call to getenv(), setenv(), unsetenv(), or putenv()" (POSIX getenv).
   - const(name) added: the argument string is not modified (previously
     implied by functional).
   - kept: zero-negone, captures(name, none).
   use_after_unsetenv: valid-mem(p) open (was proven: "unsetenv preserves
   all memory"). arg_kept: the facts about the argument buffer are kept
   across the call (const). Gap (#78): the global environ is modified but
   not named in the summary. */

#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>

char use_after_unsetenv(void) {
  char *p = getenv("HOME");
  if (p == NULL) return 0;
  (void) unsetenv("OTHER");
  return p[0];
}

char arg_kept(void) {
  char name[8] = "NAME";
  (void) unsetenv(name);
  return name[3];
}
