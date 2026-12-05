/* Summary recvfrom (POSIX): address and address_len may be null pointers.
   POSIX recvfrom: address_len is "either a null pointer, if address is a
   null pointer, or a pointer to a socklen_t object which on input specifies
   the length of the supplied sockaddr structure, and on output specifies
   the length of the stored address".
   - precondition on address: deref-write -> deref-write-null (deref-write
     implies not-null(address): false violation in recv_noaddr).
   recv_noaddr: the common NULL/NULL idiom; not-null(address) is no longer
     generated (was a violation).
   recv_zero: initialized(buf[0]) after a return of 0 is open (correct).
     Analyzer issue #89(c) (fixed): the post initialized(*buffer) (false
     for a return of 0) is replaced by initialized-range(buffer, return),
     as for read and pread (not applied: success outcome only).
   recv_addr, recv_addr6: analyzer issue #88 (fixed): a byte-size length
     gives ptr-upper-bound with type char (bytes), not the target type of
     the argument (struct sockaddr, 16 bytes): 16 <= 16 and 28 <= 28 proven.
     Before the fix the byte count was used as an element count (16 * 16
     bytes: violation). recv_addr6: 28 bytes is not a multiple of 16, so
     conversion to elements would not be exact either.
   Analyzer issue #89(a), (b), (d) (fixed): conditional predicates
     (implies, guard evaluated syntactically at the call). Preconditions
     on address and *address_len only if address is not null: no
     obligations for a null pointer constant (recv_noaddr, recv_zero:
     ptr-upper-bound(NULL, *(socklen_t *) 0) no longer generated);
     *address_len must be initialized on input (recv_uninit_len: open);
     the post initialized(*address_len) applies only for a non-null address
     (recv_addr: initialized(len) after the call proven by it;
     recv_noaddr_len: not applied, open). recv_params: the guard is
     unknown, so the obligations are generated (not-null(addrlen) delegated
     to the caller: stronger than required if addr is null). */

#include <sys/socket.h>
#include <netinet/in.h>

long recv_noaddr(int fd) {
  char buf[16];
  return (long) recvfrom(fd, buf, sizeof(buf), 0, NULL, NULL);
}

char recv_zero(int fd) {
  char buf[16];
  if (recvfrom(fd, buf, sizeof(buf), 0, NULL, NULL) == 0)
    return buf[0];
  return 0;
}

unsigned int recv_addr(int fd) {
  char buf[16];
  struct sockaddr_in a;
  socklen_t len = sizeof(a);
  if (recvfrom(fd, buf, sizeof(buf), 0, (struct sockaddr *) &a, &len) < 0)
    return 0;
  return len;
}

/* 28 bytes (sizeof(struct sockaddr_in6)) is not a multiple of
   sizeof(struct sockaddr) (16): exact only with a byte-level check. */
unsigned int recv_addr6(int fd) {
  char buf[16];
  struct sockaddr_in6 a6;
  socklen_t len = sizeof(a6);
  if (recvfrom(fd, buf, sizeof(buf), 0, (struct sockaddr *) &a6, &len) < 0)
    return 0;
  return len;
}

/* #89(b): *address_len must be initialized on input if address is not
   null: initialized(*&len) not proven (len uninitialized). */
unsigned int recv_uninit_len(int fd) {
  char buf[16];
  struct sockaddr_in a;
  socklen_t len;
  if (recvfrom(fd, buf, sizeof(buf), 0, (struct sockaddr *) &a, &len) < 0)
    return 0;
  return 1;
}

/* #89(b), (d): address null, address_len not null (outside POSIX, ignored
   by Linux): no precondition on *address_len, and len is not made
   initialized by the call: initialized(len) open. */
unsigned int recv_noaddr_len(int fd) {
  char buf[16];
  socklen_t len;
  if (recvfrom(fd, buf, sizeof(buf), 0, NULL, &len) < 0)
    return 0;
  return len;
}

/* #89(a), (b): unknown arguments: the guard not-null(address) is unknown,
   so the preconditions are generated (and delegated to the caller). */
long recv_params(int fd, struct sockaddr *addr, socklen_t *addrlen) {
  char buf[16];
  return (long) recvfrom(fd, buf, sizeof(buf), 0, addr, addrlen);
}
