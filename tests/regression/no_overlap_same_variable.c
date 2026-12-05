/* Analyzer issue #97: no-overlap of two addresses of the same variable is
   decided by their offsets: distinct struct members and distinct constant
   array indices do not overlap (C11 6.7.2.1p15, 6.2.5p20); the same location
   overlaps; union members, variable indices and a containing object are left
   open. */

#include <signal.h>
#include <string.h>

struct masks {
  sigset_t maximum;
  sigset_t normal;
};

struct masks gmasks;

/* cFS OSAL os-impl-tasks.c:298 */
void members_global(void) {
  sigfillset(&gmasks.maximum);
  sigprocmask(SIG_SETMASK, &gmasks.maximum, &gmasks.normal);
}

void members_local(void) {
  struct masks m;
  sigfillset(&m.maximum);
  sigprocmask(SIG_SETMASK, &m.maximum, &m.normal);
}

void same_location(void) {
  char buf[8] = { 0 };
  memcpy(buf, buf, 4);
}

void const_elements(void) {
  char b[2][4] = { { 0 } };
  memcpy(b[0], b[1], 4);
}

void var_elements(int i, int j) {
  char b[2][4] = { { 0 } };
  if (i >= 0 && i < 2 && j >= 0 && j < 2) {
    memcpy(b[i], b[j], 4);
  }
}

union u {
  char x[4];
  char y[4];
};

void union_members(void) {
  union u v = { { 0 } };
  memcpy(v.x, v.y, 4);
}

void distinct_variables(void) {
  char a[4] = { 0 };
  char b[4];
  memcpy(b, a, 4);
}
