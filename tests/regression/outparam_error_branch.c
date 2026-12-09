/* Issue 112: out-parameter postcondition that holds only in the success
   outcome (error discriminator return < 0), resolved at a branch on the
   return value before the join.
   - load_reset: cFE CFE_ES_LoadModule pattern: on error the location is
     set locally; the read after the join is initialized on both paths;
   - load_eq: success tested with == 0, early return on error;
   - load_no_reset: error path does not set the location: the read after
     the join must stay open;
   - load_direct: the condition is on the call itself (CIL temporary);
   - load_ge: success tested as status >= 0 in the then arm. */

typedef unsigned int obj_id_t;

int obj_load(obj_id_t *id, const char *name)
  __attribute__((__chkc_nonnull__(1)))
  __attribute__((__chkc_initializes__(1)))
  __attribute__((__chkc_error_returns_lt__(0)));

int obj_use(obj_id_t id);

int load_reset(const char *name) {
  obj_id_t id;
  int status = obj_load(&id, name);
  if (status != 0) {
    id = 0;
  }
  return obj_use(id);
}

int load_eq(const char *name) {
  obj_id_t id;
  int status = obj_load(&id, name);
  if (status == 0) {
    status = 1;
  } else {
    return -1;
  }
  return obj_use(id);
}

int load_no_reset(const char *name) {
  obj_id_t id;
  int status = obj_load(&id, name);
  if (status != 0) {
    status = -1;
  }
  return obj_use(id);
}

int load_direct(const char *name) {
  obj_id_t id;
  if (obj_load(&id, name) < 0) {
    id = 0;
  }
  return obj_use(id);
}

int load_ge(const char *name) {
  obj_id_t id;
  int status = obj_load(&id, name);
  if (status >= 0) {
    status = obj_use(id);
  } else {
    id = 7;
  }
  return obj_use(id);
}
