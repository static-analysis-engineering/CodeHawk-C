/* Struct field invariants (global contract) and inferred memory effects.

   The contract cch_contracts/globaldefs.xml declares for the field data of
   ivec_t: not-null, valid-mem, in-scope, lower-bound, upper-bound.

   ivec_create (guarantee side): the value stored in v->data is the result
   of malloc after a null test. The proof obligations at the assignment
   (not-null and in-scope are added by the invariant) are discharged.

   ivec_set, ivec_get (assume side, field read): the proof obligations on
   v->data are discharged by the invariant. The upper bound of the access
   v->data[i] stays open: the invariant does not relate the size of the
   buffer to v->size (see struct_heap_invariant.c).

   ivec_sum (assume side, local copy): d holds a value read from v->data,
   and ivec_note is called between the read and the uses of d. ivec_note
   and ivec_sum are inferred to never deallocate memory, so valid-mem(v)
   holds after the call and valid-mem and in-scope carry over to d.

   ivec_drop (local copy in a function that deallocates): d is used after
   free(v->data). valid-mem(d) and in-scope(d) stay open, as they should.

   ivec_stale (limit of the scheme): the field is read again after
   free(v->data). The proof obligations on this read are discharged by the
   invariant although the object is deallocated: the lifetime of the object
   a field points to is assumed, not checked. Recorded so that a fix
   changes it visibly.

   ivec_rename: label is a pointer to char stored in a field; the
   assignment gets no null-terminated proof obligation.
*/

#include <stdlib.h>

typedef struct {
  int size;
  int *data;
  char *label;
} ivec_t;

static int notes = 0;

void ivec_note(int n) {
  notes = notes + (n > 0);
}

ivec_t *ivec_create(int n) {
  ivec_t *v;
  int *d;
  if (n <= 0 || n > 1000)
    return NULL;
  v = malloc(sizeof(ivec_t));
  if (v == NULL)
    return NULL;
  d = malloc(sizeof(int) * n);
  if (d == NULL) {
    free(v);
    return NULL;
  }
  v->data = d;
  v->size = n;
  v->label = NULL;
  return v;
}

int ivec_set(ivec_t *v, int i, int val) {
  if (i < 0 || i >= v->size)
    return 0;
  v->data[i] = val;
  return 1;
}

int ivec_get(ivec_t *v, int i) {
  if (i < 0 || i >= v->size)
    return 0;
  return v->data[i];
}

int ivec_sum(ivec_t *v) {
  int *d = v->data;
  int s = 0;
  int i;
  ivec_note(v->size);
  for (i = 0; i < v->size; i++)
    s = s + (d[i] & 1);
  return s;
}

int ivec_drop(ivec_t *v) {
  int *d = v->data;
  free(v->data);
  return d[0];
}

int ivec_stale(ivec_t *v) {
  free(v->data);
  return v->data[0];
}

void ivec_rename(ivec_t *v, char *label) {
  v->label = label;
}
