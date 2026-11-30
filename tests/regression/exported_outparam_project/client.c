/* Issue 77: client. Both reads are discharged by the out-parameter
   postconditions declared in prov.h; in the consolidated status both are
   trust-user, whether or not the provider satisfies the guarantee. */

#include "prov.h"

int use_id(void) {
  int id;
  if (get_id(&id) < 0) {
    return 0;
  }
  return id;                /* relies on get_id's (false) guarantee */
}

int use_val(void) {
  int v;
  (void) get_val(&v);
  return v;                 /* relies on get_val's (true) guarantee */
}
