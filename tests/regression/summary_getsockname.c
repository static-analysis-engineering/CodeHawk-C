/* Summary getsockname (POSIX): address_len points to a socklen_t that on
   input specifies the length of the supplied sockaddr structure and on
   output the length of the stored address (truncated if larger). Neither
   pointer may be null.
   - deref-write(address, byte-size(*address_len)) (was deref-write of one
     struct sockaddr, without the length);
   - deref-read(address_len, 1) (was deref-write: the input value is read);
   - post initialized(*address_len) on success (new).
   gsn_in:          struct sockaddr_in, 16 bytes: bound proven;
                    initialized(len) after the call proven by the post.
   gsn_storage:     struct sockaddr_storage (128 bytes): bound proven.
   gsn_over:        len = sizeof(a) + 4: address bound violation (20 > 16).
   gsn_uninit_len:  initialized(*&len) open.
   gsn_null:        address and address_len null: not-null violations. */

#include <sys/socket.h>
#include <netinet/in.h>

unsigned int gsn_in(int fd) {
  struct sockaddr_in a;
  socklen_t len = sizeof(a);
  if (getsockname(fd, (struct sockaddr *) &a, &len) < 0)
    return 0;
  return len;
}

int gsn_storage(int fd) {
  struct sockaddr_storage ss;
  socklen_t len = sizeof(ss);
  return getsockname(fd, (struct sockaddr *) &ss, &len);
}

int gsn_over(int fd) {
  struct sockaddr_in a;
  socklen_t len = sizeof(a) + 4;
  return getsockname(fd, (struct sockaddr *) &a, &len);
}

int gsn_uninit_len(int fd) {
  struct sockaddr_in a;
  socklen_t len;
  return getsockname(fd, (struct sockaddr *) &a, &len);
}

int gsn_null(int fd) {
  return getsockname(fd, NULL, NULL);
}
