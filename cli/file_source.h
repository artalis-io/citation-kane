/*
 * A csw_source over a small tab-separated file: the fixture source of the
 * check tests and of csw-scan --source. Not part of the library.
 * Copyright 2026 Artalis. Licensed under the Apache License, Version 2.0.
 *
 * One record per line; '#' lines and blank lines are ignored:
 *
 *   covers<TAB>INSTRUMENT
 *       the file knows every provision of INSTRUMENT: an address under it
 *       without a record does not exist (CSW_SOURCE_NOT_FOUND); an address
 *       under any other instrument is CSW_SOURCE_NO_DATA
 *   ADDRESS<TAB>FROM<TAB>TO[<TAB>TEXT]
 *       one state of a provision: in force FROM..TO inclusive ("-" for an
 *       open end), with its text then ("\n", "\t", "\\" escapes) or none
 *
 * A lookup takes the state in force on the date; otherwise the latest one
 * before it, or else the earliest after it.
 */
#ifndef CSW_FILE_SOURCE_H
#define CSW_FILE_SOURCE_H

#include "csw.h"

typedef struct file_source file_source;

/* NULL on a read or format error, with a message on stderr. */
file_source *file_source_load(const char *path);
void file_source_free(file_source *fs);
/* A csw_source reading fs. */
csw_source file_source_api(file_source *fs);

#endif /* CSW_FILE_SOURCE_H */
