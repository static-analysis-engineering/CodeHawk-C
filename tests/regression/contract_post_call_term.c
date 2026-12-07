/* Contract postconditions with a call term of a const function on an
   out-parameter, in the success outcome of an error discriminator
   (__chkc_post__, __chkc_error_returns_ne__): checked at the return sites of
   the function, used at the call sites (cluster A step 2, issue 105). */

typedef unsigned int uint32;
typedef int int32;
#define TYPE_TASK 1
#define TYPE_SEM  2

typedef struct { uint32 obj_idx; uint32 obj_type; } token_t;

uint32 limit_g;
int sems[20];

uint32 get_max(uint32 idtype) {
  switch (idtype) {
  case TYPE_TASK: return 64;
  case TYPE_SEM: return 20;
  default: return 0;
  }
}

/* reads a global: not const */
uint32 get_lim(uint32 idtype) {
  return idtype == TYPE_SEM ? limit_g : 0;
}

/* correct */
int32 by_id_ok(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_ok(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id = get_max(idtype);
  if (max_id == 0) return -1;
  token->obj_idx = id % max_id;
  return 0;
}

/* no bound: open */
int32 by_id_nobound(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_nobound(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id = get_max(idtype);
  if (max_id == 0) return -1;
  token->obj_idx = id;
  return 0;
}

/* bound for a different type: open */
int32 by_id_othertype(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_othertype(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id = get_max(TYPE_TASK);
  if (max_id == 0) return -1;
  token->obj_idx = id % max_id;
  return 0;
}

/* formal modified before the call: open */
int32 by_id_modified(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_modified(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id;
  idtype = TYPE_TASK;
  max_id = get_max(idtype);
  if (max_id == 0) return -1;
  token->obj_idx = id % max_id;
  return 0;
}

/* success returned on the error path: open */
int32 by_id_badreturn(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_badreturn(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id = get_max(idtype);
  if (max_id == 0) { token->obj_idx = id; return 0; }
  token->obj_idx = id % max_id;
  return 0;
}

/* non-const bound function: open */
int32 by_id_nonconst(uint32 idtype, uint32 id, token_t *token)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_lim(chkc_arg(1)))));

int32 by_id_nonconst(uint32 idtype, uint32 id, token_t *token) {
  uint32 max_id = get_lim(idtype);
  if (max_id == 0) return -1;
  token->obj_idx = id % max_id;
  return 0;
}

/* returned value unknown: open */
int32 by_id_rc(uint32 idtype, uint32 id, token_t *token, int32 rc)
  __attribute__((__chkc_error_returns_ne__(0)))
  __attribute__((__chkc_post__(chkc_arg(3)->obj_idx < get_max(chkc_arg(1)))));

int32 by_id_rc(uint32 idtype, uint32 id, token_t *token, int32 rc) {
  token->obj_idx = id;
  return rc;
}

/* success tested: index bounded by get_max(TYPE_SEM) == 20: safe */
int use_ok(uint32 id) {
  token_t token;
  if (by_id_ok(TYPE_SEM, id, &token) == 0) return sems[token.obj_idx];
  return 0;
}

/* success not tested: open */
int use_unchecked(uint32 id) {
  token_t token;
  token.obj_idx = 0;
  (void) by_id_ok(TYPE_SEM, id, &token);
  return sems[token.obj_idx];
}

/* bound for TYPE_TASK (64) exceeds the table: open */
int use_task(uint32 id) {
  token_t token;
  if (by_id_ok(TYPE_TASK, id, &token) == 0) return sems[token.obj_idx];
  return 0;
}

extern uint32 ext_count(void);

/* unsigned m != 0 is m >= 1: not-zero(m) safe */
uint32 guarded_mod(uint32 x) {
  uint32 m = ext_count();
  if (m == 0) return 0;
  return x % m;
}
