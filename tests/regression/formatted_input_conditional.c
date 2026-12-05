/* formatted-input (fscanf, sscanf; there is no scanf summary), #78 step 2:
   the k-th pointer argument after the format is initialized if the return
   value is at least k (C11 7.21.6.2p16), not unconditionally. */

#include <stdio.h>

int one_checked(void) {
  int x;
  if (fscanf(stdin, "%d", &x) == 1) {
    return x;                    /* safe: return == 1 >= 1 */
  }
  return 0;
}

int one_unchecked(void) {
  int x;
  (void) fscanf(stdin, "%d", &x);
  return x;                      /* open: input failure or EOF */
}

int two_all(void) {
  int x, y;
  if (fscanf(stdin, "%d %d", &x, &y) == 2) {
    return x == y;               /* safe (2): return == 2 */
  }
  return 0;
}

int two_partial(void) {
  int x, y;
  if (fscanf(stdin, "%d %d", &x, &y) >= 1) {
    return y;                    /* open: y needs return >= 2 */
  }
  return 0;
}

int two_partial_first(void) {
  int x, y;
  if (fscanf(stdin, "%d %d", &x, &y) >= 1) {
    return x;                    /* safe: x needs return >= 1 */
  }
  return 0;
}

int prior_kept(void) {
  int x = 5;
  (void) fscanf(stdin, "%d", &x);
  return x;                      /* safe: initialized before the call */
}

int sscanf_checked(const char *s) {
  int x;
  if (sscanf(s, "%d", &x) == 1) {
    return x;                    /* safe: arguments counted from 3 */
  }
  return 0;
}
