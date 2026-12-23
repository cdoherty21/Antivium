/* ANTIVIUM save files: a compact, portable, CRC-checked image of a farm_t.
 * Only live data is written (used nodes, remaining routes), so a week-old farm is ~25 KB. */
#ifndef ANTIVIUM_SAVE_H
#define ANTIVIUM_SAVE_H
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include "farm.h"

#define SAVE_MAGIC   0x46544e41u   /* "ANTF" little-endian */
#define SAVE_VERSION 3            /* 3: nest renewal (older records still load); 2: fixed map (wait_until replaces the zoom unlock flag) */
#define SAVE_HEADER  16            /* magic, sequence, payload length, crc32 */
/* Upper bound for a full farm, for sizing buffers. */
#define SAVE_MAX     (SAVE_HEADER + 64 + sizeof(plan_t) + sizeof(queen_t) + MAX_EGGS * 40 + MAX_PILES * 8 + \
                      MAX_ANTS * (96 + 4 * MAX_PATH) + (size_t)MAX_NODES * 40)

uint32_t save_crc32(const uint8_t *p, size_t n);
uint32_t save_crc32_update(uint32_t crc, const uint8_t *p, size_t n);   /* start 0xffffffff, finish ^ 0xffffffff */
/* The sequence number is in the header, outside the CRC, so a store may renumber a record when it writes it. */
/* Write a record (header + payload) for `seq`; returns its length, 0 if `cap` is too small. */
size_t save_pack(const farm_t *A, uint32_t seq, uint8_t *out, size_t cap);
/* Check a record; returns its payload length (0 = not a valid record) and its sequence number. */
size_t save_check(const uint8_t *rec, size_t avail, uint32_t *seq);
/* Restore a farm from a record, reading into `scratch` (another farm_t) first.
 * false = unreadable; *A is then untouched and the caller starts a new farm. */
bool save_unpack(farm_t *A, farm_t *scratch, const uint8_t *rec, size_t avail);

#endif
