/* Not-null from a null test on a pointer parameter.

   set_if dereferences p only if p != NULL. The pointer-set domain models p
   as a branch between an external region and its NULL companion region and
   removes the NULL symbol inside the test, so not-null(p) is discharged
   locally. Before, it was delegated to the api: set_if had the
   precondition not-null(p), and the call set_if(NULL, 1) in reset was a
   violation.

   deref has no null test: not-null(p) is delegated to the api, as before.
*/

#include <stddef.h>

void set_if(int *p, int v) {
  if (p != NULL)
    *p = v;
}

void reset(int *q) {
  set_if(q, 0);
  set_if(NULL, 1);
}

int deref(int *p) {
  return *p;
}
