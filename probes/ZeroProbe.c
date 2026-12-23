/* 0 除算の実測用。整数の 0 除算はプロセスを殺すので 1 プロセス 1 ケースにし、
   割る側は引数で選ばせる。`ZeroProbe.exe <case>` が `label<TAB>value` を 1 行出す。
   同じソースコードを gcc と g++（-x c++）の 2 通りでビルドして C と C++ を分けて数える。
   アスキー固定（実行系のロケールに依存しない）。 */
#include <stdio.h>
#include <string.h>
#include <limits.h>
#ifdef _WIN32
#include <windows.h>
#endif

static void emit(const char *label, const char *value)
{
    printf("%s\t%s\n", label, value);
    fflush(stdout);
}

int main(int argc, char **argv)
{
    char buf[64];
    volatile int vzero = 0;
    volatile int vminus = -1;
    volatile int done = 0;
    const char *k = (argc > 1) ? argv[1] : "";
#ifdef _WIN32
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
#endif

    if (strcmp(k, "runtime") == 0) {
#ifdef __cplusplus
        const char *lang = "c++";
#else
        const char *lang = "c";
#endif
        snprintf(buf, sizeof buf, "%s [%s]", __VERSION__, lang);
        emit("runtime", buf);
    } else if (strcmp(k, "int 1/0") == 0) {
        int r = 1 / vzero;
        snprintf(buf, sizeof buf, "%d", r);
        emit("int 1/0", buf);
    } else if (strcmp(k, "int 0/0") == 0) {
        int r = 0 / vzero;
        snprintf(buf, sizeof buf, "%d", r);
        emit("int 0/0", buf);
    } else if (strcmp(k, "int 2%0") == 0) {
        int r = 2 % vzero;
        snprintf(buf, sizeof buf, "%d", r);
        emit("int 2%0", buf);
    } else if (strcmp(k, "int INT_MIN/-1") == 0) {
        int r = INT_MIN / vminus;
        snprintf(buf, sizeof buf, "%d", r);
        emit("int INT_MIN/-1", buf);
    } else if (strcmp(k, "const int 1/0") == 0) {
        int r = 1 / 0;
        done = r;
        snprintf(buf, sizeof buf, "%d", done);
        emit("const int 1/0", buf);
    } else if (strcmp(k, "const int 0/0") == 0) {
        int r = 0 / 0;
        done = r;
        snprintf(buf, sizeof buf, "%d", done);
        emit("const int 0/0", buf);
    } else if (strcmp(k, "double 1.0/0.0") == 0) {
        double d = 1.0 / 0.0;
        snprintf(buf, sizeof buf, "%f", d);
        emit("double 1.0/0.0", buf);
    } else if (strcmp(k, "double 0.0/0.0") == 0) {
        double d = 0.0 / 0.0;
        snprintf(buf, sizeof buf, "%f", d);
        emit("double 0.0/0.0", buf);
    } else if (strcmp(k, "double (2.0/0.0)*0.0") == 0) {
        double d = (2.0 / 0.0) * 0.0;
        snprintf(buf, sizeof buf, "%f", d);
        emit("double (2.0/0.0)*0.0", buf);
    } else if (strcmp(k, "double Infinity+1.0") == 0) {
        double d = (1.0 / 0.0) + 1.0;
        snprintf(buf, sizeof buf, "%f", d);
        emit("double Infinity+1.0", buf);
    } else if (strcmp(k, "double Infinity*0.0") == 0) {
        double d = (1.0 / 0.0) * 0.0;
        snprintf(buf, sizeof buf, "%f", d);
        emit("double Infinity*0.0", buf);
    } else if (strcmp(k, "Infinity == Infinity") == 0) {
        emit("Infinity == Infinity", (1.0 / 0.0) == (2.0 / 0.0) ? "true" : "false");
    } else if (strcmp(k, "NaN == NaN") == 0) {
        emit("NaN == NaN", (0.0 / 0.0) == (0.0 / 0.0) ? "true" : "false");
    } else if (strcmp(k, "guard int 1/0") == 0) {
        int r = vzero ? 1 / vzero : 0;
        snprintf(buf, sizeof buf, "%d", r);
        emit("guard int 1/0", buf);
    } else {
        emit(k, "unknown-case");
    }
    return 0;
}
