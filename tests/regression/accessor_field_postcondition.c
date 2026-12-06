/* Field accessor postconditions (cFS OSAL cluster A: OS_OBJECT_TABLE_GET(tbl,
   tok) = &tbl[OS_ObjectIndexFromToken(&tok)], where the accessor returns
   token->obj_idx).

   - A write-free function that is not exported gets the side-effect
     guarantee functional (modifies nothing), and the postconditions
     return == (*arg n).f or return == g found in its invariants. Callers
     receive both (call-site post-assumes and side-assumes) and keep the
     values of the objects addressed by the arguments across the call.
   - A function that writes memory gets the postcondition if the location
     has its entry value at the return (invariants, which account for writes
     through pointers that may alias it, analyzer issue #99); without
     functional the caller abstracts the argument objects, so the relation
     is with the value after the call.
   - The fields of a struct pointed to by a parameter have their entry value
     (memory reference of the parameter's pointee; analyzer issue #100),
     also through a typedef'd pointer type.
   - read_then_write gets no postcondition: the write through q may change
     p->obj_idx (analyzer issue #99). */

typedef unsigned int osal_index_t;

typedef struct {
  int lock_mode;
  unsigned obj_type;
  osal_index_t obj_idx;
  unsigned obj_id;
} token_t;

static inline osal_index_t index_from_token(const token_t *token) {
  return token->obj_idx;
}

int tbl[16];

/* index-upper-bound safe: token.obj_idx == 3 is kept across the call */
int use_local(void) {
  token_t token;
  token.obj_idx = 3;
  return tbl[index_from_token(&token)];
}

/* index-upper-bound open: nothing is known about t->obj_idx */
int use_param(token_t *t) {
  return tbl[index_from_token(t)];
}

/* lookup establishes the bound, the accessor carries it to the index */
static int lookup(token_t *token, unsigned id) {
  if (id >= 16) {
    return -1;
  }
  token->obj_idx = id;
  return 0;
}

int use_lookup(unsigned id) {
  token_t token;
  if (lookup(&token, id) != 0) {
    return 0;
  }
  if (token.obj_idx >= 16) {
    return 0;
  }
  return tbl[index_from_token(&token)];
}

/* the entry value of p->obj_idx is returned after a write through q, which
   may alias p: p->obj_idx may have changed, no postcondition
   return == (*arg1).obj_idx */
static osal_index_t read_then_write(token_t *p, token_t *q) {
  osal_index_t r = p->obj_idx;
  q->obj_idx = 20;
  return r;
}

/* index-upper-bound open (read_then_write(&x, &x) returns 3, but no
   relation with x.obj_idx == 20 may be assumed) */
int use_aliased(void) {
  token_t x;
  x.obj_idx = 3;
  osal_index_t i = read_then_write(&x, &x);
  if (x.obj_idx < 16) {
    return tbl[i];
  }
  return 0;
}

/* write-free accessor of a global: return == g */
static int limit = 8;

static int get_limit(void) {
  return limit;
}

/* index bounds open: limit == 4 is kept across the call (functional), but
   get_limit has no proof obligations and is not analyzed, so the
   postcondition return == limit is not inferred */
int use_limit(void) {
  limit = 4;
  int n = get_limit();
  return tbl[n];
}

/* index bounds open: the value of limit is unknown */
int use_limit_unknown(void) {
  int n = get_limit();
  return tbl[n];
}

/* Preserved values: a function that is not write-free gets the side-effect
   guarantee preserves-value((*arg n).f) for each field addressed by a
   pointer parameter that has its entry value at every return statement
   (invariants, which account for writes through pointers that may alias it,
   analyzer issue #99, and for calls). The caller saves the value before the
   call and restores it after the abstractions of the call. */

/* writes another field: preserves obj_idx, postcondition
   return == (*arg1).obj_idx */
static osal_index_t index_and_lock(token_t *token) {
  token->lock_mode = 1;
  return token->obj_idx;
}

/* index-upper-bound safe */
int use_index_and_lock(void) {
  token_t token;
  token.obj_idx = 3;
  return tbl[index_and_lock(&token)];
}

/* void setter: preserves obj_idx */
static void set_lock(token_t *token, int mode) {
  if (mode) {
    token->lock_mode = mode;
    return;
  }
  token->lock_mode = 0;
}

/* index-upper-bound safe */
int use_set_lock(void) {
  token_t token;
  token.obj_idx = 3;
  set_lock(&token, 1);
  return tbl[token.obj_idx];
}

/* writes obj_idx on one path: obj_idx not preserved */
static void set_some(token_t *token, int mode) {
  if (mode) {
    token->obj_idx = 20;
    return;
  }
  token->lock_mode = 0;
}

/* index-upper-bound open */
int use_set_some(void) {
  token_t token;
  token.obj_idx = 3;
  set_some(&token, 1);
  return tbl[token.obj_idx];
}

/* writes through r, which may point to token->obj_idx: not preserved */
static void set_via(token_t *token, osal_index_t *r) {
  token->lock_mode = 1;
  *r = 20;
}

/* index-upper-bound open */
int use_set_via(void) {
  token_t token;
  osal_index_t z;
  token.obj_idx = 3;
  set_via(&token, &z);
  return tbl[token.obj_idx];
}
