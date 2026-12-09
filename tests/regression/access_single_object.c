/* access(mode, i) without size-index: as in gcc, argument i points to (at
   least) one object of the referenced type, if that is a complete object
   type; unknown extent for void * (and incomplete types).
   - get_info (external): call sites get ptr-upper-bound(p, 1, struct info):
     a local struct and the last element of an array are safe; a 4-byte
     character buffer cast to struct info * is not;
   - fill_void (external, void *): no ptr-upper-bound obligation;
   - my_stat (exported, defined): memset of sizeof(struct info) bytes is
     covered by the declared one-object extent (bytes compared: 1 * 24 >= 24),
     not a missing precondition (OSAL OS_stat/OS_FDGetInfo pattern). */

#include <string.h>

struct info {
  int a;
  long b;
  char c[8];
};

extern int get_info(struct info *p)
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_access__(write_only, 1)))
  __attribute__((__chkc_preserves_all_memory__));

extern int fill_void(void *p)
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_access__(write_only, 1)))
  __attribute__((__chkc_preserves_all_memory__));

int my_stat(struct info *p)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_access__(write_only, 1)));

int my_stat(struct info *p) {
  memset(p, 0, sizeof(struct info));
  return 0;
}

int call_local(void) {
  struct info s;
  return get_info(&s);
}

int call_array_end(void) {
  struct info a[2];
  return get_info(&a[1]);
}

int call_small(void) {
  char buf[4];
  return get_info((struct info *)buf);
}

int call_void(void) {
  char buf[4];
  return fill_void(buf);
}
