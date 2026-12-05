/* Library-summary postconditions moved from the side effects (#78 step 2):
   initialized(*buf) / initialized(buf->f) are postconditions, so they hold
   only in the success outcome when the summary has an error discriminator
   (stat: zero-negone, field st_mode; time: error iff return == -1). */

#include <sys/stat.h>
#include <time.h>

int stat_checked(const char *path) {
  struct stat st;
  if (stat(path, &st) == 0) {
    return (int) st.st_mode;     /* safe: success outcome (field st_mode) */
  }
  return 0;
}

int stat_unchecked(const char *path) {
  struct stat st;
  (void) stat(path, &st);
  return (int) st.st_mode;       /* open: buf unspecified on failure */
}

int stat_other_field(const char *path) {
  struct stat st;
  if (stat(path, &st) == 0) {
    return (int) st.st_size;     /* open: only st_mode is stated */
  }
  return 0;
}

long time_checked(void) {
  time_t t;
  if (time(&t) >= 0) {
    return (long) t;             /* safe: success outcome (rv != -1) */
  }
  return 0;
}

long time_unchecked(void) {
  time_t t;
  (void) time(&t);
  return (long) t;               /* open: error outcome not excluded */
}
