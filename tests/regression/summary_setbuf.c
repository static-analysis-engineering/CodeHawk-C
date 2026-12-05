/* Summary setbuf (C11 7.21.5.5): buf shall be a null pointer or point to an
   array of at least BUFSIZ characters (C11 7.21.5.5p2). The length was
   <ci>512</ci> (a name, not a number: named constant "512", and not the
   value of BUFSIZ, which is defined by the C library, at least 256,
   C11 7.21.2p7); now the named constant BUFSIZ.
   sb_bufsiz: buf[BUFSIZ]: ptr-upper-bound open (BUFSIZ symbolic)
   sb_null:   setbuf(f, NULL): no not-null obligation (deref-write-null)
   sb_small:  buf[16]: ptr-upper-bound open (BUFSIZ symbolic; a value for
              the target library would make it a violation) */

#include <stdio.h>

void sb_bufsiz(FILE *f) {
  static char buf[BUFSIZ];
  setbuf(f, buf);
}

void sb_null(FILE *f) {
  setbuf(f, NULL);
}

void sb_small(FILE *f) {
  static char buf[16];
  setbuf(f, buf);
}
