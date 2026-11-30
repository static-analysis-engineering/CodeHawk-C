/* Analyzer issue #84: client. Distributing the guarantees of sum3 (par-3)
   and first (par-2) adds api parameters 3 and 2 to the interface dictionary
   of this file, whose own api has only parameter 1. Before the fix Python
   wrote these new entries with the parameter number as table index (ix), so
   the side-assumes at the call sites referred to missing entries and
   canalyzer failed in round 1 (api-parameter-table: index not found). With
   the fix the no-capture supporting proof obligations at both call sites are
   discharged by the distributed guarantees. */

int sum3(int a, int b, const int *p);
int first(int n, const int *p);

int use_sum(int *q) {
  return sum3(1, 2, q);
}

int use_first(int *q) {
  return first(1, q);
}
