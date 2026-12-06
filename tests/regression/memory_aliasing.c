/* Writes through memory and the locations they may change (analyzer issue
   #99). A write to a location also changes every location that may alias
   it:
   - the same object at an overlapping offset (union members);
   - a different object, if one of them is reached through a pointer with an
     external value (parameter, loaded from memory, returned by a call) and
     the other is reached through another such pointer, is a global whose
     address may be taken (not static, or its address is taken), or is a
     local whose address escapes;
   and (strict aliasing, the default) the types may alias under the
   effective-type rule, C11 6.5p7: compatible types ignoring signedness, or
   a character type; with --no-strict-aliasing the types are not considered.

   Each function indexes tbl with a value that was 3 before the write: the
   index-upper-bound is safe only if the write cannot change it. */

#include <string.h>

struct s { int a; int b; };
union u { int i; unsigned int ui; float f; };
struct t { int *ptr; int v; };

int tbl[4];
int g;
static int sg;
static int sg_addr;
int *gp = &sg_addr;

/* open: q may alias p */
int two(struct s *p, struct s *q) { p->b = 3; q->b = 5; return tbl[p->b]; }

/* open: *r may be p->b */
int intptr(struct s *p, int *r) { p->b = 3; *r = 7; return tbl[p->b]; }

/* open: unsigned int and int may alias */
int uintptr(struct s *p, unsigned int *r) { p->b = 3; *r = 7; return tbl[p->b]; }

/* safe: a float lvalue cannot change an int object (C11 6.5p7) */
int fltptr(struct s *p, float *r) { p->b = 3; *r = 7.0f; return tbl[p->b]; }

/* open: a character lvalue may change any object */
int chrptr(struct s *p, char *r) { p->b = 3; *r = 7; return tbl[p->b]; }

/* safe: a pointer lvalue cannot change an int object */
int ptrptr(struct t *p, int **r) { p->v = 3; *r = 0; return tbl[p->v]; }

/* open: p may point to the non-static global g */
int glob(struct s *p) { p->b = 3; g = 9; return tbl[p->b]; }

/* open: the write through p may change g */
int glob2(int *p) { g = 3; *p = 9; return tbl[g]; }

/* safe: the address of sg is not taken (static) */
int sglob(int *p) { sg = 3; *p = 9; return tbl[sg]; }

/* open: the address of sg_addr is taken */
int sglob2(int *p) { sg_addr = 3; *p = 9; return tbl[sg_addr]; }

/* safe: x does not escape */
int loc(int *p) { int x = 3; *p = 9; return tbl[x]; }

/* open: members of a union overlap */
int un(union u *p) { p->i = 3; p->ui = 9; return tbl[p->i]; }

/* safe: members of a struct do not overlap */
int st(struct s *p) { p->b = 3; p->a = 9; return tbl[p->b]; }

/* open: memset writes characters through r, which may point to p->b
   whatever the type of r (C11 6.5p7: character access) */
int libflt(struct s *p, float *r) {
  p->b = 3;
  memset(r, 0, sizeof *r);
  return tbl[p->b];
}

/* open: memcpy writes through q, which may alias p */
int lib(struct s *p, struct s *q, const struct s *src) {
  p->b = 3;
  memcpy(q, src, sizeof *q);
  return tbl[p->b];
}
