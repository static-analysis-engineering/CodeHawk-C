/* Issue #78 step 3: GCC const (CIL: aconst) and pure on an external
   declaration give the side effect functional (modifies nothing) only, no
   postcondition. Decision (user, 2026-12-01, option 1): attribute-derived
   side effects are not used for the frame (escaped locals, globals) of a
   call until the dependency can be recorded (#78 step 4). The calls to
   ext_const and ext_pure are therefore treated like the call to ext_plain:
   x (escaped) and glob are abstracted, and the index proof obligations
   after the call are open. Control: strlen (library summary) does not
   abstract them, and the same proof obligations are safe. */

#include <string.h>

int ext_const(int) __attribute__((const));
int ext_pure(int) __attribute__((pure));
int ext_plain(int);

int glob;
int arr[2];

int t_const(void) {
  int x = 1;
  int *q = &x;
  glob = 1;
  (void) ext_const(3);
  return arr[x] + arr[glob] + *q;
}

int t_pure(void) {
  int x = 1;
  int *q = &x;
  glob = 1;
  (void) ext_pure(3);
  return arr[x] + arr[glob] + *q;
}

int t_plain(void) {
  int x = 1;
  int *q = &x;
  glob = 1;
  (void) ext_plain(3);
  return arr[x] + arr[glob] + *q;
}

int t_lib(const char *s) {
  int x = 1;
  int *q = &x;
  glob = 1;
  (void) strlen(s);
  return arr[x] + arr[glob] + *q;
}
