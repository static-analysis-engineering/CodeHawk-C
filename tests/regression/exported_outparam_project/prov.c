/* Issue 77: provider. get_id violates its declared guarantee (it does not
   write *id); get_val satisfies it. Neither guarantee is checked here: the
   out-parameter postconditions are not turned into return-site proof
   obligations. */

#include "prov.h"

status_t get_id(int *id) {
  (void) id;
  return 0;
}

int get_val(int *v) {
  *v = 1;
  return 0;
}
