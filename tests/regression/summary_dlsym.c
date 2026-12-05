/* Analyzer issue #98: the handle of dlsym may be null (default symbol
   search, e.g. glibc RTLD_DEFAULT; cFS OSAL OSAL_DLSYM_DEFAULT_HANDLE):
   summary precondition deref-read-null (was deref-read, which implies
   not-null). no-overlap(handle, name) stays (restrict parameters). */

#include <dlfcn.h>
#include <stddef.h>

/* null handle: no not-null proof obligation, initialized-range trivially
   valid for a null pointer */
void *lookup_default(const char *name) {
  return dlsym(NULL, name);
}

/* parameter handle: no not-null(h) api assumption */
void *lookup(void *h, const char *name) {
  return dlsym(h, name);
}

void *lookup_opened(const char *lib, const char *name) {
  void *h = dlopen(lib, RTLD_NOW);
  if (h == NULL) {
    return NULL;
  }
  return dlsym(h, name);
}
