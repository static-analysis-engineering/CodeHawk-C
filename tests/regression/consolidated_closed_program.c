/* Issue 43: consolidated status with --closed-program. The analyzed code is
   the whole program: only the entry points (default main) are called from
   outside it, so external linkage alone does not imply unseen callers.
   Preconditions of entry points (here main and, by the test option
   entry-points, lib_entry) and of address-taken functions remain trusted
   (trust-ext); functions without callers are reported as uncalled (their
   delegated conditions hold vacuously), never as proven. (Unused static
   functions are removed by CIL and have no proof obligations.) */

int garr[10];

/* external linkage, only call site safe: proven (closed program) */
int read_called(int i) {
  return garr[i];
}

/* external linkage, no callers: uncalled (closed program) */
int read_uncalled(int i) {
  return garr[i];
}

/* declared entry point: preconditions established by the environment:
   trust-ext */
int lib_entry(int i) {
  return garr[i];
}

/* address taken: indirect callers have no call-site proof obligations:
   trust-ext */
static int read_addr(int i) {
  return garr[i];
}

int (*read_fp)(int) = read_addr;

int main(void) {
  return read_called(3);
}
