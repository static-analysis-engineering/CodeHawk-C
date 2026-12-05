/* Issue #78 step 3 (functional summaries): sendto (POSIX).
   - functional (no side effects) removed: sendto has an observable side
     effect (I/O on the socket, C11 5.1.2.3p2), not expressible as a memory
     effect (not modeled, as for the fd write of dprintf). It modifies no
     object in program memory other than errno (writes-errno: unchanged).
   - preserves-all-memory added: sendto frees/invalidates nothing.
   - const(message), const(dest_addr) added: the message and the address
     are not modified (previously implied by functional).
   - precondition on dest_addr: deref-read -> deref-read-null (POSIX: for a
     connection-mode socket dest_addr is ignored; NULL/0 is the common
     idiom). deref-read implied not-null(dest_addr), a false violation in
     connected_send.
   - kept: precondition deref-read(message, length), post geq(return, 0),
     error-post eq(return, -1).
   heap_kept: valid-mem(p) after the call (preserves-all-memory).
   args_kept: facts about the message and address buffers are kept across
   the call (const). */

#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <netinet/in.h>

char heap_kept(int fd, struct sockaddr_in *addr) {
  char *p = malloc(4);
  char c;
  if (p == NULL) return 0;
  p[0] = 'a';
  (void) sendto(fd, "x", 1, 0, (struct sockaddr *) addr, sizeof(*addr));
  c = p[0];
  free(p);
  return c;
}

/* connection-mode socket: dest_addr is ignored (POSIX sendto); NULL/0 is
   the common idiom. */
long connected_send(int fd) {
  char buf[4] = "abc";
  return (long) sendto(fd, buf, 4, 0, NULL, 0);
}

char args_kept(int fd) {
  char buf[8] = "message";
  struct sockaddr_in addr;
  memset(&addr, 0, sizeof(addr));
  (void) sendto(fd, buf, 8, 0, (struct sockaddr *) &addr, sizeof(addr));
  return buf[3];
}
