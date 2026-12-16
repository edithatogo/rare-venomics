/* Invented red/green controls for the compiler runtime, never release code. */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    if (strcmp(argv[1], "undefined") == 0) {
        volatile int maximum = INT_MAX;
        volatile int result = maximum + 1;
        return result == 0;
    }
    if (strcmp(argv[1], "safe") != 0 && strcmp(argv[1], "address") != 0) return 2;
    volatile unsigned char *buffer = malloc(8);
    if (!buffer) return 3;
    volatile size_t index = strcmp(argv[1], "address") == 0 ? 8 : 0;
    buffer[index] = 42;
    free((void *)buffer);
    puts("sanitizer control completed");
    return 0;
}
