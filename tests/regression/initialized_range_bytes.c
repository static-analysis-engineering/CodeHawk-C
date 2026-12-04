/* Analyzer issue #88(b): the length of initialized-range is a number of
   bytes (user decision 2026-12-03).
   - generator: a summary precondition with an index-size length (element
     count) gives initialized-range(dest, len * sizeof(T)).
   - checker: a stack array is fully initialized if the initialization
     length in bytes (memset, memcpy, ...) covers arraylen * sizeof(elem)
     bytes (before: compared with arraylen, the number of elements).
   int_partial: memset initializes 10 of the 40 bytes of a; the memcpy
     source precondition initialized-range(a, 40) must not be proven.
   int_full: memset initializes all 40 bytes: proven. (Literal lengths: the
     initialized-range fact is only recorded for a constant integer length;
     memset(a, 0, sizeof(a)) gives no fact, a separate precision gap.)
   poll_elements: poll(fds, 2, 0) requires initialized-range(fds, 2 * 8)
     (index-size nfds of struct pollfd, 8 bytes); memset covers 16 bytes.
   poll_partial: memset covers 8 of the 16 bytes: not proven. */

#include <string.h>
#include <poll.h>

void int_partial(int *dst) {
  int a[10];
  memset(a, 0, 10);
  memcpy(dst, a, sizeof(a));
}

void int_full(int *dst) {
  int a[10];
  memset(a, 0, 40);
  memcpy(dst, a, sizeof(a));
}

int poll_elements(int fd) {
  struct pollfd fds[2];
  memset(fds, 0, 16);
  fds[0].fd = fd;
  return poll(fds, 2, 0);
}

/* memset initializes 8 of the 16 bytes of fds (one of two elements). */
int poll_partial(int fd) {
  struct pollfd fds[2];
  memset(fds, 0, 8);
  fds[0].fd = fd;
  return poll(fds, 2, 0);
}
