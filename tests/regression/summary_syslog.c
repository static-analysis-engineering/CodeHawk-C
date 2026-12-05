/* Issue #78 step 3 (functional summaries): syslog (POSIX).
   - functional (no side effects) removed: syslog sends the message to the
     system logger (and may open the connection, as openlog does), an
     observable side effect not modeled as a memory effect (as for printf,
     write, sendto). It modifies no object in program memory: %n is
     excluded by no-write-conversion (with_n: violation).
   - preserves-all-memory, const(message), captures(message, none) added
     (as the printf family; const and preserves-all-memory were implied by
     functional).
   No result change.
   heap_kept: valid-mem(p) after the call (preserves-all-memory).
   msg_kept:  initialized(msg[3]) after the call (const); the format string
              is not a literal: format-string, no-write-conversion and
              varargs open.
   with_m:    %m (syslog: the message for errno) is not recognized by the
              output format parser: no-write-conversion and varargs open
              (analyzer issue).
   with_n:    no-write-conversion violation.
   with_s:    the string preconditions of %s on parameter s open. */

#include <stdlib.h>
#include <syslog.h>

/* heap memory stays valid across the call */
char heap_kept(void) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  syslog(LOG_INFO, "message");
  c = p[0];
  free(p);
  return c;
}

/* facts about the message buffer are kept across the call */
char msg_kept(void) {
  char msg[8] = "message";
  syslog(LOG_INFO, msg);
  return msg[3];
}

/* %m: error message for errno (syslog extension of the format) */
void with_m(void) {
  syslog(LOG_ERR, "failed: %m");
}

/* %n writes through an argument */
void with_n(void) {
  int count;
  syslog(LOG_INFO, "abc%n", &count);
}

void with_s(const char *s) {
  syslog(LOG_INFO, "name: %s", s);
}
