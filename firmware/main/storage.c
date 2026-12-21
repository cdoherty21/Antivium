/* Log-structured save ring. Each save is one record (magic, sequence, length, CRC32, payload) starting on a
 * 4 KB sector and written after the previous one, wrapping at the end of the partition. Flash wear is spread
 * over the whole 12 MB: at one ~50 KB save a minute every sector is erased about once every four hours,
 * i.e. 100k cycles last ~45 years. A power cut mid-write only loses that record; the one before it still loads. */
#include "storage.h"
#include "save.h"
#include <string.h>
#include "esp_log.h"
#include "esp_partition.h"

#define SECTOR 4096
static const char *TAG = "storage";
static const esp_partition_t *part;
static uint32_t newest_off, newest_len, newest_seq, max_seq;   /* max_seq: highest header seen, valid or not */
static bool have;

static uint32_t rd32(const uint8_t *b) { return b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24; }
static uint32_t span(uint32_t len) { return (len + SECTOR - 1) / SECTOR * SECTOR; }

static bool record_ok(uint32_t off, uint32_t total) {
    /* stream the payload through the CRC without needing a buffer as large as the record */
    static uint8_t chunk[SECTOR]; uint8_t head[SAVE_HEADER];
    if (esp_partition_read(part, off, head, SAVE_HEADER) != ESP_OK) return false;
    uint32_t len = rd32(head + 8), want = rd32(head + 12), crc = 0xffffffffu;
    if (SAVE_HEADER + len != total) return false;
    for (uint32_t done = 0; done < len;) {
        uint32_t n = len - done < SECTOR ? len - done : SECTOR;
        if (esp_partition_read(part, off + SAVE_HEADER + done, chunk, n) != ESP_OK) return false;
        crc = save_crc32_update(crc, chunk, n); done += n;
    }
    return (crc ^ 0xffffffffu) == want;
}

void storage_init(void) {
    part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, 0x40, "farm");
    if (!part) { ESP_LOGE(TAG, "no farm partition"); return; }
    /* Headers are tiny: read every sector's, then CRC-check candidates from the newest down. */
    for (int pass = 0; pass < 8; pass++) {
        uint32_t best_seq = 0, best_off = 0, best_len = 0; bool found = false;
        for (uint32_t off = 0; off + SAVE_HEADER <= part->size; off += SECTOR) {
            uint8_t h[SAVE_HEADER];
            if (esp_partition_read(part, off, h, sizeof h) != ESP_OK || rd32(h) != SAVE_MAGIC) continue;
            uint32_t seq = rd32(h + 4), len = rd32(h + 8);
            if (seq > max_seq) max_seq = seq;
            if (len < 4 || off + SAVE_HEADER + len > part->size) continue;
            if (have && seq >= newest_seq) continue;          /* a later pass: only older than the one that failed */
            if (!found || seq > best_seq) { best_seq = seq; best_off = off; best_len = SAVE_HEADER + len; found = true; }
        }
        if (!found) { have = false; break; }
        newest_seq = best_seq; newest_off = best_off; newest_len = best_len; have = true;
        if (record_ok(best_off, best_len)) { ESP_LOGI(TAG, "newest save #%lu at 0x%lx, %lu bytes", (unsigned long)newest_seq, (unsigned long)newest_off, (unsigned long)newest_len); return; }
        ESP_LOGW(TAG, "save #%lu is damaged, trying the one before", (unsigned long)best_seq);
    }
    have = false;
    ESP_LOGI(TAG, "no save yet");
}

size_t storage_read_latest(uint8_t *buf, size_t cap) {
    if (!part || !have || newest_len > cap) return 0;
    if (esp_partition_read(part, newest_off, buf, newest_len) != ESP_OK) return 0;
    return newest_len;
}

bool storage_write(const uint8_t *rec, size_t len) {
    if (!part || len > part->size) return false;
    uint32_t off = have ? newest_off + span(newest_len) : 0;
    if (off + span(len) > part->size) off = 0;
    if (esp_partition_erase_range(part, off, span(len)) != ESP_OK) return false;
    /* Always number it above every record on the flash, valid or not, so it is the one loaded next time. */
    uint8_t head[SAVE_HEADER]; memcpy(head, rec, SAVE_HEADER);
    uint32_t seq = ++max_seq; head[4] = (uint8_t)seq; head[5] = (uint8_t)(seq >> 8); head[6] = (uint8_t)(seq >> 16); head[7] = (uint8_t)(seq >> 24);
    if (esp_partition_write(part, off + SAVE_HEADER, rec + SAVE_HEADER, len - SAVE_HEADER) != ESP_OK) return false;
    if (esp_partition_write(part, off, head, SAVE_HEADER) != ESP_OK) return false;   /* header last: a cut write is never "valid" */
    newest_off = off; newest_len = (uint32_t)len; newest_seq = seq; have = true;
    return true;
}

/* The reset button. Nothing is erased: the new farm is saved straight away with a higher sequence number,
 * which supersedes every older record (erasing 12 MB would take most of a minute). */
void storage_forget(void) {}
