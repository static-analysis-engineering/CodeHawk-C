/* __chkc_bounded_string_arg__(i, n): argument i is readable and initialized
   up to and including its first null character, or for n characters (the
   access of a strnlen-like read with bound n; OSAL names and paths, C23
   7.26.5.2 memchr). Weaker than null_terminated_string_arg: an array of n
   characters without a null character satisfies it.
   - use_name (external, declared): call-site proof obligations
     ptr-upper-bound/initialized-range with length min(20, ntp(arg)+1):
     a string literal and a 20-character field are safe; a parameter is
     delegated with the min length;
   - get_len (exported, defined): reads its argument with memchr(s, 0, 20);
     the declared precondition covers the read (no missing precondition). */

#include <stddef.h>
#include <string.h>

#define MAX_NAME 20

struct rec {
  char name[MAX_NAME];   /* not necessarily null-terminated */
};

extern int use_name(const char *name)
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_bounded_string_arg__(1, MAX_NAME)))
  __attribute__((__chkc_preserves_all_memory__));

size_t get_len(const char *s)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_bounded_string_arg__(1, MAX_NAME)));

size_t get_len(const char *s) {
  const char *end = memchr(s, 0, MAX_NAME);
  return end == NULL ? MAX_NAME : (size_t)(end - s);
}

int call_literal(void) {
  return use_name("TASK");
}

int call_field(struct rec *r) {
  return use_name(r->name);
}

int call_param(const char *p) {
  return use_name(p);
}

size_t call_exported(void) {
  return get_len("abc");
}

/* bound given by an argument (OS_strnlen): the declared precondition
   min(maxlen, ntp(s)+1) covers memchr(s, 0, maxlen) (no missing
   precondition); call sites check the min length with the actual bound */
size_t my_strnlen(const char *s, size_t maxlen)
  __attribute__((__chkc_exported__))
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_bounded_string_arg__(1, chkc_arg(2))))
  __attribute__((__chkc_post__(chkc_return <= chkc_arg(2))));

size_t my_strnlen(const char *s, size_t maxlen) {
  const char *end = memchr(s, 0, maxlen);
  return end == NULL ? maxlen : (size_t)(end - s);
}

size_t call_strnlen_field(struct rec *r) {
  return my_strnlen(r->name, sizeof(r->name));
}
