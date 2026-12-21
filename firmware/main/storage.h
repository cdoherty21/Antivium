/* The farm's save ring in the "farm" flash partition. */
#ifndef ANTIVIUM_STORAGE_H
#define ANTIVIUM_STORAGE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
void storage_init(void);                             /* find the newest valid record */
size_t storage_read_latest(uint8_t *buf, size_t cap);
bool storage_write(const uint8_t *rec, size_t len);
void storage_forget(void);
#endif
