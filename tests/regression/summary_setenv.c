/* Issue #78 step 3 (functional summaries): setenv (POSIX).
   - functional (modifies nothing) removed, not replaced by
     preserves-all-memory: a pointer returned by getenv "might be
     invalidated or the string content might be overwritten by a subsequent
     call to getenv(), setenv(), unsetenv(), or putenv()" (POSIX getenv).
   - const(envname), const(envval) added: the argument strings are not
     modified (previously implied by functional).
   - kept: zero-negone, captures(envname, none), captures(envval, none).
   use_after_setenv: valid-mem(p) open (was proven: "setenv preserves all
   memory"). args_kept: the facts about the argument buffer are kept across
   the call (const). Gap (#78): the global environ is modified but not
   named in the summary. */

#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>

char use_after_setenv(void) {
  char *p = getenv("HOME");
  if (p == NULL) return 0;
  (void) setenv("OTHER", "x", 1);
  return p[0];
}

char args_kept(void) {
  char name[8] = "NAME";
  (void) setenv(name, "x", 1);
  return name[3];
}
