/* Issue #78 step 3 (functional summaries): chdir (POSIX).
   - functional (no side effects) removed: chdir changes the current
     working directory of the process, which changes the resolution of
     later relative path names, an observable side effect not modeled as a
     memory effect. It modifies no object in program memory other than
     errno.
   - preserves-all-memory and const(path) added (implied by functional
     before), captures(path, none) added (the path is not retained).
   Primary results unchanged. no-capture(path) for parameter path passed to
   chdir (heap_kept, ret_index): open -> safe (captures none).
   heap_kept:  valid-mem(p) after the call (preserves-all-memory).
   path_kept:  initialized(path[3]) after the call (const).
   ret_index:  index bounds of arr[r + 1] proven (post return == 0,
               error-post return == -1); the string preconditions on
               parameter path open.
   null_path:  not-null violation. */

#include <stdlib.h>
#include <unistd.h>

int arr[2];

/* heap memory stays valid across the call */
char heap_kept(const char *path) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  (void) chdir(path);
  c = p[0];
  free(p);
  return c;
}

/* facts about the path buffer are kept across the call */
char path_kept(void) {
  char path[8] = "tmpdir_";
  (void) chdir(path);
  return path[3];
}

/* return value is 0 or -1 */
int ret_index(const char *path) {
  int r = chdir(path);
  return arr[r + 1];
}

int null_path(void) {
  return chdir(NULL);
}
