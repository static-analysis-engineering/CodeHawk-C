/* Issue #78 step 3 (functional summaries): localtime (C11 7.27.3.4).
   - functional (no side effects) removed: the result points to a static
     struct tm that may be overwritten by a later call to gmtime,
     localtime, ctime or asctime (C11 7.27.3p1); localtime also sets the
     time zone information as tzset does (POSIX).
   - not preserves-all-memory (as getenv): the static result and the time
     zone globals are modified, and an effect restricted to that storage
     cannot be expressed. Precision loss: valid-mem after the call open.
   - const(timer), captures(timer, none) added.
   no-capture(t, t1, t2) for parameters passed to localtime: open -> safe
   (5 secondary proof obligations).
   hour_index:       index bounds of hours[p->tm_hour] open: the field
                     postconditions (initialized, range 0..23) are not
                     applied (analyzer issue #94).
   heap_kept:        valid-mem(p) after the call: safe -> open (no
                     preserves-all-memory).
   stale_after_call: six[p->tm_hour] open (correct: the second call may
                     overwrite *p); valid-mem(p) safe -> open.
   timer_kept:       initialized(t) after the call (const).
   unchecked:        not-null of the result open. */

#include <stdlib.h>
#include <time.h>

int hours[24];
int six[6];

/* field ranges from the postconditions */
int hour_index(const time_t *t) {
  struct tm *p = localtime(t);
  if (p == NULL) return 0;
  return hours[p->tm_hour];
}

/* heap memory across the call */
char heap_kept(const time_t *t) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  (void) localtime(t);
  c = p[0];
  free(p);
  return c;
}

/* the result of the first call may be overwritten by the second call
   (C11 7.27.3p1): p->tm_hour is in 0..23 after the second call, not 2 */
int stale_after_call(const time_t *t1, const time_t *t2) {
  struct tm *p = localtime(t1);
  struct tm *q;
  if (p == NULL) return 0;
  p->tm_hour = 2;
  q = localtime(t2);
  if (q == NULL) return 0;
  return six[p->tm_hour];
}

/* timer is not modified */
time_t timer_kept(void) {
  time_t t = 0;
  (void) localtime(&t);
  return t;
}

int unchecked(const time_t *t) {
  return localtime(t)->tm_hour;
}

/* the same with the result of the second call discarded: *p may still be
   overwritten (before: safe, unsound; the memory based on the result of a
   summarized library call was abstracted only when a call result was
   assigned to a pointer variable) */
int stale_after_void_call(const time_t *t1, const time_t *t2) {
  struct tm *p = localtime(t1);
  if (p == NULL) return 0;
  p->tm_hour = 2;
  (void) localtime(t2);
  return six[p->tm_hour];
}
