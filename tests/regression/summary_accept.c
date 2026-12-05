/* Summary accept (POSIX): address may be a null pointer; address_len is
   "either a null pointer, if address is a null pointer, or a pointer to a
   socklen_t object which on input specifies the length of the supplied
   sockaddr structure, and on output specifies the length of the stored
   address". Conditional predicates (implies, analyzer issue #89), guard
   not-null(address), evaluated syntactically at the call:
   - deref-write-null(address, byte-size(*address_len)); the length was
     byte-size(address_len), the pointer itself;
   - deref-read(address_len, 1): not null and initialized on input (was
     deref-read-null(address_len) unconditionally);
   - post initialized(*address_len) (new).
   accept_noaddr:     NULL/NULL: no obligations on address and address_len.
   accept_addr:       16 bytes of struct sockaddr_in: bound proven;
                      initialized(len) after the call proven by the post.
   accept_over:       len = sizeof(a) + 4: address bound violation
                      (20 > 16 bytes).
   accept_uninit_len: initialized(*&len) open.
   accept_params:     unknown guard: obligations generated (not-null(addrlen)
                      delegated to the caller). */

#include <sys/socket.h>
#include <netinet/in.h>

int accept_noaddr(int fd) {
  return accept(fd, NULL, NULL);
}

unsigned int accept_addr(int fd) {
  struct sockaddr_in a;
  socklen_t len = sizeof(a);
  if (accept(fd, (struct sockaddr *) &a, &len) < 0)
    return 0;
  return len;
}

int accept_over(int fd) {
  struct sockaddr_in a;
  socklen_t len = sizeof(a) + 4;
  return accept(fd, (struct sockaddr *) &a, &len);
}

int accept_uninit_len(int fd) {
  struct sockaddr_in a;
  socklen_t len;
  return accept(fd, (struct sockaddr *) &a, &len);
}

int accept_params(int fd, struct sockaddr *addr, socklen_t *addrlen) {
  return accept(fd, addr, addrlen);
}
