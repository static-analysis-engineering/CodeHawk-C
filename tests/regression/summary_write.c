/* Issue #78 step 3 (functional summaries): write (POSIX).
   - functional (no side effects) removed: write modifies a file, an
     observable side effect (C11 5.1.2.3p2, p6), not expressible as a
     memory effect (not modeled, as for sendto and dprintf). It modifies no
     object in program memory other than errno (writes-errno: none, as
     before).
   - preserves-all-memory and const(buf) added (previously implied by
     functional); captures(buf, none) added: the data are copied, buf is
     not retained.
   - precondition deref-read(buf, nbyte): length index-size -> byte-size
     (nbyte counts bytes; analyzer issue #88): ptr-upper-bound with type
     char instead of the void target type (same values: void counted as 1
     byte).
   - kept: posts 0 <= return <= nbyte, error-post return == -1.
   No result change: the same proof obligations and statuses as with
   functional.
   heap_kept:    valid-mem(p) after the call (preserves-all-memory);
                 initialized-range(p, 1) open (no initialized-range rule for
                 heap memory).
   args_kept:    initialized(buf[3]) after the call (const).
   struct_write: 8 bytes of struct S: bound proven; initialized-range open
                 (member stores; no rule for member-wise initialization of a
                 struct without padding).
   over_write:   sizeof(s) + 4: violation (12 > 8). */

#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct S { int a; int b; };

/* heap memory stays valid across the call */
char heap_kept(int fd) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  (void) write(fd, p, 1);
  c = p[0];
  free(p);
  return c;
}

/* facts about the buffer are kept across the call */
char args_kept(int fd) {
  char buf[8] = "message";
  (void) write(fd, buf, 8);
  return buf[3];
}

/* byte count over a struct (8 bytes) */
int struct_write(int fd) {
  struct S s;
  s.a = 1; s.b = 2;
  return (int) write(fd, &s, sizeof(s));
}

/* byte count larger than the buffer */
int over_write(int fd) {
  struct S s;
  memset(&s, 0, sizeof(s));
  return (int) write(fd, &s, sizeof(s) + 4);
}
