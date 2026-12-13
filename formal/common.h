/* Shared by the CBMC harnesses (formal/cbmc, tools/cbmc.py). */
#ifndef CIK_CBMC_COMMON_H
#define CIK_CBMC_COMMON_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
unsigned char nondet_uchar(void);
size_t nondet_size_t(void);
unsigned nondet_unsigned(void);

/* The error text cik_fail formats is C library work, outside these proofs;
 * CBMC's model of vsnprintf loops over its whole buffer. The stub writes an
 * empty message, so an error path is still taken and checked. */
#undef vsnprintf
#define vsnprintf(buf, size, fmt, ap) ((void)(fmt), (void)(ap), (size) ? ((buf)[0] = '\0', 0) : 0)
#endif
