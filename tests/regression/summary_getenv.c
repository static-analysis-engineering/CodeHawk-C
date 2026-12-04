/* Issue #78 step 3 (functional summaries): getenv (C11 7.22.4.6, POSIX).
   - functional (modifies nothing) removed, not replaced by
     preserves-all-memory: C11 7.22.4.6p4: the returned string "may be
     overwritten by a subsequent call to the getenv function"; POSIX getenv:
     the returned pointer "might be invalidated or the string content might
     be overwritten by a subsequent call to getenv(), setenv(), unsetenv(),
     or putenv()".
   - const(name) added: the argument string is not modified (previously
     implied by functional).
   - kept: postconditions global-address, initialized, null-terminated,
     not-null (error-post null), captures(name, none).
   use_after_getenv: valid-mem(p) open (was proven: "getenv preserves all
   memory"). arg_kept: the facts about the argument buffer are kept across
   the call (const). Gap (#78): the program shall not modify the returned
   string (C11 7.22.4.6p4); not expressed in the summary. */

#include <stdlib.h>

char use_after_getenv(void) {
  char *p = getenv("HOME");
  if (p == NULL) return 0;
  (void) getenv("OTHER");
  return p[0];
}

char arg_kept(void) {
  char name[8] = "NAME";
  (void) getenv(name);
  return name[3];
}
