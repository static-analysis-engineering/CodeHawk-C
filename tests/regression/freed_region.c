/* Analyzer issue #82 (ctests/chc-analyzer-issues.md): the validity of a
   pointer across a call that frees memory is reduced to local supporting
   proof obligations distinct-region(e, n) (the freed argument e is not in
   the region of the pointer). These are now checked (CCHPOCheckDistinctRegion)
   and the consolidated status follows the reduction.

   Expected (valid-mem of p at the use after the free):
   - use_after_free (free(h) with p == h): distinct-region violation, the
     use is dep-fail;
   - free_other (free(h2), h2 another allocation): distinct-region open (two
     pointer values are not known to be distinct), the use is dep-open;
   - free_null (free(NULL)): distinct-region safe, the use is proven. */

#include <stdlib.h>

int use(int *p);

int use_after_free(void) {
  int *h = malloc(sizeof(int));
  int *p;
  if (h == NULL) {
    return 0;
  }
  p = h;
  free(h);
  return use(p);
}

int free_other(int *h2) {
  int *h = malloc(sizeof(int));
  int *p;
  if (h == NULL) {
    return 0;
  }
  p = h;
  free(h2);
  return use(p);
}

int free_null(void) {
  int *h = malloc(sizeof(int));
  int *p;
  if (h == NULL) {
    return 0;
  }
  p = h;
  free(NULL);
  return use(p);
}
