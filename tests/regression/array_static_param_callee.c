/* Callee side of array parameters declared T a[static N] (C11 6.7.6.3p7):
   the precondition buffer(a, N * sizeof(T)) is an api assumption of the
   function and is used to discharge accesses within the declared size.

   Analyzer issue #80 (ctests/chc-analyzer-issues.md):
   - read3: a[3] is within the declared 16 bytes: ptr-upper-bound-deref
     safe against the assumption (no new api assumption);
   - read4: a[4] is beyond the declared size, but the declaration only
     gives a lower bound (at least 4 elements): delegated, not a violation;
   - readp3: no static, the size has no meaning: delegated;
   - readn: a[n - 1] with a[static n]: safe against the symbolic size
     n * 4 (int-underflow and ptr-lower-bound remain delegated). */

int read3(int a[static 4]) { return a[3]; }

int read4(int a[static 4]) { return a[4]; }

int readp3(int a[4]) { return a[3]; }

int readn(int n, int a[static n]) { return a[n - 1]; }
