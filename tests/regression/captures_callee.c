/* Analyzer issue #79 (ctests/chc-analyzer-issues.md), design captures(i, C)
   step 3: the capture proof obligations at call arguments and stored call
   results use the captures of the callee, from the library summaries and
   from attributes on the declaration (chkc_captures_none/_ret/_all, Clang
   noescape).

   Expected statuses of the no-capture supporting proof obligations:
   - safe: argument to a callee with captures none (call_none, noescape,
     strlen, the source of memcpy), or with captures ret and a pointer
     return type (call_ret_ignored, call_ret_stored, the destination of
     memcpy: the result is tracked by the capture analysis);
   - open: captures ret with an integer return type (exposure), captures all
     (ext_all, strtol), no captures (ext_undeclared), indirect call, and the
     store of the result of ext_ret into g (it may be p);
   - violation: g = memcpy(p, s, 4) (memcpy returns its first argument). */

#include <stdlib.h>
#include <string.h>

void *g;

void ext_none(int *q) __attribute__((chkc_captures_none(1)));
int *ext_ret(int *q) __attribute__((chkc_captures_ret(1)));
unsigned long ext_ret_int(int *q) __attribute__((chkc_captures_ret(1)));
void ext_all(int *q) __attribute__((chkc_captures_all(1)));
void ext_noescape(int *q __attribute__((noescape)));
void ext_undeclared(int *q);

void call_none(int *p) { ext_none(p); }
void call_ret_ignored(int *p) { ext_ret(p); }
void call_ret_stored(int *p) { g = ext_ret(p); }
void call_ret_int(int *p) { ext_ret_int(p); }
void call_all(int *p) { ext_all(p); }
void call_noescape(int *p) { ext_noescape(p); }
void call_undeclared(int *p) { ext_undeclared(p); }
void call_indirect(int *p, void (*fp)(int *)) { fp(p); }

void lib_memcpy_ignored(char *p, const char *s) { memcpy(p, s, 4); }
void lib_memcpy_stored(char *p, const char *s) { g = memcpy(p, s, 4); }
unsigned long lib_strlen(char *p) { return strlen(p); }
long lib_strtol(char *p) { return strtol(p, NULL, 10); }
