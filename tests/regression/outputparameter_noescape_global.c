/* Output-parameter analysis (C-to-Rust): a parameter whose value is
   stored in a global outlives the call (it is captured), so it must not
   qualify as an output parameter (Rust &mut borrow), even though every
   return site writes *p.

   Analyzer issue #79 (ctests/chc-analyzer-issues.md). Current behavior:
   no output_parameter-no-escape proof obligation is generated for the
   assignment saved = p (only for pointer-typed call arguments), and
   set_and_capture gets the same status as the control set_only. */

int *saved;

int set_and_capture(int *p) {
  saved = p;
  *p = 1;
  return 0;
}

/* control: the same writes, no capture */
int set_only(int *p) {
  *p = 1;
  return 0;
}
