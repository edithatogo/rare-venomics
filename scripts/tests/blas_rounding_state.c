#define _GNU_SOURCE
#include <dlfcn.h>
#include <R.h>
#include <Rinternals.h>
#include <R_ext/Rdynload.h>
#include <R_ext/Visibility.h>

/* Read the existing R process's BLAS; do not load, select or change a backend. */
static void *required_symbol(const char *name) {
    void *symbol = dlsym(RTLD_DEFAULT, name);
    if (symbol == NULL) Rf_error("Required loaded BLAS symbol is absent: %s", name);
    return symbol;
}

static const char *symbol_library(const char *name) {
    Dl_info info;
    if (dladdr(required_symbol(name), &info) == 0 || info.dli_fname == NULL)
        Rf_error("Cannot identify the loaded BLAS library: %s", name);
    return info.dli_fname;
}

static SEXP blas_state(void) {
    typedef char *(*text_function)(void);
    typedef int (*integer_function)(void);
    text_function config = (text_function) required_symbol("openblas_get_config");
    text_function core = (text_function) required_symbol("openblas_get_corename");
    integer_function threads = (integer_function) required_symbol("openblas_get_num_threads");
    const char *keys[] = {"configuration", "core", "threads", "configuration_library",
        "core_library", "threads_library", "ddot_library", "dnrm2_library", "daxpy_library"};
    const char *symbols[] = {"openblas_get_config", "openblas_get_corename",
        "openblas_get_num_threads", "ddot_", "dnrm2_", "daxpy_"};
    SEXP result = PROTECT(Rf_allocVector(VECSXP, 9));
    SEXP names = PROTECT(Rf_allocVector(STRSXP, 9));
    SET_VECTOR_ELT(result, 0, Rf_mkString(config()));
    SET_VECTOR_ELT(result, 1, Rf_mkString(core()));
    SET_VECTOR_ELT(result, 2, Rf_ScalarInteger(threads()));
    for (int i = 0; i < 6; ++i)
        SET_VECTOR_ELT(result, i + 3, Rf_mkString(symbol_library(symbols[i])));
    for (int i = 0; i < 9; ++i) SET_STRING_ELT(names, i, Rf_mkChar(keys[i]));
    Rf_setAttrib(result, R_NamesSymbol, names);
    UNPROTECT(2);
    return result;
}

static const R_CallMethodDef methods[] = {
    {"blas_state", (DL_FUNC) &blas_state, 0},
    {NULL, NULL, 0}
};

void attribute_visible R_init_blas_rounding_state(DllInfo *dll) {
    R_registerRoutines(dll, NULL, methods, NULL, NULL);
    R_useDynamicSymbols(dll, FALSE);
}
