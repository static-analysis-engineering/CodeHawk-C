/* Capture analysis (analyzer issue #79, captures(i, C)): a no-capture
   local supporting proof obligation is created at every capture sink of a
   pointer parameter (step 2 of the design); its status determines the
   capture channels of the parameter, it is not a defect.

   Expected statuses (step 2: callee guarantees are not yet used, so call
   arguments and stored call results stay open):
   - store_global, copy_store, local_struct, conv: violation (captured);
   - ret_param: violation (captured through the return value: channel ret);
   - reassigned: safe (the stored value is null, by the invariants);
   - pass_arg: open (call argument);
   - result_store: open (call argument) and open (stored call result);
   - no_capture: no no-capture proof obligations. */

int *g;
int *id(int *q);
void use(int *q);

struct s { int *f; };

void store_global(int *p) {
  g = p;
}

int *ret_param(int *p) {
  return p + 1;
}

void pass_arg(int *p) {
  use(p);
}

unsigned long conv(int *p) {
  return (unsigned long) p;
}

void no_capture(int *p) {
  if (p == 0) {
    return;
  }
  *p = 1;
}

void copy_store(int *p) {
  int *q = p;
  g = q;
}

void reassigned(int *p) {
  int *q = p;
  q = 0;
  g = q;
}

void result_store(int *p) {
  g = id(p);
}

void local_struct(int *p) {
  struct s t;
  t.f = p;
  use(t.f);
}
