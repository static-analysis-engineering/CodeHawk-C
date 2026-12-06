/* A call whose pointer result is assigned to a local pointer variable.
   Memory variables are based on fixed values (initial values, function
   return values), not on pointer variables, so the assignment changes no
   memory location: only the memory variables based on the value returned
   by the call are abstracted (in a loop, the return value of the call also
   denotes the value returned in an earlier iteration). Before, all memory
   variables were abstracted, which lost, e.g., the bound on t->idx across
   opendir (cFS OSAL OS_DirOpen_Impl). */

#include <dirent.h>
#include <stddef.h>

struct S { int n; int buf[10]; };
typedef struct { int lock; unsigned idx; } token_t;

extern struct S *get(void);

int tbl[4];

/* safe: t->idx < 4 is kept across opendir */
int across_library(token_t *t, const char *path) {
  if (t->idx >= 4) {
    return 0;
  }
  DIR *dp = opendir(path);
  if (dp == NULL) {
    return -1;
  }
  return tbl[t->idx];
}

/* open: q->n is checked only in the first iteration; in later iterations q
   is the value returned by another call of get */
int loop_return(void) {
  int r = 0;
  for (int i = 0; i < 3; i++) {
    struct S *q = get();
    if (i == 0) {
      if (q->n < 0 || q->n >= 10) {
        return 0;
      }
    } else {
      r += q->buf[q->n];
    }
  }
  return r;
}
