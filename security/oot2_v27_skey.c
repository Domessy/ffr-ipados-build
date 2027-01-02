/* CLI adapter from nxnative bb6e5fc1, built against the pinned NVN headers.

MIT License

Copyright (c) 2026 seedds

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>

// The parser needs only pso_skey. This is the part of NvShader used by the writer in the same header.
typedef struct { int stage; char key[24]; } NvShader;
#include "nvn_pso_skey.h"

static int library_name(const char key[24], int allow_bgv) {
    return strspn(key, "0123456789abcdef") == 16 &&
        (!strcmp(key + 16, "_b") || (allow_bgv && !strcmp(key + 16, "_bgv")));
}

// Read a type and key per line. Return the referenced libraries and the host's normalized key.
int main(void) {
    char *line = NULL;
    size_t capacity = 0;
    while (getline(&line, &capacity, stdin) >= 0) {
        line[strcspn(line, "\n")] = '\0';
        pso_skey key = {0};
        if (line[1] != '\t' || (line[0] != 'R' && line[0] != 'M')) {
            puts("-");
            continue;
        }
        int (*parse)(const char *, pso_skey *) = line[0] == 'R' ? pso_skey_parse : pso_mesh_skey_parse;
        int invalid = parse(line + 2, &key);
        if (invalid && key.k.a2c > 1) {
            // Classify rows newly rejected by the upstream alpha-to-coverage check.
            // Reparse solely to distinguish them from malformed rows, never export them.
            char check[sizeof key * 2 + 1];
            key.k.a2c = 0;
            pso_skey_hex(&key, check);
            if (!parse(check, &key)) {
                puts("!a2c");
                continue;
            }
        }
        if (invalid ||
            !memchr(key.vs, 0, sizeof key.vs) || !memchr(key.fs, 0, sizeof key.fs) ||
            !library_name(key.vs, line[0] == 'R' && key.vs_stage == 0) ||
            (key.fs[0] && !library_name(key.fs, 0)) ||
            key.k.vs || key.k.fs || key.k.fsfn ||
            !pso_formats_valid(key.k.cfmt, key.k.dfmt, key.k.sfmt) || !pso_fz_valid(&key)) {
            puts("-");
            continue;
        }
        char hex[sizeof key * 2 + 1];
        pso_skey_hex(&key, hex);
        printf("%s\t%u\t%s\t%u\t%s\n", key.vs, key.vs_stage, key.fs, key.fs_stage, hex);
    }
    free(line);
    return ferror(stdin) || fflush(stdout) == EOF;
}
