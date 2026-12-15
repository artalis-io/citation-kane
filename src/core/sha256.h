/*
 * SHA-256 (sha256.c).
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 */
#ifndef CIK_SHA256_H
#define CIK_SHA256_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t h[8];
    uint64_t len; /* bytes hashed */
    uint8_t buf[64];
    size_t n; /* bytes in buf */
} cik_sha256;

void cik_sha256_init(cik_sha256 *s);
void cik_sha256_update(cik_sha256 *s, const void *data, size_t len);
void cik_sha256_final(cik_sha256 *s, uint8_t out[32]);
void cik_sha256_hex(const uint8_t d[32], char out[65]);

#endif
