/* Analyzer issue #96: a null check on a pointer parameter excludes null in
   the region-set (sym_pointersets) domain; the dereference under the check
   is safe, not delegated to the api as not-null(p). Callers that pass NULL
   on purpose (optional out-parameter) then have no proof obligation. */

#include <stddef.h>
#include <stdlib.h>

/* optional out-parameter (cFS OSAL OS_ObjectIdFinalizeNew) */
int finalize(int status, int *outid) {
  if (outid != NULL) {
    *outid = status;
  }
  return status;
}

/* null selects a different path (cFS OSAL OS_GenericBinSemTake_Impl) */
int take(int *timeout) {
  if (timeout == NULL) {
    return -1;
  }
  return *timeout;
}

int not_guard(int *p) {
  if (!p) {
    return 0;
  }
  return *p;
}

/* pointer used as a condition (cFS OSAL OS_CreateSocketName) */
int truthy_guard(int *p) {
  if (p) {
    return *p;
  }
  return 0;
}

/* no check: delegated to the api */
int unguarded(int *p) {
  return *p;
}

int caller(void) {
  int id;
  int r = finalize(1, NULL);
  r += finalize(2, &id);
  r += take(NULL);
  return r + id;
}

/* allocation: the null of the error outcome is excluded only by a check */
int alloc_checked(void) {
  int *q = malloc(sizeof(int));
  if (q != NULL) {
    *q = 1;
    free(q);
    return 1;
  }
  return 0;
}

void alloc_unchecked(void) {
  int *q = malloc(sizeof(int));
  *q = 1;
  free(q);
}
